from unittest.mock import AsyncMock, patch

import pytest
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from app.modules.customers.repositories import CustomerRepository
from app.modules.facebook.webhook.schemas import WebhookMessagingEventSchema
from app.modules.facebook.webhook.services import WebhookService
from app.modules.messages.models import MessageRole
from app.modules.messages.repositories import MessageRepository
from app.modules.pages.repositories import PagesRepository

pytestmark = pytest.mark.anyio


def make_event(page, mid="m_1", text="hi"):
    return WebhookMessagingEventSchema.model_validate(
        {
            "sender": {"id": "psid-new"},
            "recipient": {"id": page.facebook_id},
            "message": {"mid": mid, "text": text},
        }
    )


async def test_stores_both_messages_and_dedupes(db_session, page):
    facebook_client = AsyncMock()
    service = WebhookService(
        facebook_client=facebook_client,
        pages_repo=PagesRepository(db_session),
        customer_repo=CustomerRepository(db_session),
        message_repo=MessageRepository(db_session),
    )

    fake_llm = AsyncMock()
    fake_llm.ainvoke.return_value = AIMessage(content="hello!")
    with patch("app.modules.facebook.webhook.services.llm", fake_llm):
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
    service = WebhookService(
        facebook_client=AsyncMock(),
        pages_repo=PagesRepository(db_session),
        customer_repo=CustomerRepository(db_session),
        message_repo=MessageRepository(db_session),
    )
    fake_llm = AsyncMock()
    fake_llm.ainvoke.return_value = AIMessage(content="hello!")

    with patch("app.modules.facebook.webhook.services.llm", fake_llm):
        await service.reply_to_page_message(make_event(page, text="hi"))

    sent = fake_llm.ainvoke.await_args.args[0]
    assert isinstance(sent[0], SystemMessage)
    assert page.name in sent[0].content
    # the stored user message is sent once, not duplicated
    assert [type(m) for m in sent[1:]] == [HumanMessage]
