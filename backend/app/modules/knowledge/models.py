import uuid
from typing import TYPE_CHECKING

from pgvector.sqlalchemy import Vector
from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.config import get_settings
from app.db.base import Base, TimeStampMixin

if TYPE_CHECKING:
    from app.modules.pages.models import Pages


# shop info and FAQs the AI can answer customers from; everything here may reach customers
class KnowledgeEntry(Base, TimeStampMixin):
    __tablename__ = "knowledge_entries"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    page_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("pages.id", ondelete="CASCADE"), index=True, nullable=False
    )
    page: Mapped["Pages"] = relationship(back_populates="knowledge_entries")
    # the question or topic, e.g. "Cash on delivery?"
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    # core policies (COD, delivery, returns) the AI always gets; the rest is looked up
    always_include: Mapped[bool] = mapped_column(nullable=False, server_default="false")
    # embeddings
    embedding: Mapped[list[float]] = mapped_column(
        Vector(dim=get_settings().EMBEDDING_DIM)
    )
