import json
from contextlib import asynccontextmanager

import pytest
from mcp.server.mcpserver.exceptions import ResourceError, ToolError
from mcp.shared.exceptions import MCPError
from mcp.types import (
    CallToolResult,
    EmbeddedResource,
    GetPromptResult,
    TextContent,
    TextResourceContents,
)

import app.mcp.dependencies as deps
from app.integrations.llm.agent import llm_with_tools
from app.mcp.server import mcp
from app.modules.messages.models import MessageRole
from app.modules.orders.schemas import OrderCreate, OrderItemCreate

pytestmark = pytest.mark.anyio

OWNER_TOOL_NAMES = {
    "owner_search_products",
    "list_low_stock_products",
    "list_orders",
    "get_order",
    "get_sales_summary",
    "get_customer_conversation",
    "update_order_status",
    "update_product",
    "book_with_courier",
    "check_courier_status",
}


@pytest.fixture
async def ctx(db_session, page, monkeypatch):
    # the real owner_context, on the test session and test page
    @asynccontextmanager
    async def test_session():
        yield db_session

    monkeypatch.setattr(deps, "SessionLocal", test_session)
    monkeypatch.setattr(deps, "stdio_page_id", page.id)  # stands in for a verified token
    async with deps.owner_context() as ctx:
        yield ctx


async def run(ctx, name, **args):
    result = await mcp.call_tool(name, args)
    assert isinstance(result, CallToolResult)
    # list returns come back structured as {"result": [...]}; plain dicts as JSON text
    if result.structured_content:
        return result.structured_content["result"]
    [text] = result.content
    assert isinstance(text, TextContent)
    return json.loads(text.text)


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


async def test_owner_tools_registered_on_mcp():
    assert {t.name for t in await mcp.list_tools()} == OWNER_TOOL_NAMES


def test_owner_tools_not_given_to_customer_agent():
    bound = {t["function"]["name"] for t in llm_with_tools.kwargs["tools"]}
    assert not OWNER_TOOL_NAMES & bound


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
    assert summary["order_value"] == str(order.total_amount)  # 2 x 1500 + 60
    assert summary["delivered_value"] == "0.00"


async def test_cancel_restores_stock_and_counts_out_of_value(ctx, order, product):
    assert product.stock_qty == 3
    result = await run(ctx, "update_order_status", order_id=str(order.id), status="cancelled")
    assert result["status"] == "cancelled"
    assert product.stock_qty == 5
    assert (await run(ctx, "get_sales_summary"))["order_value"] == "0.00"


async def test_booking_without_tracking_id_fails(ctx, order):
    with pytest.raises(ToolError, match="tracking"):
        await run(ctx, "update_order_status", order_id=str(order.id), status="booked")


async def test_update_product_only_changes_given_fields(ctx, product):
    result = await run(ctx, "update_product", product_id=str(product.id), stock_qty=20)
    assert result["stock_qty"] == 20 and result["selling_price"] == "1500.00"


async def test_conversation_scoped_to_page(ctx, customer):
    await ctx.message_repo.create_message(customer.id, MessageRole.USER, "price?")
    convo = await run(ctx, "get_customer_conversation", customer_id=str(customer.id))
    assert [m["content"] for m in convo["messages"]] == ["price?"]

    with pytest.raises(ToolError, match="Customer not found"):
        await run(ctx, "get_customer_conversation", customer_id="00000000-0000-0000-0000-000000000000")


async def test_book_with_courier_reports_each_order(ctx, order, product):
    # the fixture order's address is one word; the mock courier refuses it
    good = await ctx.order_service.create_order(
        ctx.page.id,
        OrderCreate(
            customer_psid="psid-2",
            customer_name="Karim",
            customer_phone="01812345678",
            customer_address="House 4, Road 2, Dhanmondi",
            delivery_zone="inside_dhaka",
            items=[OrderItemCreate(product_id=product.id, quantity=1)],
        ),
    )
    result = await run(
        ctx, "book_with_courier", order_ids=[str(order.id), str(good.id)], rider_note="Call first"
    )
    assert result["courier"] == "Mock courier"
    assert result["booked"] == 1
    refused, booked = result["results"]
    assert not refused["ok"] and "Address" in refused["error"]
    assert booked["ok"] and booked["tracking_id"].startswith("MOCK-")
    assert (await run(ctx, "get_order", order_id=str(good.id)))["status"] == "booked"


async def test_check_courier_status_syncs_booked_parcels(ctx, product):
    order = await ctx.order_service.create_order(
        ctx.page.id,
        OrderCreate(
            customer_psid="psid-2",
            customer_name="Karim",
            customer_phone="01812345678",
            customer_address="House 4, Road 2, Dhanmondi",
            delivery_zone="inside_dhaka",
            items=[OrderItemCreate(product_id=product.id, quantity=1)],
        ),
    )
    await run(ctx, "book_with_courier", order_ids=[str(order.id)])
    result = await run(ctx, "check_courier_status")
    assert result["checked"] == 1
    # the mock may stall or move it on; either way it stays a valid courier status
    status = (await run(ctx, "get_order", order_id=str(order.id)))["status"]
    assert status in {"booked", "in_transit"}


async def read(uri):
    result = await mcp.read_resource(uri)
    assert isinstance(result, list)
    [content] = result
    return json.loads(content.content)


async def test_owner_resources_registered():
    assert {str(r.uri) for r in await mcp.list_resources()} == {
        "products://low-stock",
        "reports://sales-summary",
    }
    assert [t.uri_template for t in await mcp.list_resource_templates()] == ["orders://{order_id}"]


async def test_resources_read_the_owners_data(ctx, order, product):
    # the order took 2 of 5, leaving 3
    assert [p["sku"] for p in await read("products://low-stock")] == ["PJ-01"]
    assert (await read("reports://sales-summary"))["order_value"] == str(order.total_amount)
    assert (await read(f"orders://{order.id}"))["customer_phone"] == "01712345678"


async def test_order_resource_reports_bad_ids(ctx):
    with pytest.raises(ResourceError, match="Order not found"):
        await read("orders://00000000-0000-0000-0000-000000000000")
    with pytest.raises(ResourceError, match="valid order id"):
        await read("orders://nope")


async def prompt(name, **args):
    result = await mcp.get_prompt(name, args)
    assert isinstance(result, GetPromptResult)
    attached, ask = result.messages[0].content, result.messages[1].content
    assert isinstance(attached, EmbeddedResource) and isinstance(ask, TextContent)
    assert isinstance(attached.resource, TextResourceContents)
    return json.loads(attached.resource.text), ask.text


async def test_owner_prompts_registered():
    assert {p.name for p in await mcp.list_prompts()} == {"daily_briefing", "restock_plan"}


async def test_daily_briefing_attaches_low_stock(ctx, product):
    low, ask = await prompt("daily_briefing", last_days="3")
    assert [p["sku"] for p in low] == ["PJ-01"]
    assert "get_sales_summary(last_days=3)" in ask


async def test_restock_plan_uses_the_threshold(ctx, product):
    low, ask = await prompt("restock_plan", threshold="4", last_days="14")
    assert low == []  # 5 in stock, above 4
    assert "list_orders(last_days=14" in ask


async def test_prompt_rejects_bad_numbers(ctx):
    with pytest.raises(MCPError, match="last_days must be a whole number"):
        await prompt("daily_briefing", last_days="soon")
    with pytest.raises(MCPError, match="threshold"):
        await prompt("restock_plan", threshold="-1")


def test_mcp_accepts_the_public_host():
    from urllib.parse import urlsplit

    from mcp.server.transport_security import TransportSecurityMiddleware

    from app.core.config import get_settings
    from app.mcp.server import transport_security

    check = TransportSecurityMiddleware(transport_security)
    assert check._validate_host(urlsplit(get_settings().API_URL).netloc)
    assert check._validate_host("localhost:8000")
    assert not check._validate_host("evil.example")
