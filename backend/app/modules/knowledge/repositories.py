import uuid

from sqlalchemy import Text, cast, delete, func, literal_column, select, text
from sqlalchemy.dialects.postgresql import TSQUERY
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.knowledge.models import KnowledgeChunk, KnowledgeEntry, KnowledgeType


class KnowledgeRepository:
    def __init__(self, session: AsyncSession):
        self.db_session = session

    async def create_entry(self, data: dict) -> KnowledgeEntry:
        entry = KnowledgeEntry(**data)
        # savepoint: a unique-index conflict rolls back this insert, not the whole session
        async with self.db_session.begin_nested():
            self.db_session.add(entry)
        await self.db_session.refresh(entry)
        return entry

    async def get_entry_by_id(self, entry_id: uuid.UUID) -> KnowledgeEntry | None:
        return await self.db_session.get(KnowledgeEntry, entry_id)

    async def get_entry_for_update(self, entry_id: uuid.UUID) -> KnowledgeEntry | None:
        # row lock: concurrent ingests of one entry run one after another, so the last edit wins
        stmt = select(KnowledgeEntry).where(KnowledgeEntry.id == entry_id).with_for_update()
        return await self.db_session.scalar(stmt)

    async def list_entries(
        self,
        page_id: uuid.UUID,
        type: KnowledgeType | None = None,
        always_include: bool | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[KnowledgeEntry]:
        stmt = select(KnowledgeEntry).where(KnowledgeEntry.page_id == page_id)
        if type is not None:
            stmt = stmt.where(KnowledgeEntry.type == type)
        if always_include is not None:
            stmt = stmt.where(KnowledgeEntry.always_include == always_include)
        stmt = (
            stmt.order_by(KnowledgeEntry.created_at.desc()).limit(limit).offset(offset)
        )
        result = await self.db_session.execute(stmt)
        return list(result.scalars().all())

    async def update_entry(self, entry: KnowledgeEntry, data: dict) -> KnowledgeEntry:
        async with self.db_session.begin_nested():
            for field, value in data.items():
                setattr(entry, field, value)
        await self.db_session.refresh(entry)
        return entry

    async def delete_entry(self, entry: KnowledgeEntry) -> None:
        await self.db_session.delete(entry)
        await self.db_session.flush()

    # ---------- chunks ----------

    @staticmethod
    def _chunk_source(entry_id: uuid.UUID | None, product_id: uuid.UUID | None):
        if (entry_id is None) == (product_id is None):
            raise ValueError("pass exactly one of entry_id or product_id")
        if entry_id is not None:
            return KnowledgeChunk.entry_id == entry_id
        return KnowledgeChunk.product_id == product_id

    async def replace_chunks(
        self,
        page_id: uuid.UUID,
        chunks: list[tuple[str, list[float]]],
        entry_id: uuid.UUID | None = None,
        product_id: uuid.UUID | None = None,
    ) -> list[KnowledgeChunk]:
        """Swap a source's chunks for `chunks` (content, embedding) in order.
        Delete + insert, so re-running it for the same source is safe."""
        source = self._chunk_source(entry_id, product_id)
        rows = [
            KnowledgeChunk(
                page_id=page_id,
                entry_id=entry_id,
                product_id=product_id,
                chunk_index=i,
                content=content,
                embedding=embedding,
            )
            for i, (content, embedding) in enumerate(chunks)
        ]
        # savepoint: readers never see the source with half its chunks
        async with self.db_session.begin_nested():
            await self.db_session.execute(delete(KnowledgeChunk).where(source))
            self.db_session.add_all(rows)
        return rows

    async def list_chunks(
        self, entry_id: uuid.UUID | None = None, product_id: uuid.UUID | None = None
    ) -> list[KnowledgeChunk]:
        stmt = (
            select(KnowledgeChunk)
            .where(self._chunk_source(entry_id, product_id))
            .order_by(KnowledgeChunk.chunk_index)
        )
        return list((await self.db_session.scalars(stmt)).all())

    async def delete_chunks(
        self, entry_id: uuid.UUID | None = None, product_id: uuid.UUID | None = None
    ) -> None:
        await self.db_session.execute(
            delete(KnowledgeChunk).where(self._chunk_source(entry_id, product_id))
        )

    async def search(
        self, page_id: uuid.UUID, query_embedding: list[float], limit: int
    ) -> list[tuple[KnowledgeChunk, float]]:
        """Closest chunks by meaning, with cosine distance (lower is closer)."""
        # HNSW finds nearest rows across all pages and filters by page after;
        await self.db_session.execute(
            text("SET LOCAL hnsw.iterative_scan = strict_order")
        )
        distance = KnowledgeChunk.embedding.cosine_distance(query_embedding)
        stmt = (
            select(KnowledgeChunk, distance)
            .where(KnowledgeChunk.page_id == page_id)
            .order_by(distance)
            .limit(limit)
        )
        rows = (await self.db_session.execute(stmt)).all()
        return [(chunk, dist) for chunk, dist in rows]

    async def keyword_search(
        self, page_id: uuid.UUID, query: str, query_embedding: list[float], limit: int
    ) -> list[tuple[KnowledgeChunk, float]]:
        """Full Text Search"""
        vector = func.to_tsvector(literal_column("'simple'"), KnowledgeChunk.content)
        # plainto_tsquery tokenizes and escapes; swapping & for | means any word may match
        any_word = func.replace(
            cast(func.plainto_tsquery(literal_column("'simple'"), query), Text),
            "&",
            "|",
        )
        words = cast(any_word, TSQUERY)
        distance = KnowledgeChunk.embedding.cosine_distance(query_embedding)
        # @@ -> perform full text search on the given query tsvector representation
        # result is then ordered by closest distance to vector embedding
        # limit the result
        stmt = (
            select(KnowledgeChunk, distance)
            .where(KnowledgeChunk.page_id == page_id, vector.op("@@")(words))
            .order_by(func.ts_rank(vector, words).desc())
            .limit(limit)
        )
        rows = (await self.db_session.execute(stmt)).all()
        return [(chunk, dist) for chunk, dist in rows]
