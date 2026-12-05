import logging
import uuid

from app.core.exceptions.errors import AppError, BadRequestError
from app.integrations.courier.client import CourierClient, CourierError, Parcel
from app.modules.orders.models import OrderStatus
from app.modules.orders.repositories import OrderRepository
from app.modules.orders.schemas import OrderUpdate
from app.modules.orders.services import ALLOWED_TRANSITIONS, OrderService
from app.modules.shipping.schemas import BookResult

logger = logging.getLogger("uvicorn.error")

# parcels the courier still has; anything else is settled
WITH_COURIER = [OrderStatus.BOOKED, OrderStatus.IN_TRANSIT]


class ShippingService:
    def __init__(
        self,
        order_service: OrderService,
        order_repo: OrderRepository,
        courier: CourierClient,
    ):
        self.order_service = order_service
        self.order_repo = order_repo
        self.courier = courier

    async def book_orders(
        self, page_id: uuid.UUID, order_ids: list[uuid.UUID], note: str | None
    ) -> list[BookResult]:
        """Book confirmed orders with the courier; each order succeeds or fails alone."""
        results = []
        for order_id in dict.fromkeys(order_ids):  # drop repeats, keep order
            try:
                async with self.order_repo.db_session.begin_nested():
                    order = await self.order_service.get_order(page_id, order_id)
                    if order.status != OrderStatus.CONFIRMED:
                        raise BadRequestError(
                            "Only orders waiting to be booked can be booked"
                        )
                    # shortcut: if saving fails after this, the courier keeps an orphan
                    # parcel; real couriers need a cancel call here
                    booking = await self.courier.book(
                        Parcel(
                            reference=str(order.id)[:8].upper(),
                            recipient_name=order.customer_name,
                            recipient_phone=order.customer_phone,
                            recipient_address=order.customer_address,
                            zone=order.delivery_zone,
                            cod_amount=order.total_amount,
                            note=note,
                        )
                    )
                    await self.order_service.update_order(
                        page_id,
                        order_id,
                        OrderUpdate(
                            status=OrderStatus.BOOKED,
                            courier_name=self.courier.name,
                            tracking_id=booking.tracking_id,
                        ),
                    )
                results.append(
                    BookResult(
                        order_id=order_id,
                        ok=True,
                        tracking_id=booking.tracking_id,
                        charge=booking.charge,
                    )
                )
            except (AppError, CourierError) as e:
                results.append(BookResult(order_id=order_id, ok=False, error=str(e)))
        return results

    async def sync_statuses(self, page_id: uuid.UUID) -> dict:
        """Ask the courier about every parcel it still has and move orders along."""
        # shortcut: one page of 500 parcels, one call each; batch when a courier allows
        orders = await self.order_repo.list_orders(
            page_id, statuses=WITH_COURIER, limit=500
        )
        updated = 0
        for order in orders:
            if not order.tracking_id:
                continue  # booked by hand without a tracking id the courier knows
            try:
                status = await self.courier.track(order.tracking_id, order.status)
                if status == order.status:
                    continue
                # a courier can skip "in transit" between two syncs; walk through it
                steps = [status]
                if (
                    order.status == OrderStatus.BOOKED
                    and status in ALLOWED_TRANSITIONS[OrderStatus.IN_TRANSIT]
                ):
                    steps = [OrderStatus.IN_TRANSIT, status]
                async with self.order_repo.db_session.begin_nested():
                    for step in steps:
                        # through update_order, so a return puts the stock back
                        await self.order_service.update_order(
                            page_id, order.id, OrderUpdate(status=step)
                        )
                updated += 1
            except (AppError, CourierError) as e:
                # one bad parcel shouldn't stop the rest; it's retried next sync
                logger.warning(f"[courier] sync failed for {order.tracking_id}: {e}")
        return {"checked": len(orders), "updated": updated}
