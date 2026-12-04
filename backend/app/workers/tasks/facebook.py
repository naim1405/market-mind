import uuid
from typing import Annotated

from sqlalchemy.ext.asyncio import AsyncSession
from taskiq import TaskiqDepends

from app.core.http import http_client
from app.modules.facebook.client import FacebookClient
from app.modules.facebook.webhook.schemas import WebhookMessagingEventSchema
from app.modules.facebook.webhook.services import WebhookService
from app.modules.pages.repositories import PagesRepository
from app.workers.broker import broker
from app.workers.dependencies import (
    WorkerSessionDep,
    get_webhook_service,
    get_worker_session,
)


@broker.task(retry_on_error=True, max_retries=5)
async def reply_to_page_message_task(
    event_data: dict,
    service: Annotated[WebhookService, TaskiqDepends(get_webhook_service)],
    session: WorkerSessionDep,  # same instance the service got
):
    event = WebhookMessagingEventSchema.model_validate(event_data)
    await service.reply_to_page_message(event)
    await session.commit()


def get_facebook_client() -> FacebookClient:
    return FacebookClient(http_client)


# subscribe our app to a newly connected page's messages; only the id goes through
# Redis, the page token is read from the db
@broker.task(retry_on_error=True, max_retries=5)
async def subscribe_page_task(
    page_id: uuid.UUID,
    session: AsyncSession = TaskiqDepends(get_worker_session),
    facebook_client: FacebookClient = TaskiqDepends(get_facebook_client),
) -> None:
    page = await PagesRepository(session).get_page_by_id(page_id)
    if page is None:  # disconnected before the task ran
        return
    if not await facebook_client.subscribe_to_page(
        page_id=page.facebook_id, page_access_token=page.access_token
    ):
        raise RuntimeError(f"Facebook refused the webhook subscription for page {page_id}")
