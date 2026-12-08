import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from app.core.config import get_settings
from app.core.exceptions.errors import NotFoundError
from app.core.security import hash_token
from app.modules.mcp_tokens.models import McpToken
from app.modules.mcp_tokens.repositories import McpTokenRepository
from app.modules.pages.models import Pages
from app.modules.users.models import User, UserRole

PREFIX = "mm_"  # makes a leaked token easy to recognise and search for


@dataclass
class VerifiedToken:
    token: McpToken
    page: Pages
    user: User


class McpTokenService:
    def __init__(self, repo: McpTokenRepository):
        self.repo = repo

    async def create(
        self, page_id: uuid.UUID, user_id: uuid.UUID, name: str
    ) -> tuple[McpToken, str]:
        """Returns the stored row and the plain token, which is never stored."""
        raw = PREFIX + secrets.token_urlsafe(32)
        expires_at = datetime.now(UTC) + timedelta(days=get_settings().MCP_TOKEN_DAYS)
        token = await self.repo.create(page_id, user_id, name, hash_token(raw), expires_at)
        return token, raw

    async def list_tokens(self, page_id: uuid.UUID) -> list[McpToken]:
        return await self.repo.list_for_page(page_id)

    async def revoke(self, page_id: uuid.UUID, token_id: uuid.UUID) -> None:
        if not await self.repo.delete(page_id, token_id):
            raise NotFoundError("Token")

    async def verify(self, raw: str) -> VerifiedToken | None:
        """The token's page and owner if it may be used right now, else None.
        Records when it was last used; the caller commits."""
        found = await self.repo.get_by_hash(hash_token(raw))
        if found is None:
            return None
        token, page, user = found
        now = datetime.now(UTC)
        if (
            token.expires_at <= now
            or page.user_id != token.user_id  # the page changed hands
            or not user.is_active
            or user.role != UserRole.SHOP_OWNER
        ):
            return None
        await self.repo.touch(token.id, now)
        return VerifiedToken(token, page, user)
