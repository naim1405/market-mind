import uuid
from datetime import datetime

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.mcp_tokens.models import McpToken
from app.modules.pages.models import Pages
from app.modules.users.models import User


class McpTokenRepository:
    def __init__(self, session: AsyncSession):
        self.db_session = session

    async def create(
        self,
        page_id: uuid.UUID,
        user_id: uuid.UUID,
        name: str,
        token_hash: str,
        expires_at: datetime,
    ) -> McpToken:
        token = McpToken(
            page_id=page_id,
            user_id=user_id,
            name=name,
            token_hash=token_hash,
            expires_at=expires_at,
        )
        self.db_session.add(token)
        await self.db_session.flush()
        await self.db_session.refresh(token)  # created_at comes from the db
        return token

    async def list_for_page(self, page_id: uuid.UUID) -> list[McpToken]:
        stmt = (
            select(McpToken)
            .where(McpToken.page_id == page_id)
            .order_by(McpToken.created_at.desc())
        )
        return list((await self.db_session.scalars(stmt)).all())

    async def delete(self, page_id: uuid.UUID, token_id: uuid.UUID) -> bool:
        stmt = (
            delete(McpToken)
            .where(McpToken.page_id == page_id, McpToken.id == token_id)
            .returning(McpToken.id)
        )
        return await self.db_session.scalar(stmt) is not None

    # the token with the page and the user who made it, in one query
    async def get_by_hash(
        self, token_hash: str
    ) -> tuple[McpToken, Pages, User] | None:
        stmt = (
            select(McpToken, Pages, User)
            .join(Pages, Pages.id == McpToken.page_id)
            .join(User, User.id == McpToken.user_id)
            .where(McpToken.token_hash == token_hash)
        )
        row = (await self.db_session.execute(stmt)).first()
        return None if row is None else (row[0], row[1], row[2])

    async def touch(self, token_id: uuid.UUID, at: datetime) -> None:
        await self.db_session.execute(
            update(McpToken).where(McpToken.id == token_id).values(last_used_at=at)
        )
