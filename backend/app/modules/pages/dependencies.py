import uuid
from typing import Annotated

from fastapi import Depends

from app.core.exceptions.errors import NotFoundError
from app.db.session import SessionDep
from app.modules.pages.repositories import PagesRepository
from app.modules.pages.services import PagesService
from app.modules.users.dependencies import ShopOwnerDep


def get_pages_repository(session: SessionDep) -> PagesRepository:
    return PagesRepository(session=session)


PagesRepositoryDep = Annotated[PagesRepository, Depends(get_pages_repository)]


def get_pages_service(pages_repo: PagesRepositoryDep) -> PagesService:
    return PagesService(pages_repo)


PagesServiceDep = Annotated[PagesService, Depends(get_pages_service)]


# every /pages/{page_id}/... route goes through here: a shop owner, and the page is theirs
async def get_page_id(
    page_id: uuid.UUID, user: ShopOwnerDep, pages_repo: PagesRepositoryDep
) -> uuid.UUID:
    if not await pages_repo.get_user_page(page_id, user.id):
        # 404, not 403: don't confirm that another shop's page id exists
        raise NotFoundError("Page")
    return page_id


PageIdDep = Annotated[uuid.UUID, Depends(get_page_id)]
