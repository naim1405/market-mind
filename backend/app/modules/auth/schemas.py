import uuid

from pydantic import BaseModel


class AuthSchema(BaseModel):
    user_id: uuid.UUID
    access_token: str
    refresh_token: str | None
    expires_in: int | None


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
