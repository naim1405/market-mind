# handle application logic
import uuid
from urllib.parse import urlencode

from app.core.config import get_settings
from app.core.exceptions.errors import UnauthorizedError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
    hash_token,
)
from app.modules.auth.repositories import AuthRepository
from app.modules.facebook.client import FacebookClient
from app.modules.pages.repositories import PagesRepository
from app.modules.pages.schemas import PageCreate
from app.modules.users.repositories import UserRepository
from app.modules.users.schemas import UserCreate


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

    def hello_auth(self):
        return {"message": "Hello from AuthService"}

    # state: random value the controller also stores in a cookie, checked on callback
    def login_by_facebook(self, state: str):
        settings = get_settings()
        requested_permissions = ','.join([
            'email',
            'public_profile',
            'pages_show_list',
            'pages_manage_metadata',
            'pages_messaging',
        ])

        params = {
            'client_id': settings.META_APP_ID,
            'redirect_uri': settings.META_REDIRECT_URI,
            'state': state,
            'response_type': 'code',
            'scope': requested_permissions,
        }

        redirect_url = (
            'https://www.facebook.com/v25.0/dialog/oauth?'
            + urlencode(params)
        )
        return redirect_url
    

    async def handle_facebook_callback(self, code: str) -> str:
        verified_code = await self.facebook_client.verify_code(code)
        access_token = verified_code.access_token
        user = await self.facebook_client.get_me(access_token)
        new_user = UserCreate(email=user.email, name=user.name, facebook_id=user.id)

        # upsert user
        result = await self.user_repo.upsert_user(new_user)
        _, refresh_token = await self.issue_tokens(result.id)

        # subscribe to webhook
        for page in user.accounts.data:
            # call fb client to subscribe and upsert to page table
            # TODO: move subscribe to webhook to a background task
            await self.facebook_client.subscribe_to_page(
                page_id=page.id, page_access_token=page.access_token
            )
            # upsert page to db
            await self.pages_repo.upsert_page(
                PageCreate(
                    name=page.name,
                    facebook_id=page.id,
                    access_token=page.access_token,
                    user_id=result.id,
                )
            )

        return refresh_token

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
