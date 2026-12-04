from unittest.mock import AsyncMock, patch

import pytest
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from app.modules.customers.repositories import CustomerRepository
from app.modules.delivery.repositories import DeliveryRepository
from app.modules.facebook.webhook.schemas import WebhookMessagingEventSchema
from app.modules.facebook.webhook.services import WebhookService
from app.modules.knowledge.repositories import KnowledgeRepository
from app.modules.knowledge.services import KnowledgeService
from app.modules.messages.models import MessageRole
from app.modules.messages.repositories import MessageRepository
from app.modules.orders.repositories import OrderRepository
from app.modules.orders.services import OrderService
from app.modules.pages.repositories import PagesRepository
from app.modules.products.repositories import ProductRepository
from app.modules.products.services import ProductService

pytestmark = pytest.mark.anyio

LLM = "app.integrations.llm.agent.llm_with_tools"


def make_event(page, mid="m_1", text="hi"):
    return WebhookMessagingEventSchema.model_validate(
        {
            "sender": {"id": "psid-new"},
            "recipient": {"id": page.facebook_id},
            "message": {"mid": mid, "text": text},
        }
    )


def make_service(db_session, facebook_client=None):
    product_repo = ProductRepository(db_session)
    customer_repo = CustomerRepository(db_session)
    return WebhookService(
        session=db_session,
        facebook_client=facebook_client or AsyncMock(),
        pages_repo=PagesRepository(db_session),
        customer_repo=customer_repo,
        message_repo=MessageRepository(db_session),
        product_service=ProductService(product_repo),
        order_service=OrderService(
            OrderRepository(db_session), product_repo, customer_repo, DeliveryRepository(db_session)
        ),
        knowledge_service=KnowledgeService(KnowledgeRepository(db_session)),
    )


def fake_llm(*responses):
    # the loop mutates the messages list, so record a copy of what each call saw
    fake = AsyncMock()
    fake.calls = []
    replies = iter(responses)

    async def ainvoke(messages):
        fake.calls.append(list(messages))
        return next(replies)

    fake.ainvoke.side_effect = ainvoke
    return fake


async def test_stores_both_messages_and_dedupes(db_session, page):
    facebook_client = AsyncMock()
    service = make_service(db_session, facebook_client)

    with patch(LLM, fake_llm(AIMessage(content="hello!"))):
        await service.reply_to_page_message(make_event(page))
        await service.reply_to_page_message(make_event(page))  # meta retry

    customer = await CustomerRepository(db_session).get_customer_by_psid(page.id, "psid-new")
    history = await MessageRepository(db_session).get_recent_messages(customer.id)
    assert [(m.role, m.content) for m in history] == [
        (MessageRole.USER, "hi"),
        (MessageRole.MODEL, "hello!"),
    ]
    assert history[0].mid == "m_1"
    facebook_client.send_message.assert_awaited_once()


async def test_model_gets_system_prompt_then_history(db_session, page):
    llm = fake_llm(AIMessage(content="hello!"))
    with patch(LLM, llm):
        await make_service(db_session).reply_to_page_message(make_event(page))

    sent = llm.calls[0]
    assert isinstance(sent[0], SystemMessage)
    assert page.name in sent[0].content
    # the stored user message is sent once, not duplicated
    assert [type(m) for m in sent[1:]] == [HumanMessage]


async def test_tool_call_round_trip_hides_margin_fields(db_session, page, product):
    tool_call = AIMessage(
        content="",
        tool_calls=[{"name": "search_page_products", "args": {"keyword": product.name}, "id": "c1"}],
    )
    llm = fake_llm(tool_call, AIMessage(content="We have it!"))
    facebook_client = AsyncMock()

    with patch(LLM, llm):
        await make_service(db_session, facebook_client).reply_to_page_message(make_event(page))

    second_call = llm.calls[1]
    tool_msg = second_call[-1]
    assert isinstance(tool_msg, ToolMessage) and tool_msg.tool_call_id == "c1"
    assert product.name in tool_msg.content
    assert "min_floor_price" not in tool_msg.content
    assert "max_discount_pct" not in tool_msg.content
    assert facebook_client.send_message.await_args.kwargs["message"] == {"text": "We have it!"}


async def test_bad_tool_args_go_back_to_model_as_error(db_session, page):
    tool_call = AIMessage(
        content="",
        tool_calls=[{"name": "search_page_products", "args": {"keyword": 123}, "id": "c1"}],
    )
    llm = fake_llm(tool_call, AIMessage(content="ok"))

    with patch(LLM, llm):
        await make_service(db_session).reply_to_page_message(make_event(page))

    tool_msg = llm.calls[1][-1]
    assert "Invalid arguments" in tool_msg.content


async def test_endless_tool_calls_fall_back(db_session, page):
    tool_call = AIMessage(
        content="", tool_calls=[{"name": "search_page_products", "args": {}, "id": "c1"}]
    )
    facebook_client = AsyncMock()

    with patch(LLM, fake_llm(*[tool_call] * 5)):
        await make_service(db_session, facebook_client).reply_to_page_message(make_event(page))

    sent_text = facebook_client.send_message.await_args.kwargs["message"]["text"]
    assert "check with the team" in sent_text


async def test_ignores_messages_while_assistant_is_off(db_session, page):
    page.assistant_enabled = False
    facebook_client = AsyncMock()
    llm = fake_llm()
    with patch(LLM, llm):
        await make_service(db_session, facebook_client).reply_to_page_message(make_event(page))
    assert llm.calls == []
    facebook_client.send_message.assert_not_awaited()
