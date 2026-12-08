import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import update

from app.modules.mcp_tokens.models import McpToken
from app.modules.mcp_tokens.repositories import McpTokenRepository
from app.modules.mcp_tokens.services import McpTokenService
from app.modules.pages.models import Pages
from app.modules.users.models import User

pytestmark = pytest.mark.anyio


def url(page_id):
    return f"/api/v1/pages/{page_id}/mcp-tokens/"


@pytest.fixture
def service(db_session):
    return McpTokenService(McpTokenRepository(db_session))


async def create(client, page, name="My laptop") -> dict:
    res = await client.post(url(page.id), json={"name": name})
    assert res.status_code == 201, res.text
    return res.json()


async def test_token_shown_once_then_listed_without_it(client, page):
    created = await create(client, page)
    assert created["token"].startswith("mm_") and len(created["token"]) > 40
    assert created["last_used_at"] is None
    expires = datetime.fromisoformat(created["expires_at"])
    assert timedelta(days=89) < expires - datetime.now(UTC) <= timedelta(days=90)

    [listed] = (await client.get(url(page.id))).json()
    assert listed["id"] == created["id"] and "token" not in listed


async def test_revoke(client, page, service):
    created = await create(client, page)
    assert (await client.delete(url(page.id) + created["id"])).status_code == 204
    assert (await client.get(url(page.id))).json() == []
    assert await service.verify(created["token"]) is None
    assert (await client.delete(url(page.id) + created["id"])).status_code == 404


async def test_verify_gives_the_page_and_records_use(client, page, service, db_session):
    created = await create(client, page)
    verified = await service.verify(created["token"])
    assert verified and verified.page.id == page.id and verified.user.id == page.user_id
    await db_session.refresh(verified.token)
    assert verified.token.last_used_at is not None


async def test_verify_refuses_unknown_and_expired(client, page, service, db_session):
    assert await service.verify("mm_not-a-real-token") is None
    created = await create(client, page)
    await db_session.execute(
        update(McpToken)
        .where(McpToken.id == uuid.UUID(created["id"]))
        .values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
    )
    assert await service.verify(created["token"]) is None


async def test_verify_refuses_when_page_changes_hands(client, page, service, db_session):
    created = await create(client, page)
    other = User(email="new-owner@example.com", name="New owner")
    db_session.add(other)
    await db_session.flush()
    await db_session.execute(
        update(Pages).where(Pages.id == page.id).values(user_id=other.id)
    )
    assert await service.verify(created["token"]) is None


async def test_verify_refuses_deactivated_owner(client, page, service, db_session):
    created = await create(client, page)
    await db_session.execute(
        update(User).where(User.id == page.user_id).values(is_active=False)
    )
    assert await service.verify(created["token"]) is None


async def test_mcp_token_is_not_a_dashboard_login(client, anon_client, page):
    created = await create(client, page)
    res = await anon_client.get(
        url(page.id), headers={"Authorization": f"Bearer {created['token']}"}
    )
    assert res.status_code == 401
