from datetime import UTC, datetime, timedelta

from langchain_core.messages import SystemMessage

from app.integrations.llm.client import llm
from app.integrations.llm.helpers import create_history_from_messages
from app.integrations.llm.prompts import build_system_prompt
from app.modules.customers.repositories import CustomerRepository
from app.modules.facebook.client import FacebookClient
from app.modules.facebook.schemas import MessagingType
from app.modules.facebook.webhook.schemas import WebhookMessagingEventSchema
from app.modules.messages.models import MessageRole
from app.modules.messages.repositories import MessageRepository
from app.modules.pages.repositories import PagesRepository

# history sent to the model: at most this many messages, none older than this
HISTORY_LIMIT = 20
HISTORY_MAX_AGE = timedelta(days=3)


class WebhookService:
    def __init__(
        self,
        facebook_client: FacebookClient,
        pages_repo: PagesRepository,
        customer_repo: CustomerRepository,
        message_repo: MessageRepository,
    ):
        self.facebook_client = facebook_client
        self.pages_repo = pages_repo
        self.customer_repo = customer_repo
        self.message_repo = message_repo

    # reply to a message a customer sent to one of our pages
    async def reply_to_page_message(self, event: WebhookMessagingEventSchema):
        page = await self.pages_repo.get_page_by_facebook_id(event.recipient.id)
        if not page:
            # page is not connected to any user in our db
            return

        # meta (and our task retries) can deliver the same message twice
        if await self.message_repo.message_exists(event.message.mid):
            return

        customer = await self.customer_repo.get_customer_by_psid(page.id, event.sender.id)
        if not customer:
            customer = await self.customer_repo.create_customer(
                {"page_id": page.id, "psid": event.sender.id}
            )

        await self.message_repo.create_message(
            customer.id, MessageRole.USER, event.message.text, mid=event.message.mid
        )
        # includes the message just stored, oldest first
        history = await self.message_repo.get_recent_messages(
            customer.id,
            limit=HISTORY_LIMIT,
            since=datetime.now(UTC) - HISTORY_MAX_AGE,
        )
        conversation_history = [
            SystemMessage(content=build_system_prompt(page.name)),
            *create_history_from_messages(history),
        ]

        reply = await llm.ainvoke(conversation_history)
        reply_text = reply.text

        # stored before sending: if the send fails the task's transaction rolls back
        # both messages, so the retry starts clean
        await self.message_repo.create_message(customer.id, MessageRole.MODEL, reply_text)

        await self.facebook_client.send_message(
            page_id=page.facebook_id,
            page_access_token=page.access_token,
            recipient_id=event.sender.id,
            message={"text": reply_text},
            messaging_type=MessagingType.RESPONSE,
        )
