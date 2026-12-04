import uuid

from fastapi import APIRouter

from app.modules.delivery.dependencies import DeliveryRepositoryDep
from app.modules.delivery.repositories import DeliveryRepository
from app.modules.delivery.schemas import (
    DeliverySettingsResponse,
    DeliverySettingsUpdate,
)
from app.modules.pages.dependencies import PageIdDep

router = APIRouter(prefix="/pages/{page_id}/delivery", tags=["delivery"])


# a dict, so the response model reads the orm rows with from_attributes
async def _settings(page_id: uuid.UUID, repo: DeliveryRepository) -> dict:
    return {
        "rates": await repo.list_rates(page_id),
        "free_delivery_min_total": await repo.get_free_delivery_min_total(page_id),
    }


@router.get("/", response_model=DeliverySettingsResponse)
async def get_delivery_settings(page_id: PageIdDep, repo: DeliveryRepositoryDep):
    return await _settings(page_id, repo)


@router.put("/", response_model=DeliverySettingsResponse)
async def update_delivery_settings(
    page_id: PageIdDep, data: DeliverySettingsUpdate, repo: DeliveryRepositoryDep
):
    await repo.replace_settings(
        page_id,
        [r.model_dump() for r in data.rates],
        data.free_delivery_min_total,
    )
    return await _settings(page_id, repo)
