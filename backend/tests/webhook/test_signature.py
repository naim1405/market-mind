import hashlib
import hmac
import json

import pytest

from app.core.config import get_settings

pytestmark = pytest.mark.anyio

URL = "/api/v1/facebook/webhook/"
# no messaging events, so a valid request enqueues nothing
BODY = json.dumps({"object": "page", "entry": []}).encode()


def sign(body: bytes) -> str:
    secret = get_settings().META_APP_SECRET.encode()
    return "sha256=" + hmac.new(secret, body, hashlib.sha256).hexdigest()


async def post(client, body, signature=None):
    headers = {"Content-Type": "application/json"}
    if signature:
        headers["X-Hub-Signature-256"] = signature
    return await client.post(URL, content=body, headers=headers)


async def test_valid_signature_accepted(anon_client):
    res = await post(anon_client, BODY, sign(BODY))
    assert res.status_code == 200 and res.json() == {"message": "EVENT_RECEIVED"}


@pytest.mark.parametrize("signature", [None, "sha256=deadbeef", "garbage"])
async def test_missing_or_wrong_signature_rejected(anon_client, signature):
    assert (await post(anon_client, BODY, signature)).status_code == 403


async def test_tampered_body_rejected(anon_client):
    tampered = json.dumps({"object": "page", "entry": [], "x": 1}).encode()
    assert (await post(anon_client, tampered, sign(BODY))).status_code == 403
