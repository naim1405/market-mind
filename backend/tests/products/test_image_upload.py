import uuid

import pytest

from app.core.config import get_settings
from app.integrations.cloudinary.signing import sign_params

pytestmark = pytest.mark.anyio


def test_sign_params_matches_cloudinary_docs_example():
    # example from cloudinary's "generating authentication signatures" docs
    params = {
        "eager": "w_400,h_300,c_pad|w_260,h_200,c_crop",
        "public_id": "sample_image",
        "timestamp": 1315060510,
    }
    assert sign_params(params, "abcd") == "bfd09f95f331f558cbd1320e67aa8d488770583e"


async def test_signature_is_scoped_to_the_page(client, page):
    res = await client.post(f"/api/v1/pages/{page.id}/products/image-upload-signature")
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["folder"] == f"market-mind/pages/{page.id}/products"
    secret = get_settings().CLOUDINARY_API_SECRET.get_secret_value()
    assert body["signature"] == sign_params(
        {"folder": body["folder"], "timestamp": body["timestamp"]}, secret
    )
    assert secret not in res.text


async def test_signature_needs_page_ownership(client):
    res = await client.post(
        f"/api/v1/pages/{uuid.uuid4()}/products/image-upload-signature"
    )
    assert res.status_code == 404
