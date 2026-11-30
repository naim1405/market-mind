from fastapi import APIRouter

from app.modules.pages.dependencies import PagesRepositoryDep
from app.modules.pages.schemas import PageResponse
from app.modules.users.dependencies import CurrentUserDep

router = APIRouter(prefix="/me/pages", tags=["pages"])


# the dashboard's entry point: which page ids can this user open
@router.get("/", response_model=list[PageResponse])
async def list_my_pages(user: CurrentUserDep, pages_repo: PagesRepositoryDep):
    return await pages_repo.list_user_pages(user.id)
