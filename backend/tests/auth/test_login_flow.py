from unittest.mock import AsyncMock, patch
from urllib.parse import parse_qs, urlparse

import pytest

from app.core.config import get_settings
from app.core.security import (
    create_state_token,
    decode_access_token,
    decode_state_token,
    hash_token,
)
from app.modules.auth.repositories import AuthRepository
from app.modules.auth.services import AuthService
from app.modules.users.repositories import UserRepository
from app.workers.tasks.facebook import subscribe_page_task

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


CREDS = {"email": "New@Shop.com", "password": "correct-horse"}


async def test_register_logs_in_and_lowercases_email(anon_client):
    res = await anon_client.post(f"{AUTH}/register", json={**CREDS, "name": "Naim"})
    assert res.status_code == 201
    user_id = decode_access_token(res.json()["access_token"])["sub"]
    assert "HttpOnly" in set_cookie(res, "refresh_token")

    res = await anon_client.post(f"{AUTH}/login", json={**CREDS, "email": "new@shop.com"})
    assert res.status_code == 200
    assert decode_access_token(res.json()["access_token"])["sub"] == user_id
    assert "Path=/api/v1/auth" in set_cookie(res, "refresh_token")


async def test_register_duplicate_email_is_409(anon_client):
    await anon_client.post(f"{AUTH}/register", json=CREDS)
    res = await anon_client.post(f"{AUTH}/register", json={**CREDS, "email": "new@shop.com"})
    assert res.status_code == 409


@pytest.mark.parametrize(
    "override", [{"email": "not-an-email"}, {"password": "short"}, {"password": "x" * 129}]
)
async def test_register_rejects_invalid_body(anon_client, override):
    assert (await anon_client.post(f"{AUTH}/register", json={**CREDS, **override})).status_code == 422


@pytest.mark.parametrize(
    "creds",
    [
        {**CREDS, "password": "wrong-password"},
        {"email": "nobody@shop.com", "password": "correct-horse"},
        # facebook-era account: exists but has no password
        {"email": "owner@example.com", "password": "correct-horse"},
    ],
)
async def test_login_failures_share_one_401(anon_client, page, creds):
    await anon_client.post(f"{AUTH}/register", json=CREDS)
    res = await anon_client.post(f"{AUTH}/login", json=creds)
    assert res.status_code == 401
    assert res.json()["detail"] == "Invalid email or password"


async def test_connect_requires_login(anon_client):
    assert (await anon_client.get(f"{AUTH}/facebook")).status_code == 401


async def test_connect_returns_url_with_state_matching_cookie(client, page):
    res = await client.get(f"{AUTH}/facebook")
    state = parse_qs(urlparse(res.json()["url"]).query)["state"][0]
    cookie = set_cookie(res, "oauth_state")
    assert cookie.startswith(f"oauth_state={state};") and "HttpOnly" in cookie
    # the state names the user, but is no use as an access token
    assert decode_state_token(state)["sub"] == str(page.user_id)
    assert decode_access_token(state) is None


@pytest.mark.parametrize("cookie_state", [None, "different"])
async def test_callback_rejects_bad_state_before_calling_facebook(anon_client, cookie_state):
    if cookie_state:
        anon_client.cookies.set("oauth_state", cookie_state)
    with patch.object(AuthService, "connect_facebook_pages", AsyncMock()) as connect:
        res = await anon_client.get(f"{AUTH}/facebook/callback", params={"code": "c", "state": "s"})
    assert res.status_code == 400
    connect.assert_not_awaited()


async def test_callback_rejects_unsigned_state_even_if_cookie_matches(anon_client):
    anon_client.cookies.set("oauth_state", "forged")
    with patch.object(AuthService, "connect_facebook_pages", AsyncMock()) as connect:
        res = await anon_client.get(f"{AUTH}/facebook/callback", params={"code": "c", "state": "forged"})
    assert res.status_code == 400
    connect.assert_not_awaited()


async def test_callback_connects_pages_and_issues_no_tokens(anon_client, page):
    state = create_state_token(page.user_id)
    anon_client.cookies.set("oauth_state", state)
    with patch.object(
        AuthService, "connect_facebook_pages", AsyncMock(return_value=[page.id])
    ) as connect:
        res = await anon_client.get(f"{AUTH}/facebook/callback", params={"code": "c", "state": state})

    connect.assert_awaited_once_with("c", page.user_id)
    # subscribing to the page's webhook is queued, not done inside the redirect
    subscribe_page_task.kiq.assert_awaited_once_with(page_id=page.id)
    assert res.headers["location"] == f"{get_settings().FRONTEND_URL}/?facebook=connected"
    assert not any(h.startswith("refresh_token=") for h in res.headers.get_list("set-cookie"))


async def test_cancelled_connect_redirects_with_error(anon_client):
    res = await anon_client.get(f"{AUTH}/facebook/callback", params={"error": "access_denied"})
    assert res.headers["location"].endswith("/?facebook=denied")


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


async def test_connect_facebook_pages_links_pages_to_the_user(db_session, page):
    from types import SimpleNamespace

    from app.modules.facebook.schemas import FacebookAccountsSchema, FacebookUserSchema
    from app.modules.pages.repositories import PagesRepository

    fb = AsyncMock()
    fb.verify_code.return_value = SimpleNamespace(access_token="short-user-token")
    fb.exchange_long_lived_token.return_value = "long-user-token"
    fb.get_me.return_value = FacebookUserSchema(
        id="fb-user-1",
        accounts=FacebookAccountsSchema(
            data=[{"id": "fb-page-2", "name": "Second Shop", "access_token": "pt"}]
        ),
    )
    service = AuthService(
        auth_repo=AuthRepository(db_session),
        facebook_client=fb,
        user_repo=UserRepository(db_session),
        pages_repo=PagesRepository(db_session),
    )

    page_ids = await service.connect_facebook_pages("code", page.user_id)

    fb.subscribe_to_page.assert_not_awaited()  # the task does that
    # pages are fetched with the long-lived token, so their tokens don't expire
    fb.exchange_long_lived_token.assert_awaited_once_with("short-user-token")
    fb.get_me.assert_awaited_once_with("long-user-token")
    connected = await PagesRepository(db_session).get_page_by_facebook_id("fb-page-2")
    assert connected.user_id == page.user_id
    assert page_ids == [connected.id]


async def test_subscribe_page_task_uses_the_stored_page_token(db_session, page):
    fb = AsyncMock()
    fb.subscribe_to_page.return_value = True
    await subscribe_page_task(page.id, session=db_session, facebook_client=fb)
    fb.subscribe_to_page.assert_awaited_once_with(
        page_id=page.facebook_id, page_access_token=page.access_token
    )


async def test_subscribe_page_task_raises_when_facebook_refuses(db_session, page):
    fb = AsyncMock()
    fb.subscribe_to_page.return_value = False
    with pytest.raises(RuntimeError):  # so taskiq retries it
        await subscribe_page_task(page.id, session=db_session, facebook_client=fb)


async def test_subscribe_page_task_skips_a_deleted_page(db_session):
    import uuid

    fb = AsyncMock()
    await subscribe_page_task(uuid.uuid4(), session=db_session, facebook_client=fb)
    fb.subscribe_to_page.assert_not_awaited()


async def test_me_returns_the_logged_in_user(client, page):
    response = await client.get(f"{AUTH}/me")
    assert response.status_code == 200
    body = response.json()
    assert body["id"] == str(page.user_id)
    assert body["email"] == "owner@example.com" and body["role"] == "shop_owner"
    assert "password_hash" not in body


async def test_me_needs_a_token(anon_client):
    assert (await anon_client.get(f"{AUTH}/me")).status_code == 401
