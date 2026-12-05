from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

from app.modules.orders.models import DeliveryZone, OrderStatus


class CourierError(Exception):
    """The courier refused a request; the message is safe to show the shop owner."""


@dataclass(frozen=True)
class Parcel:
    reference: str  # our order number, printed on the parcel label
    recipient_name: str
    recipient_phone: str
    recipient_address: str
    zone: DeliveryZone
    cod_amount: Decimal  # cash the rider collects
    note: str | None = None


@dataclass(frozen=True)
class Booking:
    tracking_id: str
    charge: Decimal  # what the courier bills the shop for this parcel


class CourierClient(Protocol):
    """What the app needs from a courier. Add a real one (Steadfast, Pathao, RedX)
    next to mock.py and return it from dependencies.get_courier_client()."""

    name: str

    async def book(self, parcel: Parcel) -> Booking:
        """Create the parcel with the courier; raise CourierError if it's refused."""
        ...

    async def track(self, tracking_id: str, current: OrderStatus) -> OrderStatus:
        """The parcel's status now, mapped to ours. `current` is our last known status;
        a real courier looks the parcel up by tracking id and can ignore it."""
        ...
