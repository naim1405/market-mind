import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class McpTokenCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class McpTokenResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    created_at: datetime
    expires_at: datetime
    last_used_at: datetime | None


# the only response that carries the token itself: it can't be shown again
class McpTokenCreated(McpTokenResponse):
    token: str
