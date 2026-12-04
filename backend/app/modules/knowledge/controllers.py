import uuid

from fastapi import APIRouter, Query, status

from app.db.session import SessionDep
from app.modules.knowledge.dependencies import KnowledgeServiceDep
from app.modules.knowledge.models import KnowledgeType
from app.modules.knowledge.schemas import (
    KnowledgeEntryCreate,
    KnowledgeEntryResponse,
    KnowledgeEntryUpdate,
    KnowledgeSearchResult,
)
from app.modules.pages.dependencies import PageIdDep
from app.workers.tasks.embeddings import ingest_entry_task

router = APIRouter(prefix="/pages/{page_id}/knowledge", tags=["knowledge"])


@router.post(
    "/", response_model=KnowledgeEntryResponse, status_code=status.HTTP_201_CREATED
)
async def create_entry(
    page_id: PageIdDep,
    data: KnowledgeEntryCreate,
    service: KnowledgeServiceDep,
    session: SessionDep,
):
    result = await service.create_entry(page_id, data)

    # - schedule bg embedding
    await session.commit()  # commit the changes made by the service before scheduling embedding task
    await ingest_entry_task.kiq(entry_id=result.id)

    return result


@router.get("/", response_model=list[KnowledgeEntryResponse])
async def list_entries(
    page_id: PageIdDep,
    service: KnowledgeServiceDep,
    type: KnowledgeType | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    return await service.list_entries(
        page_id, type=type, limit=limit, offset=offset
    )


@router.get("/search", response_model=list[KnowledgeSearchResult])
async def search_knowledge(
    page_id: PageIdDep,
    service: KnowledgeServiceDep,
    q: str = Query(min_length=1, max_length=500),
    limit: int = Query(default=5, ge=1, le=20),
):
    final_resut: list[KnowledgeSearchResult] = []

    search_result = await service.search(page_id, q, limit)

    for chunk, distance in search_result:
        final_resut.append(
            KnowledgeSearchResult(
                chunk_id=chunk.id,
                entry_id=chunk.entry_id,
                product_id=chunk.product_id,
                content=chunk.content,
                distance=distance,
            )
        )
    return final_resut


@router.get("/{entry_id}", response_model=KnowledgeEntryResponse)
async def get_entry(
    page_id: PageIdDep, entry_id: uuid.UUID, service: KnowledgeServiceDep
):
    return await service.get_entry(page_id, entry_id)


@router.patch("/{entry_id}", response_model=KnowledgeEntryResponse)
async def update_entry(
    page_id: PageIdDep,
    entry_id: uuid.UUID,
    data: KnowledgeEntryUpdate,
    service: KnowledgeServiceDep,
    session: SessionDep,
):
    entry = await service.update_entry(page_id, entry_id, data)
    await session.commit()  # the worker must see the new content
    # every editable field changes the chunks; an empty PATCH doesn't
    if data.model_fields_set:
        await ingest_entry_task.kiq(entry_id=entry.id)
    return entry


@router.delete("/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_entry(
    page_id: PageIdDep, entry_id: uuid.UUID, service: KnowledgeServiceDep
):
    await service.delete_entry(page_id, entry_id)
