import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.core.config import get_settings
from app.core.security import create_access_token
from app.modules.pages.models import Pages
from app.modules.users.models import User

pytestmark = pytest.mark.anyio


def url(page_id):
    return f"/api/v1/pages/{page_id}/products/"


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


async def test_owner_gets_in(client, page):
    assert (await client.get(url(page.id))).status_code == 200


async def test_missing_token_is_401(anon_client, page):
    res = await anon_client.get(url(page.id))
    assert res.status_code == 401
    assert res.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize(
    "token",
    [
        "not-a-jwt",
        # signed with the wrong secret
        jwt.encode({"sub": str(uuid.uuid4())}, "x" * 32, algorithm="HS256"),
        # no sub / sub that isn't a uuid
        create_access_token("not-a-uuid"),
    ],
)
async def test_bad_token_is_401(anon_client, page, token):
    assert (await anon_client.get(url(page.id), headers=bearer(token))).status_code == 401


async def test_expired_token_is_401(anon_client, page):
    s = get_settings()
    token = jwt.encode(
        {"sub": str(page.user_id), "exp": datetime.now(UTC) - timedelta(minutes=1)},
        s.JWT_SECRET.get_secret_value(),
        algorithm=s.JWT_ALGORITHM,
    )
    assert (await anon_client.get(url(page.id), headers=bearer(token))).status_code == 401


async def test_unknown_or_inactive_user_is_401(anon_client, page, db_session):
    res = await anon_client.get(url(page.id), headers=bearer(create_access_token(uuid.uuid4())))
    assert res.status_code == 401

    owner = await db_session.get(User, page.user_id)
    owner.is_active = False
    await db_session.flush()
    res = await anon_client.get(url(page.id), headers=bearer(create_access_token(owner.id)))
    assert res.status_code == 401


async def test_other_users_page_is_404(client, db_session):
    stranger = User(email="other@example.com", name="Other", facebook_id="fb-user-2")
    db_session.add(stranger)
    await db_session.flush()
    their_page = Pages(
        facebook_id="fb-page-2", name="Other Shop", access_token="t", user_id=stranger.id
    )
    db_session.add(their_page)
    await db_session.flush()

    # logged in as the first page's owner
    res = await client.get(url(their_page.id))
    assert res.status_code == 404
    assert res.json() == {"detail": "Page not found."}
    # a page id that doesn't exist looks exactly the same
    assert (await client.get(url(uuid.uuid4()))).json() == res.json()


async def test_my_pages_lists_only_mine_without_tokens(client, page, db_session):
    stranger = User(email="x@example.com", name="X", facebook_id="fb-user-3")
    db_session.add(stranger)
    await db_session.flush()
    db_session.add(Pages(facebook_id="fb-page-3", name="Theirs", access_token="t", user_id=stranger.id))
    await db_session.flush()

    res = await client.get("/api/v1/me/pages/")
    assert res.status_code == 200
    assert [p["id"] for p in res.json()] == [str(page.id)]
    assert "access_token" not in res.json()[0]


async def test_my_pages_needs_login(anon_client):
    assert (await anon_client.get("/api/v1/me/pages/")).status_code == 401


async def test_platform_admin_is_kept_out_of_shop_routes(anon_client, db_session, page):
    from app.modules.users.models import UserRole

    admin = User(email="admin@marketmind.app", role=UserRole.PLATFORM_ADMIN)
    db_session.add(admin)
    await db_session.flush()
    headers = bearer(create_access_token(admin.id))

    assert (await anon_client.get(url(page.id), headers=headers)).status_code == 403
    assert (await anon_client.get("/api/v1/me/pages/", headers=headers)).status_code == 403
    assert (await anon_client.get("/api/v1/auth/facebook", headers=headers)).status_code == 403


async def test_require_role_lets_the_right_role_through():
    from app.core.exceptions.errors import ForbiddenError
    from app.modules.users.dependencies import require_role
    from app.modules.users.models import UserRole

    check = require_role(UserRole.PLATFORM_ADMIN)
    admin = User(email="a@x.com", role=UserRole.PLATFORM_ADMIN)
    assert await check(admin) is admin
    with pytest.raises(ForbiddenError):
        await check(User(email="o@x.com", role=UserRole.SHOP_OWNER))


async def test_new_users_are_shop_owners(anon_client, db_session):
    from sqlalchemy import select

    from app.modules.users.models import UserRole

    await anon_client.post(
        "/api/v1/auth/register", json={"email": "new@shop.com", "password": "long-enough"}
    )
    user = await db_session.scalar(select(User).where(User.email == "new@shop.com"))
    assert user.role == UserRole.SHOP_OWNER
