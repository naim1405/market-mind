# handle http
import secrets
import uuid
from typing import Annotated

from fastapi import APIRouter, Cookie, Response, status
from fastapi.responses import RedirectResponse

from app.core.config import get_settings
from app.core.exceptions.errors import BadRequestError, UnauthorizedError
from app.core.security import create_state_token, decode_state_token
from app.db.session import SessionDep
from app.modules.auth.dependencies import AuthServiceDep
from app.modules.auth.schemas import (
    FacebookConnectUrl,
    LoginRequest,
    RegisterRequest,
    Token,
)
from app.modules.users.dependencies import CurrentUserDep, ShopOwnerDep
from app.modules.users.schemas import UserResponse
from app.workers.tasks.facebook import subscribe_page_task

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


@router.get("/me", response_model=UserResponse)
async def me(user: CurrentUserDep):
    return user


@router.post("/register", response_model=Token, status_code=status.HTTP_201_CREATED)
async def register(data: RegisterRequest, response: Response, service: AuthServiceDep):
    access_token, refresh_token = await service.register(data)
    set_refresh_cookie(response, refresh_token)
    return Token(access_token=access_token)


@router.post("/login", response_model=Token)
async def login(data: LoginRequest, response: Response, service: AuthServiceDep):
    access_token, refresh_token = await service.login(data)
    set_refresh_cookie(response, refresh_token)
    return Token(access_token=access_token)


# the dashboard fetches this with its bearer token, then sends the browser to the url
@router.get("/facebook", response_model=FacebookConnectUrl)
async def connect_facebook(
    user: ShopOwnerDep, response: Response, service: AuthServiceDep
):
    state = create_state_token(user.id)
    response.set_cookie(
        STATE_COOKIE, state, max_age=600, path=f"{AUTH_PATH}/facebook",
        httponly=True, secure=not get_settings().DEBUG, samesite="lax",
    )
    return FacebookConnectUrl(url=service.facebook_dialog_url(state))


@router.get("/facebook/callback")
async def facebook_callback(
    service: AuthServiceDep,
    session: SessionDep,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    oauth_state: Annotated[str | None, Cookie()] = None,
):
    frontend = get_settings().FRONTEND_URL
    if error:
        # user cancelled on facebook's dialog
        return RedirectResponse(f"{frontend}/?facebook=denied")
    # the state must come back to the same browser that started it (login CSRF)
    if not code or not state or not oauth_state or not secrets.compare_digest(state, oauth_state):
        raise BadRequestError("Invalid connect state, please try again")
    payload = decode_state_token(state)
    if not payload:
        raise BadRequestError("Connect link expired, please try again")

    page_ids = await service.connect_facebook_pages(code, uuid.UUID(payload["sub"]))
    await session.commit()  # the worker must see the pages before subscribing them
    for page_id in page_ids:
        await subscribe_page_task.kiq(page_id=page_id)

    # no tokens here: the user is already logged in to the dashboard
    response = RedirectResponse(f"{frontend}/?facebook=connected")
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
