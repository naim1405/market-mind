import uuid
from decimal import Decimal

from sqlalchemy import delete, insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.delivery.models import DeliveryRate
from app.modules.orders.models import DeliveryZone
from app.modules.pages.models import Pages


class DeliveryRepository:
    def __init__(self, session: AsyncSession):
        self.db_session = session

    async def list_rates(self, page_id: uuid.UUID) -> list[DeliveryRate]:
        stmt = (
            select(DeliveryRate)
            .where(DeliveryRate.page_id == page_id)
            .order_by(DeliveryRate.charge)
        )
        return list((await self.db_session.scalars(stmt)).all())

    async def get_free_delivery_min_total(self, page_id: uuid.UUID) -> Decimal | None:
        stmt = select(Pages.free_delivery_min_total).where(Pages.id == page_id)
        return await self.db_session.scalar(stmt)

    # the zone's rate plus the page's free-delivery threshold, in one query
    async def get_rate(
        self, page_id: uuid.UUID, zone: DeliveryZone
    ) -> tuple[DeliveryRate, Decimal | None] | None:
        stmt = (
            select(DeliveryRate, Pages.free_delivery_min_total)
            .join(Pages, Pages.id == DeliveryRate.page_id)
            .where(DeliveryRate.page_id == page_id, DeliveryRate.zone == zone)
        )
        row = (await self.db_session.execute(stmt)).one_or_none()
        return (row[0], row[1]) if row else None

    async def replace_settings(
        self,
        page_id: uuid.UUID,
        rates: list[dict],
        free_delivery_min_total: Decimal | None,
    ) -> None:
        await self.db_session.execute(
            delete(DeliveryRate).where(DeliveryRate.page_id == page_id)
        )
        await self.db_session.execute(
            insert(DeliveryRate), [{"page_id": page_id, **r} for r in rates]
        )
        await self.db_session.execute(
            update(Pages)
            .where(Pages.id == page_id)
            .values(free_delivery_min_total=free_delivery_min_total)
        )
