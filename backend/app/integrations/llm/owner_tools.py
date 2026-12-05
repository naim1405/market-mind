"""Tools for the shop owner's own AI agent (planned: exposed over MCP).

Not bound to the customer-facing agent. Owners see everything customers must not:
floor prices, discount limits, every order and customer.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Annotated

from langchain.tools import InjectedToolArg, tool
from pydantic import Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions.errors import NotFoundError
from app.modules.customers.repositories import CustomerRepository
from app.modules.messages.repositories import MessageRepository
from app.modules.orders.models import OrderStatus
from app.modules.orders.schemas import OrderResponse, OrderUpdate
from app.modules.orders.services import OrderService
from app.modules.pages.models import Pages
from app.modules.products.schemas import ProductAdminResponse, ProductUpdate
from app.modules.products.services import ProductService
from app.modules.shipping.services import ShippingService


@dataclass
class OwnerToolContext:
    session: AsyncSession
    page: Pages
    product_service: ProductService
    order_service: OrderService
    customer_repo: CustomerRepository
    message_repo: MessageRepository
    shipping_service: ShippingService


Ctx = Annotated[OwnerToolContext, InjectedToolArg]


def admin_product(product) -> dict:
    return ProductAdminResponse.model_validate(product).model_dump(mode="json")


def admin_order(order) -> dict:
    return OrderResponse.model_validate(order).model_dump(mode="json")


def money(value: float | None) -> Decimal | None:
    return None if value is None else Decimal(str(value))


# ---------- read ----------


@tool
async def owner_search_products(
    ctx: Ctx,
    keyword: str | None = None,
    category: str | None = None,
    limit: int = Field(default=20, ge=1, le=100),
) -> list[dict]:
    """Search the shop's products, including floor price and max discount.
    keyword matches the product name. Leave filters empty to list everything."""
    products = await ctx.product_service.list_products(
        ctx.page.id, keyword=keyword, category=category, limit=limit
    )
    return [admin_product(p) for p in products]


@tool
async def list_low_stock_products(
    ctx: Ctx, threshold: int = Field(default=5, ge=0)
) -> list[dict]:
    """List products with stock at or below `threshold` (default 5), including sold out ones.
    Use for "what do I need to restock?"."""
    products = await ctx.product_service.list_products(
        ctx.page.id, max_stock=threshold, limit=100
    )
    return [admin_product(p) for p in products]


@tool
async def list_orders(
    ctx: Ctx,
    status: OrderStatus | None = None,
    last_days: int | None = Field(default=None, ge=1, le=365),
    limit: int = Field(default=20, ge=1, le=100),
) -> list[dict]:
    """List orders, newest first, with customer details and items.
    Filter by status and/or orders placed in the last N days."""
    since = datetime.now(UTC) - timedelta(days=last_days) if last_days else None
    orders = await ctx.order_service.list_orders(
        ctx.page.id, status=status, since=since, limit=limit
    )
    return [admin_order(o) for o in orders]


@tool
async def get_order(ctx: Ctx, order_id: uuid.UUID) -> dict:
    """Get one order with its items, customer details, courier and tracking id."""
    return admin_order(await ctx.order_service.get_order(ctx.page.id, order_id))


@tool
async def get_sales_summary(
    ctx: Ctx, last_days: int = Field(default=7, ge=1, le=365)
) -> dict:
    """Order count and value for the last N days (default 7), broken down by status.
    order_value excludes cancelled and returned orders; delivered_value is delivered only.
    """
    since = datetime.now(UTC) - timedelta(days=last_days)
    return await ctx.order_service.sales_summary(ctx.page.id, since)


@tool
async def get_customer_conversation(
    ctx: Ctx,
    customer_id: uuid.UUID,
    limit: int = Field(default=30, ge=1, le=100),
) -> dict:
    """Read the recent Messenger conversation between a customer and the shop's AI assistant.
    customer_id comes from an order. Use to check what the assistant promised a customer.
    """
    customer = await ctx.customer_repo.get_customer_by_id(ctx.page.id, customer_id)
    if not customer:
        raise NotFoundError("Customer")
    messages = await ctx.message_repo.get_recent_messages(customer.id, limit=limit)
    return {
        "customer": {
            "id": str(customer.id),
            "name": customer.name,
            "phone": customer.phone,
        },
        "messages": [
            {"role": m.role, "content": m.content, "at": m.created_at.isoformat()}
            for m in messages
        ],
    }


# ---------- write ----------


@tool
async def update_order_status(
    ctx: Ctx,
    order_id: uuid.UUID,
    status: OrderStatus,
    courier_name: str | None = None,
    tracking_id: str | None = None,
) -> dict:
    """Move an order to a new status. Allowed: confirmed -> booked or cancelled,
    booked -> in_transit or cancelled, in_transit -> delivered or returned.
    Booking here needs a tracking_id and is for parcels booked outside Market Mind;
    to book with the shop's courier use book_with_courier instead.
    Cancelling or returning puts the items back in stock.
    """
    changes = {
        "status": status,
        "courier_name": courier_name,
        "tracking_id": tracking_id,
    }
    data = OrderUpdate(**{k: v for k, v in changes.items() if v is not None})
    return admin_order(
        await ctx.order_service.update_order(ctx.page.id, order_id, data)
    )


@tool
async def update_product(
    ctx: Ctx,
    product_id: uuid.UUID,
    selling_price: float | None = None,
    min_floor_price: float | None = None,
    max_discount_pct: float | None = None,
    stock_qty: int | None = None,
    description: str | None = None,
) -> dict:
    """Change a product's prices, stock or description. Only pass the fields to change.
    stock_qty sets the new total stock, it does not add to it."""
    changes = {
        "selling_price": money(selling_price),
        "min_floor_price": money(min_floor_price),
        "max_discount_pct": money(max_discount_pct),
        "stock_qty": stock_qty,
        "description": description,
    }
    data = ProductUpdate(**{k: v for k, v in changes.items() if v is not None})
    return admin_product(
        await ctx.product_service.update_product(ctx.page.id, product_id, data)
    )


@tool
async def book_with_courier(
    ctx: Ctx,
    order_ids: Annotated[list[uuid.UUID], Field(min_length=1, max_length=20)],
    rider_note: str | None = Field(default=None, max_length=300),
) -> dict:
    """Book confirmed orders with the shop's courier; each gets a tracking id.
    Each order succeeds or fails on its own (e.g. the courier refuses an incomplete
    address); report the failures and their reasons to the owner.
    rider_note goes to the rider for every parcel. Only book orders the owner asked for."""
    results = await ctx.shipping_service.book_orders(ctx.page.id, order_ids, rider_note)
    return {
        "courier": ctx.shipping_service.courier.name,
        "booked": sum(r.ok for r in results),
        "results": [r.model_dump(mode="json", exclude_none=True) for r in results],
    }


@tool
async def check_courier_status(ctx: Ctx) -> dict:
    """Ask the courier for the latest status of every booked and in-transit parcel
    and update the orders. Use before answering "where are my parcels?" or "what got
    delivered?"; then list_orders shows the fresh statuses."""
    return await ctx.shipping_service.sync_statuses(ctx.page.id)


# NOTE: no delete or bulk-status tools on purpose, an agent misreading a request can't
# undo those. book_with_courier is the one batch tool: it only takes confirmed orders,
# and a booked order can still be cancelled
OWNER_TOOLS = [
    owner_search_products,
    list_low_stock_products,
    list_orders,
    get_order,
    get_sales_summary,
    get_customer_conversation,
    update_order_status,
    update_product,
    book_with_courier,
    check_courier_status,
]
