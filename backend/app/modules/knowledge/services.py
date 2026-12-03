import uuid

from sqlalchemy.exc import IntegrityError

from app.core.exceptions.errors import BadRequestError, ConflictError, NotFoundError
from app.modules.knowledge.models import KnowledgeEntry, KnowledgeType
from app.modules.knowledge.repositories import KnowledgeRepository
from app.modules.knowledge.schemas import (
    CONTENT_MAX,
    KnowledgeEntryCreate,
    KnowledgeEntryUpdate,
)


def check_content_length(type: KnowledgeType, content: str) -> None:
    if len(content) > CONTENT_MAX[type]:
        raise BadRequestError(
            f"{type.value} content can be at most {CONTENT_MAX[type]} characters."
        )


class KnowledgeService:
    def __init__(self, knowledge_repo: KnowledgeRepository):
        self.knowledge_repo = knowledge_repo

    async def create_entry(
        self, page_id: uuid.UUID, data: KnowledgeEntryCreate
    ) -> KnowledgeEntry:
        check_content_length(data.type, data.content)
        try:
            return await self.knowledge_repo.create_entry(
                {**data.model_dump(), "page_id": page_id}
            )
        except IntegrityError:
            # partial unique index: one of each policy per page
            raise ConflictError(f"{data.type.value} for this page")

    async def get_entry(
        self, page_id: uuid.UUID, entry_id: uuid.UUID
    ) -> KnowledgeEntry:
        entry = await self.knowledge_repo.get_entry_by_id(entry_id)
        if not entry or entry.page_id != page_id:
            raise NotFoundError("Knowledge entry")
        return entry

    async def list_entries(self, page_id: uuid.UUID, **filters) -> list[KnowledgeEntry]:
        return await self.knowledge_repo.list_entries(page_id, **filters)

    async def update_entry(
        self, page_id: uuid.UUID, entry_id: uuid.UUID, data: KnowledgeEntryUpdate
    ) -> KnowledgeEntry:
        entry = await self.get_entry(page_id, entry_id)
        changes = data.model_dump(exclude_unset=True, exclude_none=True)
        new_type = KnowledgeType(changes.get("type", entry.type))
        check_content_length(new_type, changes.get("content", entry.content))
        try:
            return await self.knowledge_repo.update_entry(entry, changes)
        except IntegrityError:
            raise ConflictError(f"{new_type.value} for this page")

    async def delete_entry(self, page_id: uuid.UUID, entry_id: uuid.UUID) -> None:
        entry = await self.get_entry(page_id, entry_id)
        await self.knowledge_repo.delete_entry(entry)
