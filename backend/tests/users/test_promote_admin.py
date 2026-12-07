import pytest

from app.modules.users.models import User, UserRole
from app.modules.users.repositories import UserRepository

pytestmark = pytest.mark.anyio


async def test_promote_to_admin_matches_registered_email(db_session):
    user = User(email="boss@example.com", name="Boss")
    db_session.add(user)
    await db_session.flush()
    repo = UserRepository(db_session)

    assert await repo.promote_to_admin("Boss@Example.com")
    await db_session.refresh(user)
    assert user.role == UserRole.PLATFORM_ADMIN


async def test_promote_to_admin_unknown_email_changes_nothing(db_session):
    assert not await UserRepository(db_session).promote_to_admin("nobody@example.com")
