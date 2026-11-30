import uuid

from app.core.exceptions.errors import NotFoundError
from app.modules.knowledge.models import KnowledgeEntry
from app.modules.knowledge.repositories import KnowledgeRepository
from app.modules.knowledge.schemas import KnowledgeEntryCreate, KnowledgeEntryUpdate


class KnowledgeService:
    def __init__(self, knowledge_repo: KnowledgeRepository):
        self.knowledge_repo = knowledge_repo

    async def create_entry(
        self, page_id: uuid.UUID, data: KnowledgeEntryCreate
    ) -> KnowledgeEntry:
        return await self.knowledge_repo.create_entry(
            {**data.model_dump(), "page_id": page_id}
        )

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
        return await self.knowledge_repo.update_entry(
            entry, data.model_dump(exclude_unset=True)
        )

    async def delete_entry(self, page_id: uuid.UUID, entry_id: uuid.UUID) -> None:
        entry = await self.get_entry(page_id, entry_id)
        await self.knowledge_repo.delete_entry(entry)
