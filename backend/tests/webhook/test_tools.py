import json
from decimal import Decimal

import httpx
import pytest

from app.core.config import get_settings
from app.integrations.llm.agent import llm_with_tools, run_tool
from app.integrations.llm.tools import ToolContext
from app.modules.customers.repositories import CustomerRepository
from app.modules.delivery.repositories import DeliveryRepository
from app.modules.knowledge.repositories import KnowledgeRepository
from app.modules.knowledge.services import KnowledgeService
from app.modules.orders.repositories import OrderRepository
from app.modules.orders.services import OrderService
from app.modules.products.repositories import ProductRepository
from app.modules.products.services import ProductService

pytestmark = pytest.mark.anyio

# product fixture: selling 1500, floor 1200, max discount 10% -> lowest AI price 1350, stock 5


class FakeEmbeddings:
    fail = False

    async def embed_query(self, question: str) -> list[float]:
        if self.fail:
            raise httpx.ConnectError("embedder down")
        return [1.0] + [0.0] * (get_settings().EMBEDDING_DIM - 1)


@pytest.fixture
def ctx(db_session, page, customer):
    product_repo = ProductRepository(db_session)
    customer_repo = CustomerRepository(db_session)
    return ToolContext(
        session=db_session,
        page=page,
        customer=customer,
        product_service=ProductService(product_repo),
        order_service=OrderService(
            OrderRepository(db_session), product_repo, customer_repo, DeliveryRepository(db_session)
        ),
        knowledge_service=KnowledgeService(KnowledgeRepository(db_session), FakeEmbeddings()),
    )


async def call(ctx, name, **args):
    result = await run_tool({"name": name, "args": args, "id": "c1"}, ctx)
    # round-trip like the agent does, so the test sees exactly what the model sees
    return json.loads(json.dumps(result, default=str))


ORDER_ARGS = {
    "customer_name": "Rahim",
    "customer_phone": "01712345678",
    "customer_address": "House 1, Road 2, Dhanmondi",
    "delivery_zone": "inside_dhaka",
}


def test_model_never_sees_ctx():
    for tool in llm_with_tools.kwargs["tools"]:
        assert "ctx" not in tool["function"]["parameters"].get("properties", {})


@pytest.mark.parametrize(
    "offer, decision, price",
    [
        (1600, "accepted", "1500.00"),  # never charge more than the listed price
        (1400, "accepted", "1400.00"),
        (1350, "accepted", "1350.00"),
        (1300, "counter_offer", "1400"),  # halfway to 1500
        (500, "counter_offer", "1350.00"),  # halfway is too low, offer the lowest allowed
    ],
)
async def test_evaluate_offer(ctx, product, offer, decision, price):
    result = await call(ctx, "evaluate_offer", product_id=str(product.id), offered_price=offer)
    assert result == {"decision": decision, "price": price}


async def test_product_tools_hide_margin_fields(ctx, product):
    details = await call(ctx, "get_product_details", product_id=str(product.id))
    assert details["name"] == product.name
    assert "min_floor_price" not in details and "max_discount_pct" not in details


async def test_quote_matches_confirmed_order_and_deducts_stock(ctx, product):
    items = [{"product_id": str(product.id), "quantity": 2, "unit_price": 1400}]

    quote = await call(ctx, "quote_order", items=items, delivery_zone="inside_dhaka")
    assert quote["subtotal"] == "2800.00" and quote["total"] == "2860.00"

    order = await call(ctx, "confirm_order", items=items, **ORDER_ARGS)
    assert order["total"] == quote["total"]
    assert len(order["order_number"]) == 8
    assert product.stock_qty == 3

    mine = await call(ctx, "get_my_orders")
    assert [o["order_number"] for o in mine] == [order["order_number"]]


async def test_confirm_rejects_price_under_max_discount(ctx, product):
    # 1300 is above the floor (owner could sell at it) but beyond the AI's 10% discount
    items = [{"product_id": str(product.id), "quantity": 1, "unit_price": 1300}]
    result = await call(ctx, "confirm_order", items=items, **ORDER_ARGS)
    assert result == {"error": "Price for Cotton Panjabi is below the allowed minimum"}
    assert product.stock_qty == 5


async def test_failed_order_rolls_back_stock(ctx, product, db_session):
    other = await ProductRepository(db_session).create_product(
        {**{k: getattr(product, k) for k in ("name", "category", "selling_price",
           "min_floor_price", "image_urls")}, "page_id": product.page_id,
         "sku": "PJ-02", "stock_qty": 0, "max_discount_pct": Decimal(0)}
    )
    items = [
        {"product_id": str(product.id), "quantity": 2},
        {"product_id": str(other.id), "quantity": 1},  # out of stock -> whole order fails
    ]
    result = await call(ctx, "confirm_order", items=items, **ORDER_ARGS)
    assert "Not enough stock" in result["error"]
    await db_session.refresh(product)
    assert product.stock_qty == 5  # savepoint undid the first deduction


async def test_bad_phone_goes_back_as_error(ctx, product):
    items = [{"product_id": str(product.id), "quantity": 1}]
    result = await call(ctx, "confirm_order", items=items, **{**ORDER_ARGS, "customer_phone": "123"})
    assert "Invalid arguments" in result["error"]


async def test_search_knowledge_returns_chunk_text(ctx):
    repo = ctx.knowledge_service.knowledge_repo
    entry = await repo.create_entry(
        {"page_id": ctx.page.id, "type": "faq", "title": "COD", "content": "Cash on delivery all over BD."}
    )
    vec = [1.0] + [0.0] * (get_settings().EMBEDDING_DIM - 1)
    await repo.replace_chunks(page_id=ctx.page.id, entry_id=entry.id, chunks=[("COD\nCash on delivery all over BD.", vec)])

    assert await call(ctx, "search_knowledge_base", query="do you have cash on delivery?") == [
        "COD\nCash on delivery all over BD."
    ]


async def test_search_knowledge_embedder_down_goes_back_as_error(ctx):
    ctx.knowledge_service.embedding_client.fail = True
    result = await call(ctx, "search_knowledge_base", query="delivery charge")
    assert result == {"error": "Knowledge base search failed"}
