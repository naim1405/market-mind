# handle application logic
import uuid
from urllib.parse import urlencode

from sqlalchemy.exc import IntegrityError

from app.core.config import get_settings
from app.core.exceptions.errors import ConflictError, UnauthorizedError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.modules.auth.repositories import AuthRepository
from app.modules.auth.schemas import LoginRequest, RegisterRequest
from app.modules.facebook.client import FacebookClient
from app.modules.pages.repositories import PagesRepository
from app.modules.pages.schemas import PageCreate
from app.modules.users.repositories import UserRepository


class AuthService:
    def __init__(
        self,
        auth_repo: AuthRepository,
        facebook_client: FacebookClient,
        user_repo: UserRepository,
        pages_repo: PagesRepository,
    ):
        self.facebook_client = facebook_client
        self.auth_repo = auth_repo
        self.user_repo = user_repo
        self.pages_repo = pages_repo


    async def register(self, data: RegisterRequest) -> tuple[str, str]:
        try:
            user = await self.user_repo.create_user(
                email=data.email.lower(),
                name=data.name,
                password_hash=hash_password(data.password),
            )
        except IntegrityError:
            raise ConflictError("An account with this email")
        return await self.issue_tokens(user.id)

    async def login(self, data: LoginRequest) -> tuple[str, str]:
        user = await self.user_repo.get_user_by_email(data.email.lower())
        # one message for every failure, so the response doesn't reveal which part was wrong
        if (
            not user
            or not user.password_hash
            or not user.is_active
            or not verify_password(data.password, user.password_hash)
        ):
            raise UnauthorizedError("Invalid email or password")
        return await self.issue_tokens(user.id)

    # state: signed token carrying the user id, also stored in a cookie and checked on callback
    def facebook_dialog_url(self, state: str) -> str:
        settings = get_settings()
        requested_permissions = "pages_show_list,pages_manage_metadata,pages_messaging"
        params = {
            "client_id": settings.META_APP_ID,
            "redirect_uri": settings.META_REDIRECT_URI,
            "state": state,
            "response_type": "code",
            "scope": requested_permissions,
        }
        return "https://www.facebook.com/v25.0/dialog/oauth?" + urlencode(params)

    # links the pages the user granted to their (already logged-in) account; no tokens issued
    async def connect_facebook_pages(self, code: str, user_id: uuid.UUID) -> None:
        verified_code = await self.facebook_client.verify_code(code)
        me = await self.facebook_client.get_me(verified_code.access_token)

        for page in me.accounts.data if me.accounts else []:
            # TODO: move subscribe to webhook to a background task
            await self.facebook_client.subscribe_to_page(
                page_id=page.id, page_access_token=page.access_token
            )
            await self.pages_repo.upsert_page(
                PageCreate(
                    name=page.name,
                    facebook_id=page.id,
                    access_token=page.access_token,
                    user_id=user_id,
                )
            )

    async def issue_tokens(self, user_id: uuid.UUID) -> tuple[str, str]:
        access_token = create_access_token(user_id)
        refresh_token = create_refresh_token(user_id)
        await self.auth_repo.save_tokens(user_id, access_token, hash_token(refresh_token))
        return access_token, refresh_token

    async def refresh(self, refresh_token: str) -> tuple[str, str]:
        payload = decode_refresh_token(refresh_token)
        session = await self.auth_repo.get_by_refresh_hash(hash_token(refresh_token))

        if not payload or not session or str(session.user_id) != payload.get("sub"):
            raise UnauthorizedError("Session expired, log in again")

        user = await self.user_repo.get_user_by_id(session.user_id)
        if not user or not user.is_active:
            raise UnauthorizedError("Session expired, log in again")

        await self.auth_repo.delete(session)
        return await self.issue_tokens(user.id)

    async def logout(self, refresh_token: str) -> None:
        session = await self.auth_repo.get_by_refresh_hash(hash_token(refresh_token))
        if session:
            await self.auth_repo.delete(session)
