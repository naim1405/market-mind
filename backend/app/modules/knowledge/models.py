import uuid
from enum import StrEnum
from typing import TYPE_CHECKING

from pgvector.sqlalchemy import Vector
from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.config import get_settings
from app.db.base import Base, TimeStampMixin, str_enum

if TYPE_CHECKING:
    from app.modules.pages.models import Pages


class KnowledgeType(StrEnum):
    FAQ = "faq"
    SHOP_INFO = "shop_info"
    RETURN_POLICY = "return_policy"
    PRIVACY_POLICY = "privacy_policy"
    SHIPPING_POLICY = "shipping_policy"


# a page has at most one of each policy; FAQs and shop info can be many
SINGLE_PER_PAGE = (
    KnowledgeType.RETURN_POLICY,
    KnowledgeType.PRIVACY_POLICY,
    KnowledgeType.SHIPPING_POLICY,
)


# shop info and FAQs the AI can answer customers from; everything here may reach customers
class KnowledgeEntry(Base, TimeStampMixin):
    __tablename__ = "knowledge_entries"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    page_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("pages.id", ondelete="CASCADE"), index=True, nullable=False
    )
    page: Mapped["Pages"] = relationship(back_populates="knowledge_entries")
    type: Mapped[KnowledgeType] = mapped_column(
        str_enum(KnowledgeType), nullable=False, index=True
    )
    # the question or topic, e.g. "Cash on delivery?"
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    # core policies (COD, delivery, returns) the AI always gets; the rest is looked up
    always_include: Mapped[bool] = mapped_column(nullable=False, server_default="false")

    __table_args__ = (
        Index(
            "uq_knowledge_single_type_per_page",
            "page_id",
            "type",
            unique=True,
            postgresql_where=text(
                "type IN (%s)" % ", ".join(f"'{t.value}'" for t in SINGLE_PER_PAGE)
            ),
        ),
    )


# search index over knowledge entries and product descriptions; rebuilt from the source, never edited
class KnowledgeChunk(Base, TimeStampMixin):
    __tablename__ = "knowledge_chunks"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # copied from the source so search can filter by page without a join
    page_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("pages.id", ondelete="CASCADE"), index=True, nullable=False
    )
    # exactly one source: deleting it deletes its chunks
    entry_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("knowledge_entries.id", ondelete="CASCADE"), index=True
    )
    product_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), index=True
    )
    chunk_index: Mapped[int] = mapped_column(nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float]] = mapped_column(
        Vector(get_settings().EMBEDDING_DIM), nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            "(entry_id IS NULL) <> (product_id IS NULL)",
            name="ck_knowledge_chunks_one_source",
        ),
        Index(
            "ix_knowledge_chunks_embedding",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
        # keyword search
        Index(
            "ix_knowledge_chunks_content_fts",
            text("to_tsvector('simple', content)"),
            postgresql_using="gin",
        ),
    )
