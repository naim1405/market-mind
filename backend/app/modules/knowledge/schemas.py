import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

# one entry stays a single paragraph-sized answer, so it never needs splitting later
CONTENT_MAX = 2000


class KnowledgeEntryCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1, max_length=CONTENT_MAX)
    always_include: bool = False


class KnowledgeEntryUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    content: str | None = Field(default=None, min_length=1, max_length=CONTENT_MAX)
    always_include: bool | None = None


class KnowledgeEntryResponse(BaseModel):
    id: uuid.UUID
    page_id: uuid.UUID
    title: str
    content: str
    always_include: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
