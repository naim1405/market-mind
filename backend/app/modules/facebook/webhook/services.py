from datetime import UTC, datetime, timedelta

from langchain_core.messages import SystemMessage
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.llm.agent import run_agent
from app.integrations.llm.helpers import create_history_from_messages
from app.integrations.llm.prompts import build_system_prompt
from app.integrations.llm.tools import ToolContext
from app.modules.customers.repositories import CustomerRepository
from app.modules.facebook.client import FacebookClient
from app.modules.facebook.schemas import MessagingType
from app.modules.facebook.webhook.schemas import WebhookMessagingEventSchema
from app.modules.knowledge.services import KnowledgeService
from app.modules.messages.models import MessageRole
from app.modules.messages.repositories import MessageRepository
from app.modules.orders.services import OrderService
from app.modules.pages.repositories import PagesRepository
from app.modules.products.services import ProductService

# history sent to the model: at most this many messages, none older than this
HISTORY_LIMIT = 20
HISTORY_MAX_AGE = timedelta(days=3)


class WebhookService:
    def __init__(
        self,
        session: AsyncSession,
        facebook_client: FacebookClient,
        pages_repo: PagesRepository,
        customer_repo: CustomerRepository,
        message_repo: MessageRepository,
        product_service: ProductService,
        order_service: OrderService,
        knowledge_service: KnowledgeService,
    ):
        self.session = session
        self.facebook_client = facebook_client
        self.pages_repo = pages_repo
        self.customer_repo = customer_repo
        self.message_repo = message_repo
        self.product_service = product_service
        self.order_service = order_service
        self.knowledge_service = knowledge_service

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

        core = await self.knowledge_service.list_entries(
            page_id=page.id, always_include=True, limit=10
        )
        core_data: list[str] = [f"{item.title}\n{item.content}" for item in core]
        conversation_history = [
            SystemMessage(content=build_system_prompt(page.name, core_data)),
            *create_history_from_messages(history),
        ]

        ctx = ToolContext(
            session=self.session,
            page=page,
            customer=customer,
            product_service=self.product_service,
            order_service=self.order_service,
            knowledge_service=self.knowledge_service,
        )
        reply_text = await run_agent(conversation_history, ctx)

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
