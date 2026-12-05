import random
import re
import time
import uuid
from collections.abc import Callable
from decimal import Decimal

from app.integrations.courier.client import Booking, CourierError, Parcel
from app.modules.orders.models import DeliveryZone, OrderStatus

CHARGES = {
    DeliveryZone.INSIDE_DHAKA: Decimal("60.00"),
    DeliveryZone.SUB_DHAKA: Decimal("100.00"),
    DeliveryZone.OUTSIDE_DHAKA: Decimal("130.00"),
}
BD_MOBILE = re.compile(r"^01[3-9]\d{8}$")


class MockCourier:
    """A pretend courier for development and demos: no network, no account.

    Booking fails the way real couriers do on bad addresses and phones. Each `track`
    call moves a parcel at most one step, booked -> in transit -> delivered, sometimes
    staying put and sometimes coming back returned. The outcome is seeded by the
    tracking id, current status and minute, so asking twice in a minute gives the same
    answer and a parcel that stalled gets a fresh roll a minute later."""

    name = "Mock courier"

    def __init__(self, minute: Callable[[], int] = lambda: int(time.time() // 60)):
        self.minute = minute

    async def book(self, parcel: Parcel) -> Booking:
        if not BD_MOBILE.match(parcel.recipient_phone):
            raise CourierError("Phone number isn't a valid Bangladeshi mobile")
        if len(parcel.recipient_address.split()) < 3:
            raise CourierError("Address is missing the area or road")
        return Booking(
            tracking_id=f"MOCK-{uuid.uuid4().hex[:8].upper()}",
            charge=CHARGES[parcel.zone],
        )

    async def track(self, tracking_id: str, current: OrderStatus) -> OrderStatus:
        roll = random.Random(f"{tracking_id}:{current}:{self.minute()}").random()
        if current == OrderStatus.BOOKED:
            return OrderStatus.BOOKED if roll < 0.2 else OrderStatus.IN_TRANSIT
        if current == OrderStatus.IN_TRANSIT:
            if roll < 0.2:
                return OrderStatus.IN_TRANSIT
            return OrderStatus.RETURNED if roll < 0.35 else OrderStatus.DELIVERED
        return current
