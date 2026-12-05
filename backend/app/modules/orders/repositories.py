import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import String, cast, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.orders.models import Order, OrderItem, OrderStatus


class OrderRepository:
    def __init__(self, session: AsyncSession):
        self.db_session = session

    async def create_order(self, data: dict, items: list[dict]) -> Order:
        order = Order(**data, items=[OrderItem(**item) for item in items])
        self.db_session.add(order)
        await self.db_session.flush()
        return order

    async def get_order_by_id(self, order_id: uuid.UUID) -> Order | None:
        return await self.db_session.get(Order, order_id)

    async def get_order_by_tracking_id(
        self, page_id: uuid.UUID, tracking_id: str
    ) -> Order | None:
        stmt = select(Order).where(
            Order.page_id == page_id, Order.tracking_id == tracking_id
        )
        result = await self.db_session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_orders(
        self,
        page_id: uuid.UUID,
        status: OrderStatus | None = None,
        statuses: list[OrderStatus] | None = None,
        customer_id: uuid.UUID | None = None,
        since: datetime | None = None,
        search: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Order]:
        stmt = select(Order).where(Order.page_id == page_id)
        if status:
            stmt = stmt.where(Order.status == status)
        if statuses:
            stmt = stmt.where(Order.status.in_(statuses))
        if search and (term := search.strip().lstrip("#").strip()):
            # name, or the order number the assistant gives customers (start of the id)
            matches = [
                Order.customer_name.icontains(term, autoescape=True),
                cast(Order.id, String).istartswith(term.lower(), autoescape=True),
            ]
            # phones are stored as 01XXXXXXXXX; match any run of 4+ digits, ignoring +88
            digits = "".join(c for c in term if c.isdigit())
            if len(digits) >= 4:
                local = digits[2:] if digits.startswith("880") else digits
                matches.append(Order.customer_phone.contains(local, autoescape=True))
            stmt = stmt.where(or_(*matches))
        if customer_id:
            stmt = stmt.where(Order.customer_id == customer_id)
        if since:
            stmt = stmt.where(Order.created_at >= since)

        stmt = stmt.order_by(Order.created_at.desc()).limit(limit).offset(offset)
        result = await self.db_session.execute(stmt)
        return list(result.scalars().all())

    # (status, order count, total amount) per status for orders placed since `since`
    async def sales_by_status(
        self, page_id: uuid.UUID, since: datetime
    ) -> list[tuple[OrderStatus, int, Decimal]]:
        stmt = (
            select(Order.status, func.count(), func.sum(Order.total_amount))
            .where(Order.page_id == page_id, Order.created_at >= since)
            .group_by(Order.status)
        )
        result = await self.db_session.execute(stmt)
        return [tuple(row) for row in result.all()]

    # confirmed orders still waiting for a courier: how many, and since when
    async def unbooked(self, page_id: uuid.UUID) -> tuple[int, datetime | None]:
        stmt = select(func.count(), func.min(Order.created_at)).where(
            Order.page_id == page_id, Order.status == OrderStatus.CONFIRMED
        )
        count, oldest = (await self.db_session.execute(stmt)).one()
        return count, oldest

    async def update_order(self, order: Order, data: dict) -> Order:
        for field, value in data.items():
            setattr(order, field, value)
        await self.db_session.flush()
        # updated_at is set by the db on update; reload it so the response can read it
        await self.db_session.refresh(order)
        return order
