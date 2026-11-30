import hashlib
import hmac

from fastapi import HTTPException, Request

from app.core.config import get_settings


# Meta signs every webhook body with the app secret; reject anything else so
async def verify_meta_signature(request: Request) -> None:
    signature = request.headers.get("X-Hub-Signature-256", "")
    secret = get_settings().META_APP_SECRET.encode()
    # sign the raw bytes: re-serialized JSON would not match Meta's signature
    expected = (
        "sha256=" + hmac.new(secret, await request.body(), hashlib.sha256).hexdigest()
    )
    print("🚀 expected  : ", expected)
    if not hmac.compare_digest(signature, expected):
        raise HTTPException(status_code=403, detail="Invalid signature")
