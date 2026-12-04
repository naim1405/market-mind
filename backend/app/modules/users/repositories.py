import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.users.models import User


class UserRepository:
    """Repository for user-related database operations."""

    def __init__(self, session: AsyncSession):
        self.db_session = session

    async def create_user(self, email: str, name: str | None, password_hash: str) -> User:
        user = User(email=email, name=name, password_hash=password_hash)
        self.db_session.add(user)
        # savepoint: a duplicate email rolls back this insert, not the whole session
        async with self.db_session.begin_nested():
            await self.db_session.flush()
        return user

    async def get_user_by_email(self, email: str) -> User | None:
        return await self.db_session.scalar(select(User).where(User.email == email))

    async def get_user_by_id(self, user_id: uuid.UUID) -> User | None:
        return await self.db_session.get(User, user_id)
