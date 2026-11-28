from app.core.http import http_client
from app.db.session import SessionLocal
from app.modules.facebook.client import FacebookClient
from app.modules.facebook.webhook.schemas import WebhookMessagingEventSchema
from app.modules.customers.repositories import CustomerRepository
from app.modules.facebook.webhook.services import WebhookService
from app.modules.messages.repositories import MessageRepository
from app.modules.pages.repositories import PagesRepository
from app.workers.broker import broker


@broker.task(retry_on_error=True, max_retries=5)
async def reply_to_page_message_task(event_data: dict):
    event = WebhookMessagingEventSchema.model_validate(event_data)
    async with SessionLocal() as session:
        service = WebhookService(
            facebook_client=FacebookClient(http_client),
            pages_repo=PagesRepository(session=session),
            customer_repo=CustomerRepository(session=session),
            message_repo=MessageRepository(session=session),
        )
        await service.reply_to_page_message(event)
        await session.commit()
