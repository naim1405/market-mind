import uuid

from langchain_text_splitters import RecursiveCharacterTextSplitter
from sqlalchemy.exc import IntegrityError

from app.core.exceptions.errors import BadRequestError, ConflictError, NotFoundError
from app.integrations.embeddings.client import EmbeddingClient
from app.modules.knowledge.models import KnowledgeChunk, KnowledgeEntry, KnowledgeType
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


# each search contributes this many candidates before merging
SEARCH_CANDIDATES = 20
# RRF constant from the original paper; damps the gap between rank 1 and rank 2
RRF_K = 60


def reciprocal_rank_fusion(
    rankings: list[list[tuple[KnowledgeChunk, float]]],
) -> list[tuple[KnowledgeChunk, float]]:
    """Merge ranked lists: a chunk scores 1/(RRF_K + rank) per list it appears in.
    Ranks, not raw scores, so cosine distance and ts_rank never need comparing."""
    scores: dict[uuid.UUID, float] = {}
    found: dict[uuid.UUID, tuple[KnowledgeChunk, float]] = {}
    for ranking in rankings:
        for rank, (chunk, distance) in enumerate(ranking, start=1):
            scores[chunk.id] = scores.get(chunk.id, 0.0) + 1 / (RRF_K + rank)
            found[chunk.id] = (chunk, distance)
    return [found[i] for i in sorted(scores, key=scores.__getitem__, reverse=True)]


class KnowledgeService:
    def __init__(
        self,
        knowledge_repo: KnowledgeRepository,
        embedding_client: EmbeddingClient | None = None,
    ):
        self.knowledge_repo = knowledge_repo
        self.embedding_client = embedding_client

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

    async def ingest_entry(self, entry_id: uuid.UUID) -> None:
        assert self.embedding_client is not None
        entry = await self.knowledge_repo.get_entry_for_update(entry_id)

        if entry is None:
            return

        all_embeddings: list[tuple[str, list[float]]] = []
        SPLIT_TYPES = {
            KnowledgeType.RETURN_POLICY,
            KnowledgeType.PRIVACY_POLICY,
            KnowledgeType.SHIPPING_POLICY,
        }

        if entry.type in SPLIT_TYPES:
            splitter = RecursiveCharacterTextSplitter(
                chunk_size=1000,
                chunk_overlap=150,
                separators=["\n\n", "\n", "।", ". ", " ", ""],
            )
            chunks: list[str] = splitter.split_text(entry.content)
            for chunk in chunks:
                text_embeddings = await self.embedding_client.embed_document(
                    title=entry.title, text=chunk
                )
                all_embeddings.append((f"{entry.title}\n{chunk}", text_embeddings))
        else:
            embeddings = await self.embedding_client.embed_document(
                title=entry.title, text=entry.content
            )
            all_embeddings = [(f"{entry.title}\n{entry.content}", embeddings)]

        await self.knowledge_repo.replace_chunks(
            page_id=entry.page_id,
            entry_id=entry.id,
            chunks=all_embeddings,
        )

    async def search(
        self, page_id: uuid.UUID, query: str, limit: int
    ) -> list[tuple[KnowledgeChunk, float]]:
        """Hybrid search: meaning (embeddings) + exact words (full-text), merged by rank."""
        assert self.embedding_client is not None
        query_embedding = await self.embedding_client.embed_query(question=query)
        semantic = await self.knowledge_repo.search(
            page_id, query_embedding, SEARCH_CANDIDATES
        )
        keyword = await self.knowledge_repo.keyword_search(
            page_id, query, query_embedding, SEARCH_CANDIDATES
        )
        return reciprocal_rank_fusion([semantic, keyword])[:limit]
