from dataclasses import dataclass
from typing import Annotated

from langchain.tools import InjectedToolArg, tool
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.customers.models import Customer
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
    return ProductPublicResponse.model_validate(product).model_dump(mode="json")

@tool
async def search_page_products(
    ctx: Annotated[ToolContext, InjectedToolArg],
    keyword: str | None = None,
    category: str | None = None,
) -> list[dict]:
    """Search this shop's products. Use before quoting any price, stock or product detail.
    Leave both filters empty to browse. keyword matches the product name."""

    products = await ctx.product_service.list_products(
        page_id=ctx.page.id,
        keyword=keyword,
        category=category,
        limit=10,
    )
    # public schema only: the floor price and max discount must never reach the model
    return [
        ProductPublicResponse.model_validate(p).model_dump(mode="json") for p in products
    ]


@tool
async def get_product_details(
    ctx: Annotated[ToolContext, InjectedToolArg], product_id: str
):
    """Get detailed information about a specific product using its product ID.
    Use after searching products to retrieve the selected product's details.
    Only retrieve products belonging to the current shop.
    Use this tool before answering questions about a specific product's features,
    description, price, availability, or other details."""
    return await ctx.product_service.get_product(
        page_id=ctx.page.id, product_id=product_id
    )


TOOLS = [search_page_products, get_product_details]
