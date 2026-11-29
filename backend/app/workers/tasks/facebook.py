from typing import Annotated

from taskiq import TaskiqDepends

from app.modules.facebook.webhook.schemas import WebhookMessagingEventSchema
from app.modules.facebook.webhook.services import WebhookService
from app.workers.broker import broker
from app.workers.dependencies import WorkerSessionDep, get_webhook_service


@broker.task(retry_on_error=True, max_retries=5)
async def reply_to_page_message_task(
    event_data: dict,
    service: Annotated[WebhookService, TaskiqDepends(get_webhook_service)],
    session: WorkerSessionDep,  # same instance the service got
):
    event = WebhookMessagingEventSchema.model_validate(event_data)
    await service.reply_to_page_message(event)
    await session.commit()
