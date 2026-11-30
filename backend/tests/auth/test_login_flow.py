from unittest.mock import AsyncMock, patch
from urllib.parse import parse_qs, urlparse

import pytest

from app.core.config import get_settings
from app.core.security import decode_access_token, hash_token
from app.modules.auth.repositories import AuthRepository
from app.modules.auth.services import AuthService
from app.modules.users.repositories import UserRepository

pytestmark = pytest.mark.anyio

AUTH = "/api/v1/auth"


@pytest.fixture
async def login(db_session, page):
    """A logged-in session for the page owner: returns its refresh token."""
    service = AuthService(
        auth_repo=AuthRepository(db_session),
        facebook_client=None,
        user_repo=UserRepository(db_session),
        pages_repo=None,
    )
    _, refresh_token = await service.issue_tokens(page.user_id)
    return refresh_token


async def refresh(client, token):
    client.cookies.set("refresh_token", token)
    try:
        return await client.post(f"{AUTH}/refresh")
    finally:
        client.cookies.clear()


def set_cookie(res, name):
    return next(h for h in res.headers.get_list("set-cookie") if h.startswith(f"{name}="))


async def test_login_sets_state_cookie_matching_url(anon_client):
    res = await anon_client.get(f"{AUTH}/facebook")
    state = parse_qs(urlparse(res.headers["location"]).query)["state"][0]
    cookie = set_cookie(res, "oauth_state")
    assert cookie.startswith(f"oauth_state={state};") and "HttpOnly" in cookie


@pytest.mark.parametrize("cookie_state", [None, "different"])
async def test_callback_rejects_bad_state_before_calling_facebook(anon_client, cookie_state):
    if cookie_state:
        anon_client.cookies.set("oauth_state", cookie_state)
    with patch.object(AuthService, "handle_facebook_callback", AsyncMock()) as handle:
        res = await anon_client.get(f"{AUTH}/facebook/callback", params={"code": "c", "state": "s"})
    assert res.status_code == 400
    handle.assert_not_awaited()


async def test_callback_sets_refresh_cookie_and_redirects_without_tokens(anon_client):
    anon_client.cookies.set("oauth_state", "s")
    with patch.object(
        AuthService, "handle_facebook_callback", AsyncMock(return_value="the-refresh-token")
    ):
        res = await anon_client.get(f"{AUTH}/facebook/callback", params={"code": "c", "state": "s"})

    assert res.headers["location"] == get_settings().FRONTEND_URL
    cookie = set_cookie(res, "refresh_token")
    assert cookie.startswith("refresh_token=the-refresh-token;")
    assert "HttpOnly" in cookie and "Path=/api/v1/auth" in cookie
    assert "the-refresh-token" not in res.headers["location"]


async def test_cancelled_login_redirects_with_error(anon_client):
    res = await anon_client.get(f"{AUTH}/facebook/callback", params={"error": "access_denied"})
    assert res.headers["location"].endswith("/login?error=facebook_denied")


async def test_refresh_returns_access_token_and_rotates(anon_client, login, page, db_session):
    res = await refresh(anon_client, login)
    assert res.status_code == 200
    assert decode_access_token(res.json()["access_token"])["sub"] == str(page.user_id)

    new_token = set_cookie(res, "refresh_token").split(";")[0].split("=", 1)[1]
    assert new_token != login
    # only the hash is stored
    assert await AuthRepository(db_session).get_by_refresh_hash(hash_token(new_token))

    # the old token was used up
    assert (await refresh(anon_client, login)).status_code == 401
    assert (await refresh(anon_client, new_token)).status_code == 200


async def test_refresh_without_or_with_garbage_cookie_is_401(anon_client):
    assert (await anon_client.post(f"{AUTH}/refresh")).status_code == 401
    assert (await refresh(anon_client, "garbage")).status_code == 401


async def test_logout_ends_the_session(anon_client, login, db_session):
    anon_client.cookies.set("refresh_token", login)
    res = await anon_client.post(f"{AUTH}/logout")
    anon_client.cookies.clear()
    assert res.status_code == 204
    assert 'refresh_token=""' in set_cookie(res, "refresh_token")
    assert (await refresh(anon_client, login)).status_code == 401


async def test_refresh_refused_for_deactivated_user(anon_client, login, page, db_session):
    from app.modules.users.models import User

    (await db_session.get(User, page.user_id)).is_active = False
    await db_session.flush()
    assert (await refresh(anon_client, login)).status_code == 401
