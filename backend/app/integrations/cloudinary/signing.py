import hashlib
import time

from app.core.config import get_settings


def sign_params(params: dict[str, str | int], api_secret: str) -> str:
    # cloudinary's scheme: sha1 of "k1=v1&k2=v2" (keys sorted) followed by the secret
    to_sign = "&".join(f"{k}={params[k]}" for k in sorted(params))
    return hashlib.sha1((to_sign + api_secret).encode()).hexdigest()


def upload_signature(folder: str) -> dict[str, str | int]:
    """ hash & return permission to upload file to the `folder`"""
    settings = get_settings()
    params: dict[str, str | int] = {"folder": folder, "timestamp": int(time.time())}
    return {
        **params,
        "signature": sign_params(
            params, settings.CLOUDINARY_API_SECRET.get_secret_value()
        ),
        "api_key": settings.CLOUDINARY_API_KEY,
        "cloud_name": settings.CLOUDINARY_CLOUD_NAME,
    }
