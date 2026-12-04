import pytest

from app.integrations.llm.agent import llm_with_tools
from app.integrations.llm.owner_tools import OWNER_TOOLS, OwnerToolContext
from app.modules.customers.repositories import CustomerRepository
from app.modules.delivery.repositories import DeliveryRepository
from app.modules.messages.models import MessageRole
from app.modules.messages.repositories import MessageRepository
from app.modules.orders.repositories import OrderRepository
from app.modules.orders.schemas import OrderCreate, OrderItemCreate
from app.modules.orders.services import OrderService
from app.modules.products.repositories import ProductRepository
from app.modules.products.services import ProductService

pytestmark = pytest.mark.anyio

OWNER = {t.name: t for t in OWNER_TOOLS}


@pytest.fixture
def ctx(db_session, page):
    product_repo = ProductRepository(db_session)
    customer_repo = CustomerRepository(db_session)
    return OwnerToolContext(
        session=db_session,
        page=page,
        product_service=ProductService(product_repo),
        order_service=OrderService(
            OrderRepository(db_session), product_repo, customer_repo, DeliveryRepository(db_session)
        ),
        customer_repo=customer_repo,
        message_repo=MessageRepository(db_session),
    )


async def run(ctx, name, **args):
    return await OWNER[name].ainvoke({**args, "ctx": ctx})


@pytest.fixture
async def order(ctx, product):
    return await ctx.order_service.create_order(
        ctx.page.id,
        OrderCreate(
            customer_psid="psid-1",
            customer_name="Rahim",
            customer_phone="01712345678",
            customer_address="Dhanmondi",
            delivery_zone="inside_dhaka",
            items=[OrderItemCreate(product_id=product.id, quantity=2)],
        ),
    )


def test_owner_tools_not_given_to_customer_agent():
    bound = {t["function"]["name"] for t in llm_with_tools.kwargs["tools"]}
    assert not {t.name for t in OWNER_TOOLS} & bound


def test_ctx_hidden_from_model():
    for t in OWNER_TOOLS:
        assert "ctx" not in t.tool_call_schema.model_json_schema().get("properties", {})


async def test_owner_sees_margins(ctx, product):
    [p] = await run(ctx, "owner_search_products", keyword="panjabi")
    assert p["min_floor_price"] == "1200.00" and p["max_discount_pct"] == "10.00"


async def test_low_stock(ctx, product):
    assert [p["sku"] for p in await run(ctx, "list_low_stock_products", threshold=5)] == ["PJ-01"]
    assert await run(ctx, "list_low_stock_products", threshold=4) == []


async def test_list_orders_and_sales_summary(ctx, order):
    [listed] = await run(ctx, "list_orders", status="confirmed", last_days=1)
    assert listed["id"] == str(order.id) and listed["customer_phone"] == "01712345678"

    summary = await run(ctx, "get_sales_summary", last_days=1)
    assert summary["orders"] == 1
    assert summary["order_value"] == order.total_amount  # 2 x 1500 + 60
    assert summary["delivered_value"] == 0


async def test_cancel_restores_stock_and_counts_out_of_value(ctx, order, product):
    assert product.stock_qty == 3
    result = await run(ctx, "update_order_status", order_id=str(order.id), status="cancelled")
    assert result["status"] == "cancelled"
    assert product.stock_qty == 5
    assert (await run(ctx, "get_sales_summary"))["order_value"] == 0


async def test_booking_without_tracking_id_fails(ctx, order):
    from app.core.exceptions.errors import BadRequestError

    with pytest.raises(BadRequestError):
        await run(ctx, "update_order_status", order_id=str(order.id), status="booked")


async def test_update_product_only_changes_given_fields(ctx, product):
    result = await run(ctx, "update_product", product_id=str(product.id), stock_qty=20)
    assert result["stock_qty"] == 20 and result["selling_price"] == "1500.00"


async def test_conversation_scoped_to_page(ctx, customer):
    await ctx.message_repo.create_message(customer.id, MessageRole.USER, "price?")
    convo = await run(ctx, "get_customer_conversation", customer_id=str(customer.id))
    assert [m["content"] for m in convo["messages"]] == ["price?"]

    from app.core.exceptions.errors import NotFoundError
    import uuid
    with pytest.raises(NotFoundError):
        await run(ctx, "get_customer_conversation", customer_id=str(uuid.uuid4()))
