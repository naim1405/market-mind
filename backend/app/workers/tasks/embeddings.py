import uuid
from typing import Annotated

from taskiq import TaskiqDepends

from app.modules.knowledge.services import KnowledgeService
from app.workers.broker import broker
from app.workers.dependencies import (
    WorkerSessionDep,
    get_knowledge_service,
)


@broker.task(retry_on_error=True, max_retries=5)
async def ingest_entry_task(
    entry_id: uuid.UUID,
    service: Annotated[KnowledgeService, TaskiqDepends(get_knowledge_service)],
    session: WorkerSessionDep,  # same instance the service got
):
    await service.ingest_entry(entry_id=entry_id)
    await session.commit()  # commit the changes made by the service
