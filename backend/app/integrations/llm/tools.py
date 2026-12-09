import uuid
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Annotated

import httpx
from langchain.tools import InjectedToolArg, tool
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions.errors import AppError
from app.modules.customers.models import Customer
from app.modules.knowledge.services import KnowledgeService
from app.modules.orders.models import DeliveryZone, Order
from app.modules.orders.schemas import OrderCreate, OrderItemCreate
from app.modules.orders.services import OrderService
from app.modules.pages.models import Pages
from app.modules.products.schemas import ProductPublicResponse
from app.modules.products.services import ProductService


# plain dataclass: a pydantic one would try to validate AsyncSession and ORM rows
@dataclass
class ToolContext:
    session: AsyncSession
    page: Pages
    customer: Customer
    product_service: ProductService
    order_service: OrderService
    knowledge_service: KnowledgeService
    # photo urls the model chose to show; sent after the reply text
    photos: list[str] = field(default_factory=list)
    photo_products: list[str] = field(
        default_factory=list
    )  # names, saved with the reply


# Messenger shows each photo as its own message; more than this floods the chat
MAX_PHOTOS_PER_REPLY = 10


# what the model sends for each cart line; float, not Decimal, keeps the schema a plain number
class CartItem(BaseModel):
    product_id: uuid.UUID = Field(description="id from search_page_products")
    quantity: int = Field(ge=1)
    unit_price: float | None = Field(
        default=None,
        description="price agreed via evaluate_offer; leave empty for the normal price",
    )


def to_order_items(items: list[CartItem]) -> list[OrderItemCreate]:
    return [
        OrderItemCreate(
            product_id=i.product_id,
            quantity=i.quantity,
            unit_price=None if i.unit_price is None else Decimal(str(i.unit_price)),
        )
        for i in items
    ]


def public_product(product) -> dict:
    # public schema only: the floor price and max discount must never reach the model
    data = ProductPublicResponse.model_validate(product).model_dump(mode="json")
    # a count, not the links: a link pasted into Messenger stays a link, photos go out
    # through send_product_photos
    data["photo_count"] = len(data.pop("image_urls"))
    return data


def order_summary(order: Order) -> dict:
    return {
        "order_number": str(order.id)[:8].upper(),
        "status": order.status,
        "items": [
            {
                "product_name": i.product_name,
                "quantity": i.quantity,
                "unit_price": str(i.unit_price),
            }
            for i in order.items
        ],
        "delivery_charge": str(order.delivery_charge),
        "total": str(order.total_amount),
        "courier_name": order.courier_name,
        "tracking_id": order.tracking_id,
        "placed_at": order.created_at.isoformat(),
    }


@tool
async def search_page_products(
    ctx: Annotated[ToolContext, InjectedToolArg],
    keyword: str | None = None,
    category: str | None = None,
) -> list[dict]:
    """Search this shop's products. Use before quoting any price, stock or product detail.
    Leave both filters empty to browse. keyword matches the product name."""
    products = await ctx.product_service.list_products(
        page_id=ctx.page.id, keyword=keyword, category=category, limit=10
    )
    return [public_product(p) for p in products]


@tool
async def get_product_details(
    ctx: Annotated[ToolContext, InjectedToolArg], product_id: uuid.UUID
) -> dict:
    """Get full details of one product (description, price, stock, photo count) by its id.
    Use after search_page_products when the customer asks about a specific product."""
    product = await ctx.product_service.get_product(
        page_id=ctx.page.id, product_id=product_id
    )
    return public_product(product)


@tool
async def evaluate_offer(
    ctx: Annotated[ToolContext, InjectedToolArg],
    product_id: uuid.UUID,
    offered_price: float,
) -> dict:
    """Call whenever the customer proposes a lower price for one unit of a product.
    Returns decision "accepted" (use that price) or "counter_offer" (offer that price instead).
    Never invent a discount yourself."""
    return await ctx.product_service.evaluate_offer(
        ctx.page.id, product_id, Decimal(str(offered_price))
    )


@tool
async def quote_order(
    ctx: Annotated[ToolContext, InjectedToolArg],
    items: list[CartItem],
    delivery_zone: DeliveryZone,
) -> dict:
    """Calculate subtotal, delivery charge and total for a cart without placing the order.
    Use it to show the customer a summary before confirm_order.
    delivery_zone: inside_dhaka, sub_dhaka (Savar, Gazipur, Narayanganj, Keraniganj) or outside_dhaka.
    """
    return await ctx.order_service.quote_order(
        ctx.page.id, to_order_items(items), delivery_zone, enforce_max_discount=True
    )


@tool
async def confirm_order(
    ctx: Annotated[ToolContext, InjectedToolArg],
    items: list[CartItem],
    customer_name: str,
    customer_phone: str,
    customer_address: str,
    delivery_zone: DeliveryZone,
    note: str | None = None,
) -> dict:
    """Place the order. Only call after the customer has seen the quote_order summary
    and clearly said yes. customer_phone is a Bangladeshi mobile number like 01712345678.
    """
    data = OrderCreate(
        # the order always belongs to whoever is chatting, never a model-chosen customer
        customer_psid=ctx.customer.psid,
        customer_name=customer_name,
        customer_phone=customer_phone,
        customer_address=customer_address,
        delivery_zone=delivery_zone,
        note=note,
        items=to_order_items(items),
    )
    order = await ctx.order_service.create_order(
        ctx.page.id, data, enforce_max_discount=True
    )
    return order_summary(order)


@tool
async def get_my_orders(ctx: Annotated[ToolContext, InjectedToolArg]) -> list[dict]:
    """List this customer's 5 most recent orders with status and tracking info.
    Use when the customer asks about their order."""
    orders = await ctx.order_service.list_orders(
        ctx.page.id, customer_id=ctx.customer.id, limit=5
    )
    return [order_summary(o) for o in orders]


@tool
async def search_knowledge_base(
    ctx: Annotated[ToolContext, InjectedToolArg], query: str
) -> list[str]:
    """Search the shop's policies and FAQs (delivery, payment, returns, shop info).
    query: a full standalone question, e.g. "delivery charge outside Dhaka"."""

    try:
        results = await ctx.knowledge_service.search(ctx.page.id, query, limit=4)
    except httpx.HTTPError as e:
        raise AppError("Knowledge base search failed") from e
    return [chunk.content for chunk, distance in results]


@tool
async def send_product_photos(
    ctx: Annotated[ToolContext, InjectedToolArg], product_id: uuid.UUID
) -> dict:
    """Send the customer this product's photos with your reply.
    Call it for every product your reply shows (one or several) that has photos,
    unless its photos were already sent in this chat."""
    product = await ctx.product_service.get_product(
        page_id=ctx.page.id, product_id=product_id
    )
    room = MAX_PHOTOS_PER_REPLY - len(ctx.photos)
    new = [url for url in product.image_urls if url not in ctx.photos][: max(room, 0)]
    if not new:
        reason = "This product has no photos." if room > 0 else "Photo limit reached."
        return {"error": reason}
    ctx.photos.extend(new)
    ctx.photo_products.append(product.name)
    return {
        "photos_sent": len(new),
        "note": "Attached under your reply; don't mention them.",
    }


TOOLS = [
    search_page_products,
    get_product_details,
    send_product_photos,
    evaluate_offer,
    quote_order,
    confirm_order,
    get_my_orders,
    search_knowledge_base,
]
