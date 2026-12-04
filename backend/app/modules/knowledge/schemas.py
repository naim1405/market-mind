import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.modules.knowledge.models import KnowledgeType

# FAQs and shop info stay one short answer; policies are full documents
SHORT_CONTENT_MAX = 2000
LONG_CONTENT_MAX = 20000
CONTENT_MAX = {
    KnowledgeType.FAQ: SHORT_CONTENT_MAX,
    KnowledgeType.SHOP_INFO: SHORT_CONTENT_MAX,
    KnowledgeType.RETURN_POLICY: LONG_CONTENT_MAX,
    KnowledgeType.PRIVACY_POLICY: LONG_CONTENT_MAX,
    KnowledgeType.SHIPPING_POLICY: LONG_CONTENT_MAX,
}


class KnowledgeEntryCreate(BaseModel):
    type: KnowledgeType
    title: str = Field(min_length=1, max_length=200)
    # per-type limit is checked in the service, since an update may change only one of the two
    content: str = Field(min_length=1, max_length=LONG_CONTENT_MAX)
    always_include: bool = False


class KnowledgeEntryUpdate(BaseModel):
    type: KnowledgeType | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    content: str | None = Field(default=None, min_length=1, max_length=LONG_CONTENT_MAX)
    always_include: bool | None = None


class KnowledgeEntryResponse(BaseModel):
    id: uuid.UUID
    page_id: uuid.UUID
    type: KnowledgeType
    title: str
    content: str
    always_include: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class KnowledgeSearchResult(BaseModel):
    chunk_id: uuid.UUID
    entry_id: uuid.UUID | None
    product_id: uuid.UUID | None
    content: str
    distance: float
