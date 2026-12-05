from decimal import Decimal

import pytest

from app.integrations.courier.client import CourierError, Parcel
from app.integrations.courier.mock import MockCourier
from app.modules.orders.models import DeliveryZone, OrderStatus
from app.modules.orders.services import ALLOWED_TRANSITIONS

pytestmark = pytest.mark.anyio


def parcel(**override):
    return Parcel(
        **{
            "reference": "ABC12345",
            "recipient_name": "Rahim",
            "recipient_phone": "01712345678",
            "recipient_address": "House 4, Road 2, Mirpur 10, Dhaka",
            "zone": DeliveryZone.INSIDE_DHAKA,
            "cod_amount": Decimal(1560),
            **override,
        }
    )


async def test_book_returns_tracking_id_and_zone_charge():
    booking = await MockCourier().book(parcel(zone=DeliveryZone.OUTSIDE_DHAKA))
    assert booking.tracking_id.startswith("MOCK-")
    assert booking.charge == Decimal("130.00")


@pytest.mark.parametrize(
    ("override", "error"),
    [
        ({"recipient_address": "Mirpur"}, "Address"),
        ({"recipient_phone": "01212345678"}, "Phone"),
    ],
)
async def test_book_refuses_bad_parcels(override, error):
    with pytest.raises(CourierError, match=error):
        await MockCourier().book(parcel(**override))


async def test_track_is_repeatable_and_only_makes_allowed_moves():
    courier = MockCourier(minute=lambda: 1)
    seen = set()
    for n in range(200):
        tid = f"MOCK-{n}"
        for current in (OrderStatus.BOOKED, OrderStatus.IN_TRANSIT):
            new = await courier.track(tid, current)
            assert new == await courier.track(
                tid, current
            )  # same question, same answer
            assert new == current or new in ALLOWED_TRANSITIONS[current]
            seen.add((current, new))
    # every variation shows up: stalls, progress and returns
    assert seen == {
        (OrderStatus.BOOKED, OrderStatus.BOOKED),
        (OrderStatus.BOOKED, OrderStatus.IN_TRANSIT),
        (OrderStatus.IN_TRANSIT, OrderStatus.IN_TRANSIT),
        (OrderStatus.IN_TRANSIT, OrderStatus.DELIVERED),
        (OrderStatus.IN_TRANSIT, OrderStatus.RETURNED),
    }
    assert await courier.track("MOCK-1", OrderStatus.DELIVERED) == OrderStatus.DELIVERED


async def test_a_stalled_parcel_moves_on_later():
    now = [0]
    courier = MockCourier(minute=lambda: now[0])
    stalled = None
    for n in range(100):
        if await courier.track(f"MOCK-{n}", OrderStatus.BOOKED) == OrderStatus.BOOKED:
            stalled = f"MOCK-{n}"
            break
    assert stalled
    moves = []
    for now[0] in range(1, 30):
        moves.append(await courier.track(stalled, OrderStatus.BOOKED))
    assert OrderStatus.IN_TRANSIT in moves
