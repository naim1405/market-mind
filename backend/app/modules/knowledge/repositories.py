import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.knowledge.models import KnowledgeEntry


class KnowledgeRepository:
    def __init__(self, session: AsyncSession):
        self.db_session = session

    async def create_entry(self, data: dict) -> KnowledgeEntry:
        entry = KnowledgeEntry(**data)
        self.db_session.add(entry)
        await self.db_session.flush()
        await self.db_session.refresh(entry)
        return entry

    async def get_entry_by_id(self, entry_id: uuid.UUID) -> KnowledgeEntry | None:
        return await self.db_session.get(KnowledgeEntry, entry_id)

    async def list_entries(
        self,
        page_id: uuid.UUID,
        always_include: bool | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[KnowledgeEntry]:
        stmt = select(KnowledgeEntry).where(KnowledgeEntry.page_id == page_id)
        if always_include is not None:
            stmt = stmt.where(KnowledgeEntry.always_include == always_include)
        stmt = (
            stmt.order_by(KnowledgeEntry.created_at.desc()).limit(limit).offset(offset)
        )
        result = await self.db_session.execute(stmt)
        return list(result.scalars().all())

    async def update_entry(self, entry: KnowledgeEntry, data: dict) -> KnowledgeEntry:
        for field, value in data.items():
            setattr(entry, field, value)
        await self.db_session.flush()
        # updated_at is set by the db on update; reload it so the response can read it
        await self.db_session.refresh(entry)
        return entry

    async def delete_entry(self, entry: KnowledgeEntry) -> None:
        await self.db_session.delete(entry)
        await self.db_session.flush()
