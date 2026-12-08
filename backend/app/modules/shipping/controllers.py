from fastapi import APIRouter

from app.modules.pages.dependencies import PageIdDep
from app.modules.shipping.dependencies import ShippingServiceDep
from app.modules.shipping.schemas import BookRequest, BookResponse, SyncResponse

# under /orders: these act on orders; POST paths never clash with /orders/{order_id}
router = APIRouter(prefix="/pages/{page_id}/orders", tags=["shipping"])


@router.post("/book", response_model=BookResponse)
async def book_orders(
    page_id: PageIdDep, data: BookRequest, service: ShippingServiceDep
):
    results = await service.book_orders(page_id, data.order_ids, data.note)
    return {
        "courier_name": service.courier.name,
        "booked": sum(r.ok for r in results),
        "results": results,
    }


# "when asked": the owner's refresh button; a scheduled task can call the same service
@router.post("/sync-courier", response_model=SyncResponse)
async def sync_courier(page_id: PageIdDep, service: ShippingServiceDep):
    return await service.sync_statuses(page_id)
