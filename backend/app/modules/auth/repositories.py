from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import Auth


class AuthRepository:
    def __init__(self, session: AsyncSession):
        self.db_session = session

    async def save_tokens(
        self, user_id: UUID, access_token: str, refresh_token_hash: str
    ) -> Auth:
        token = Auth(
            user_id=user_id,
            access_token=access_token,
            refresh_token=refresh_token_hash,
        )
        self.db_session.add(token)
        await self.db_session.flush()
        return token

    async def get_by_refresh_hash(self, refresh_token_hash: str) -> Auth | None:
        stmt = select(Auth).where(Auth.refresh_token == refresh_token_hash)
        result = await self.db_session.execute(stmt)
        return result.scalar_one_or_none()

    async def delete(self, auth: Auth) -> None:
        await self.db_session.delete(auth)
        await self.db_session.flush()
