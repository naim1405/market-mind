from fastapi import APIRouter

from app.modules.pages.dependencies import (
    PageIdDep,
    PagesRepositoryDep,
    PagesServiceDep,
)
from app.modules.pages.schemas import PageResponse, PageSettingsUpdate, SetupProgress
from app.modules.users.dependencies import ShopOwnerDep

router = APIRouter(prefix="/me/pages", tags=["pages"])


# the dashboard's entry point: which page ids can this user open
@router.get("/", response_model=list[PageResponse])
async def list_my_pages(user: ShopOwnerDep, pages_repo: PagesRepositoryDep):
    return await pages_repo.list_user_pages(user.id)


page_router = APIRouter(prefix="/pages/{page_id}", tags=["pages"])


@page_router.patch("", response_model=PageResponse)
async def update_page(page_id: PageIdDep, data: PageSettingsUpdate, service: PagesServiceDep):
    return await service.update_page(page_id, data)


# the onboarding checklist; `ready` gates the go-live switch
@page_router.get("/setup", response_model=SetupProgress)
async def get_setup_progress(page_id: PageIdDep, service: PagesServiceDep):
    return await service.setup_progress(page_id)
