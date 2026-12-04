import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.modules.knowledge.models import KnowledgeType


class PageBase(BaseModel):
    facebook_id: str
    name: str
    access_token: str


class PageCreate(PageBase):
    user_id: uuid.UUID


class PageUpdate(BaseModel):
    facebook_id: str | None = None
    name: str | None = None
    access_token: str | None = None


class PageResponse(BaseModel):
    id: uuid.UUID
    facebook_id: str
    name: str
    assistant_enabled: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# what the owner may change from the dashboard
class PageSettingsUpdate(BaseModel):
    assistant_enabled: bool | None = None


class SetupProgress(BaseModel):
    has_products: bool
    # required shop info / policy topics not written yet
    missing_knowledge: list[KnowledgeType]
    delivery_set: bool
    # optional step: going live doesn't wait for it
    tested: bool
    # the required steps are done, so the assistant may be switched on
    ready: bool
    assistant_enabled: bool
