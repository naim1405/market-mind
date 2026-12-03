import uuid

from sqlalchemy.ext.asyncio import AsyncSession
from taskiq import TaskiqDepends

from app.modules.knowledge.services import KnowledgeService
from app.workers.broker import broker
from app.workers.dependencies import (
    get_knowledge_service,
    get_worker_session,
)


@broker.task(retry_on_error=True, max_retries=5)
async def ingest_entry_task(
    entry_id: uuid.UUID,
    service: KnowledgeService = TaskiqDepends(get_knowledge_service),
    session: AsyncSession = TaskiqDepends(
        get_worker_session
    ),  # same instance the service got
):
    await service.ingest_entry(entry_id=entry_id)
    await session.commit()  # commit the changes made by the service
