import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class LowStockProduct(BaseModel):
    id: uuid.UUID
    name: str
    sku: str
    stock_qty: int

    model_config = ConfigDict(from_attributes=True)


class OverviewResponse(BaseModel):
    today_start: datetime
    # today's numbers; cancelled and returned orders don't count
    orders_today: int
    sales_today: Decimal  # order totals, delivery included
    chats_answered: int
    # needs you
    unbooked_count: int
    unbooked_oldest_at: datetime | None
    low_stock_threshold: int
    low_stock_count: int  # includes sold-out products
    low_stock: list[LowStockProduct]
