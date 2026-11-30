# handle http
import secrets
from typing import Annotated

from fastapi import APIRouter, Cookie, Response, status
from fastapi.responses import RedirectResponse

from app.core.config import get_settings
from app.core.exceptions.errors import BadRequestError, UnauthorizedError
from app.modules.auth.dependencies import AuthServiceDep
from app.modules.auth.schemas import Token

router = APIRouter(prefix="/auth", tags=["auth"])

REFRESH_COOKIE = "refresh_token"
STATE_COOKIE = "oauth_state"
# the refresh cookie is only ever sent to the auth endpoints, never to the rest of the api
AUTH_PATH = "/api/v1/auth"


def set_refresh_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        REFRESH_COOKIE,
        token,
        max_age=settings.REFRESH_TOKEN_DAYS * 24 * 60 * 60,
        path=AUTH_PATH,
        httponly=True,
        secure=not settings.DEBUG,
        samesite="lax",
    )


@router.get("/")
async def auth_root(service: AuthServiceDep):
    return service.hello_auth()


@router.get("/facebook")
async def login_by_facebook(service: AuthServiceDep):
    state = secrets.token_urlsafe(32)
    response = RedirectResponse(url=service.login_by_facebook(state))
    response.set_cookie(
        STATE_COOKIE, state, max_age=600, path=f"{AUTH_PATH}/facebook",
        httponly=True, secure=not get_settings().DEBUG, samesite="lax",
    )
    return response


@router.get("/facebook/callback")
async def facebook_callback(
    service: AuthServiceDep,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    oauth_state: Annotated[str | None, Cookie()] = None,
):
    frontend = get_settings().FRONTEND_URL
    if error:
        # user cancelled on facebook's dialog
        return RedirectResponse(f"{frontend}/login?error=facebook_denied")
    # the state must come back from the same browser that started the login (login CSRF)
    if not code or not state or not oauth_state or not secrets.compare_digest(state, oauth_state):
        raise BadRequestError("Invalid login state, please try again")

    refresh_token = await service.handle_facebook_callback(code)

    # tokens never go in the url: the dashboard calls POST /auth/refresh on load
    response = RedirectResponse(frontend)
    set_refresh_cookie(response, refresh_token)
    response.delete_cookie(STATE_COOKIE, path=f"{AUTH_PATH}/facebook")
    return response


@router.post("/refresh", response_model=Token)
async def refresh(
    response: Response,
    service: AuthServiceDep,
    refresh_token: Annotated[str | None, Cookie()] = None,
):
    if not refresh_token:
        raise UnauthorizedError()
    access_token, new_refresh_token = await service.refresh(refresh_token)
    set_refresh_cookie(response, new_refresh_token)
    return Token(access_token=access_token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    response: Response,
    service: AuthServiceDep,
    refresh_token: Annotated[str | None, Cookie()] = None,
):
    if refresh_token:
        await service.logout(refresh_token)
    response.delete_cookie(REFRESH_COOKIE, path=AUTH_PATH)
