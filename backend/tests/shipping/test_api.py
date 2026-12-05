from decimal import Decimal

import pytest

from app.integrations.courier.client import Booking, CourierError, Parcel
from app.integrations.courier.dependencies import get_courier_client
from app.main import app
from app.modules.orders.models import DeliveryZone, Order, OrderItem, OrderStatus

pytestmark = pytest.mark.anyio


class ScriptedCourier:
    """Books anything except a refused address; track answers from a script."""

    name = "Test courier"

    def __init__(self):
        self.moves: dict[str, OrderStatus] = {}
        self.booked: list[Parcel] = []

    async def book(self, parcel: Parcel) -> Booking:
        if parcel.recipient_address == "refuse me":
            raise CourierError("Address is missing the area or road")
        self.booked.append(parcel)
        return Booking(tracking_id=f"T-{parcel.reference}", charge=Decimal(60))

    async def track(self, tracking_id: str, current: OrderStatus) -> OrderStatus:
        return self.moves.get(tracking_id, current)


@pytest.fixture
def courier():
    fake = ScriptedCourier()
    app.dependency_overrides[get_courier_client] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_courier_client, None)


@pytest.fixture
def make_order(db_session, page, customer, product):
    async def make(status=OrderStatus.CONFIRMED, address="Road 2, Mirpur 10", **extra):
        order = Order(
            page_id=page.id,
            customer_id=customer.id,
            customer_name="Rahim",
            customer_phone="01712345678",
            customer_address=address,
            delivery_zone=DeliveryZone.INSIDE_DHAKA,
            delivery_charge=Decimal(60),
            total_amount=Decimal(1560),
            status=status,
            items=[
                OrderItem(
                    product_id=product.id,
                    product_name=product.name,
                    quantity=2,
                    unit_price=Decimal(750),
                )
            ],
            **extra,
        )
        db_session.add(order)
        await db_session.flush()
        return order

    return make


async def test_book_each_order_alone(client, page, courier, make_order):
    good = await make_order()
    refused = await make_order(address="refuse me")
    shipped = await make_order(status=OrderStatus.DELIVERED)

    res = await client.post(
        f"/api/v1/pages/{page.id}/orders/book",
        json={
            "order_ids": [str(good.id), str(refused.id), str(shipped.id)],
            "note": "Call first",
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["courier_name"] == "Test courier"
    assert body["booked"] == 1
    ok, bad, done = body["results"]
    assert ok["ok"] and ok["tracking_id"] == f"T-{str(good.id)[:8].upper()}"
    assert bad == {**bad, "ok": False, "error": "Address is missing the area or road"}
    assert not done["ok"] and "waiting to be booked" in done["error"]
    assert courier.booked[0].cod_amount == Decimal(1560)
    assert courier.booked[0].note == "Call first"

    order = (await client.get(f"/api/v1/pages/{page.id}/orders/{good.id}")).json()
    assert order["status"] == "booked"
    assert order["courier_name"] == "Test courier"
    assert order["tracking_id"] == ok["tracking_id"]
    refused_now = (
        await client.get(f"/api/v1/pages/{page.id}/orders/{refused.id}")
    ).json()
    assert refused_now["status"] == "confirmed"


async def test_sync_moves_orders_and_returns_restock(
    client, db_session, page, product, courier, make_order
):
    moving = await make_order(status=OrderStatus.BOOKED, tracking_id="T-1")
    returning = await make_order(status=OrderStatus.IN_TRANSIT, tracking_id="T-2")
    await make_order(status=OrderStatus.BOOKED, tracking_id="T-3")  # no news
    await make_order(status=OrderStatus.BOOKED)  # booked by hand, no tracking id
    await make_order(status=OrderStatus.DELIVERED, tracking_id="T-4")  # settled
    courier.moves = {"T-1": OrderStatus.IN_TRANSIT, "T-2": OrderStatus.RETURNED}
    stock = product.stock_qty

    res = await client.post(f"/api/v1/pages/{page.id}/orders/sync-courier")
    assert res.status_code == 200
    assert res.json() == {"checked": 4, "updated": 2}

    get = lambda o: client.get(f"/api/v1/pages/{page.id}/orders/{o.id}")
    assert (await get(moving)).json()["status"] == "in_transit"
    assert (await get(returning)).json()["status"] == "returned"
    await db_session.refresh(product)
    assert product.stock_qty == stock + 2


async def test_sync_walks_through_a_skipped_step(client, page, courier, make_order):
    # delivered between two syncs: booked -> in transit -> delivered
    jumped = await make_order(status=OrderStatus.BOOKED, tracking_id="T-8")
    courier.moves = {"T-8": OrderStatus.DELIVERED}
    res = await client.post(f"/api/v1/pages/{page.id}/orders/sync-courier")
    assert res.json() == {"checked": 1, "updated": 1}
    order = await client.get(f"/api/v1/pages/{page.id}/orders/{jumped.id}")
    assert order.json()["status"] == "delivered"


async def test_sync_skips_a_move_the_order_cannot_make(
    client, page, courier, make_order
):
    # a courier reporting nonsense (booked -> confirmed) doesn't break the sync
    odd = await make_order(status=OrderStatus.BOOKED, tracking_id="T-9")
    courier.moves = {"T-9": OrderStatus.CONFIRMED}
    res = await client.post(f"/api/v1/pages/{page.id}/orders/sync-courier")
    assert res.json() == {"checked": 1, "updated": 0}
    order = await client.get(f"/api/v1/pages/{page.id}/orders/{odd.id}")
    assert order.json()["status"] == "booked"
