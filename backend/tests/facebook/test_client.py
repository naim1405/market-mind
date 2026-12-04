import httpx
import pytest

from app.core.config import get_settings
from app.modules.facebook.client import FacebookClient

pytestmark = pytest.mark.anyio


async def test_exchange_long_lived_token_sends_fb_exchange_grant():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["path"] = request.url.path
        seen["params"] = dict(request.url.params)
        return httpx.Response(
            200, json={"access_token": "long", "token_type": "bearer", "expires_in": 5183944}
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        token = await FacebookClient(http).exchange_long_lived_token("short")

    assert token == "long"
    assert seen["path"].endswith("/oauth/access_token")
    assert seen["params"]["grant_type"] == "fb_exchange_token"
    assert seen["params"]["fb_exchange_token"] == "short"
    assert seen["params"]["client_id"] == get_settings().META_APP_ID


async def test_exchange_long_lived_token_raises_on_facebook_error():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, json={"error": {"code": 190, "message": "expired"}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        with pytest.raises(httpx.HTTPStatusError):
            await FacebookClient(http).exchange_long_lived_token("short")
