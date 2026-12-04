import uuid

from pydantic import BaseModel, EmailStr, Field


class AuthSchema(BaseModel):
    user_id: uuid.UUID
    access_token: str
    refresh_token: str | None
    expires_in: int | None


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    name: str | None = Field(default=None, max_length=255)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


class FacebookConnectUrl(BaseModel):
    url: str
