from fastapi import APIRouter

from app.modules.overview.dependencies import OverviewServiceDep
from app.modules.overview.schemas import OverviewResponse
from app.modules.pages.dependencies import PageIdDep

router = APIRouter(prefix="/pages/{page_id}/overview", tags=["overview"])


# the dashboard home: what needs the owner, then today's numbers
@router.get("", response_model=OverviewResponse)
async def get_overview(page_id: PageIdDep, service: OverviewServiceDep):
    return await service.overview(page_id)
