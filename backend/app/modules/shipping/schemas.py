import uuid
from decimal import Decimal

from pydantic import BaseModel, Field


class BookRequest(BaseModel):
    order_ids: list[uuid.UUID] = Field(min_length=1, max_length=100)
    note: str | None = Field(default=None, max_length=300)  # for the rider, all parcels


class BookResult(BaseModel):
    order_id: uuid.UUID
    ok: bool
    tracking_id: str | None = None
    charge: Decimal | None = None
    # why the courier or the order refused, e.g. "Address is missing the area or road"
    error: str | None = None


class BookResponse(BaseModel):
    courier_name: str
    booked: int
    results: list[BookResult]


class SyncResponse(BaseModel):
    checked: int
    updated: int
