import logging
import re
from datetime import UTC, datetime, timedelta

import httpx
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
# Messenger's limit for one text message
MAX_TEXT = 2000

logger = logging.getLogger("uvicorn.error")

# markdown the model may still slip in; Messenger would show the raw symbols
MARKDOWN = [
    (re.compile(r"\*\*(.+?)\*\*|__(.+?)__"), lambda m: m[1] or m[2]),  # bold
    (re.compile(r"`([^`]+)`"), r"\1"),  # code
    (re.compile(r"\[([^\]]+)\]\((\S+?)\)"), r"\1: \2"),  # [text](url)
    (re.compile(r"^#{1,6}[ \t]+", re.MULTILINE), ""),  # headings
    (re.compile(r"^[ \t]*[-*][ \t]+", re.MULTILINE), "• "),  # bullets
    (
        re.compile(r"^\[Photos sent:.*\]$", re.MULTILINE),
        "",
    ),  # our marker, never the model's
    (re.compile(r"\n{3,}"), "\n\n"),
]


def messenger_photo(url: str) -> str:
    # Messenger rejected our webp uploads; Cloudinary converts on the fly
    return url.replace("/image/upload/", "/image/upload/f_jpg/", 1)


def messenger_texts(reply: str) -> list[str]:
    """The reply as plain-text Messenger messages, split at paragraphs if it's too long."""
    for pattern, repl in MARKDOWN:
        reply = pattern.sub(repl, reply)
    parts: list[str] = []
    for para in reply.strip().split("\n\n"):
        if parts and len(parts[-1]) + 2 + len(para) <= MAX_TEXT:
            parts[-1] += "\n\n" + para
        else:
            # shortcut: a single paragraph over 2000 chars is cut, never seen from a chat reply
            parts.append(para[:MAX_TEXT])
    return parts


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
        if not page.assistant_enabled:
            # not live yet (or switched off): the owner answers in their meta inbox
            return

        # meta (and our task retries) can deliver the same message twice
        if await self.message_repo.message_exists(event.message.mid):
            return

        customer = await self.customer_repo.get_customer_by_psid(
            page.id, event.sender.id
        )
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

        ctx = ToolContext(
            session=self.session,
            page=page,
            customer=customer,
            product_service=self.product_service,
            order_service=self.order_service,
            knowledge_service=self.knowledge_service,
        )
        texts = messenger_texts(await run_agent(conversation_history, ctx))

        # stored before sending: if the send fails the task's transaction rolls back
        # both messages, so the retry starts clean
        saved = "\n\n".join(texts)
        if ctx.photo_products:
            # the model reads this next turn, so it doesn't send the same photos again
            saved += f"\n\n[Photos sent: {', '.join(ctx.photo_products)}]"
        reply = await self.message_repo.create_message(
            customer.id, MessageRole.MODEL, saved
        )

        send = {
            "page_id": page.facebook_id,
            "page_access_token": page.access_token,
            "recipient_id": event.sender.id,
            "messaging_type": MessagingType.RESPONSE,
        }
        for text in texts:
            await self.facebook_client.send_message(**send, message={"text": text})

        # best effort: the text is out, so a broken photo must not fail (and resend) it
        if ctx.photos and not await self._send_photos(send, ctx.photos):
            # none arrived: don't tell the model next turn that they were sent
            reply.content = "\n\n".join(texts)

    async def _send_photos(self, send: dict, urls: list[str]) -> bool:
        """All photos as one grouped message; one by one if Facebook refuses the group.
        Returns whether any photo arrived."""
        photos = [
            {"type": "image", "payload": {"url": messenger_photo(u)}} for u in urls
        ]
        messages = [{"attachment": p} for p in photos]
        if len(photos) > 1:
            messages.insert(0, {"attachments": photos})
        sent_any = False
        for message in messages:
            try:
                await self.facebook_client.send_message(**send, message=message)
            except Exception as e:
                # facebook explains a 400 in the body
                reason = e.response.text if isinstance(e, httpx.HTTPStatusError) else e
                logger.exception(f"[messenger] photos not sent: {reason} {message}")
                continue
            sent_any = True
            if "attachments" in message:
                break  # the whole group went through
        return sent_any
