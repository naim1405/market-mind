import uuid
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from app.modules.messages.repositories import MessageRepository
from app.modules.orders.repositories import OrderRepository
from app.modules.orders.services import STOCK_RESTORING
from app.modules.products.repositories import ProductRepository

# shortcut: every shop is in Bangladesh; make it a page setting if that changes
SHOP_TZ = ZoneInfo("Asia/Dhaka")
LOW_STOCK = 5


def today_start(now: datetime | None = None) -> datetime:
    now = (now or datetime.now(SHOP_TZ)).astimezone(SHOP_TZ)
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


class OverviewService:
    def __init__(
        self,
        order_repo: OrderRepository,
        product_repo: ProductRepository,
        message_repo: MessageRepository,
    ):
        self.order_repo = order_repo
        self.product_repo = product_repo
        self.message_repo = message_repo

    async def overview(self, page_id: uuid.UUID) -> dict:
        since = today_start()
        rows = [
            row
            for row in await self.order_repo.sales_by_status(page_id, since)
            if row[0] not in STOCK_RESTORING
        ]
        unbooked_count, unbooked_oldest_at = await self.order_repo.unbooked(page_id)
        low_stock_count, low_stock = await self.product_repo.low_stock(
            page_id, LOW_STOCK, limit=5
        )
        return {
            "today_start": since,
            "orders_today": sum(count for _, count, _ in rows),
            "sales_today": sum((amount for _, _, amount in rows), Decimal("0.00")),
            "chats_answered": await self.message_repo.count_customers_answered(page_id, since),
            "unbooked_count": unbooked_count,
            "unbooked_oldest_at": unbooked_oldest_at,
            "low_stock_threshold": LOW_STOCK,
            "low_stock_count": low_stock_count,
            "low_stock": low_stock,
        }
