from unittest.mock import patch

import pytest
from langchain_core.messages import AIMessage
from sqlalchemy import func, select

from app.modules.customers.models import Customer
from app.modules.knowledge.models import KnowledgeEntry, KnowledgeType
from app.modules.orders.models import Order
from tests.webhook.test_service import LLM, fake_llm

pytestmark = pytest.mark.anyio


def url(page):
    return f"/api/v1/pages/{page.id}/test-chat"


def chat(*texts):
    return {"messages": [{"role": "user", "content": t} for t in texts]}


@pytest.fixture
async def ready_page(db_session, page, product):
    db_session.add_all(
        KnowledgeEntry(page_id=page.id, type=t, title=t.value, content="...")
        for t in (
            KnowledgeType.SHOP_INFO,
            KnowledgeType.SHIPPING_POLICY,
            KnowledgeType.RETURN_POLICY,
        )
    )
    await db_session.flush()
    return page


async def test_needs_finished_setup(client, page):
    res = await client.post(url(page), json=chat("hi"))
    assert res.status_code == 400
    assert "setup" in res.text


async def test_last_message_must_be_the_customers(client, ready_page):
    body = {
        "messages": [
            {"role": "user", "content": "hi"},
            {"role": "model", "content": "hello"},
        ]
    }
    assert (await client.post(url(ready_page), json=body)).status_code == 422


async def test_dry_run_order_is_rolled_back_and_traced(
    client, db_session, ready_page, product
):
    order_call = AIMessage(
        content="",
        tool_calls=[
            {
                "name": "confirm_order",
                "args": {
                    "items": [{"product_id": str(product.id), "quantity": 2}],
                    "customer_name": "Karim",
                    "customer_phone": "01712345678",
                    "customer_address": "Agrabad, Chattogram",
                    "delivery_zone": "outside_dhaka",
                },
                "id": "c1",
            }
        ],
    )
    with patch(LLM, fake_llm(order_call, AIMessage(content="Order placed!"))):
        res = await client.post(
            url(ready_page), json=chat("2 panjabi please", "yes confirm")
        )

    assert res.status_code == 200, res.text
    body = res.json()
    assert body["reply"] == "Order placed!"
    [step] = body["steps"]
    assert step["tool"] == "confirm_order"
    assert step["args"]["customer_name"] == "Karim"
    assert step["result"]["total"] == "3120.00"  # the tool really ran: 2 x 1500 + 120

    # ...and nothing it wrote is left behind
    assert await db_session.scalar(select(func.count()).select_from(Order)) == 0
    assert await db_session.scalar(select(func.count()).select_from(Customer)) == 0
    await db_session.refresh(product)
    assert product.stock_qty == 5
    await db_session.refresh(ready_page)
    assert ready_page.tested_at is not None


async def test_other_page_is_404(client):
    import uuid

    res = await client.post(f"/api/v1/pages/{uuid.uuid4()}/test-chat", json=chat("hi"))
    assert res.status_code == 404


async def test_needs_login(anon_client, page):
    res = await anon_client.post(url(page), json=chat("hi"))
    assert res.status_code == 401
