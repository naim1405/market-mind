# import sql queries/repository, db session, make deps
import uuid
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.exceptions.errors import ForbiddenError, UnauthorizedError
from app.core.security import decode_access_token
from app.db.session import SessionDep
from app.modules.users.models import User, UserRole
from app.modules.users.repositories import UserRepository
from app.modules.users.services import UserService


def get_user_repository(session: SessionDep) -> UserRepository:
    return UserRepository(session=session)


UserRepositoryDep = Annotated[UserRepository, Depends(get_user_repository)]


def get_user_service(repo: UserRepositoryDep) -> UserService:
    return UserService(repo=repo)


UserServiceDep = Annotated[UserService, Depends(get_user_service)]


# auto_error=False: a missing header goes through our 401 handler like a bad token
bearer = HTTPBearer(auto_error=False)


# kept here, not in auth: pages deps need it, and auth deps already import pages deps
async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    user_repo: UserRepositoryDep,
) -> User:
    payload = decode_access_token(credentials.credentials) if credentials else None
    try:
        user_id = uuid.UUID(payload["sub"]) if payload else None
    except (KeyError, ValueError):
        user_id = None
    if user_id is None:
        raise UnauthorizedError()

    user = await user_repo.get_user_by_id(user_id)
    # deleted or deactivated after the token was issued
    if not user or not user.is_active:
        raise UnauthorizedError()
    return user


CurrentUserDep = Annotated[User, Depends(get_current_user)]


def require_role(role: UserRole):
    async def check_role(user: CurrentUserDep) -> User:
        if user.role != role:
            raise ForbiddenError()
        return user

    return check_role


# shop data (pages, products, orders...) is for shop owners; admin endpoints for platform admins
ShopOwnerDep = Annotated[User, Depends(require_role(UserRole.SHOP_OWNER))]
PlatformAdminDep = Annotated[User, Depends(require_role(UserRole.PLATFORM_ADMIN))]
