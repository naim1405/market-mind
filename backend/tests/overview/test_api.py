from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from app.modules.customers.models import Customer
from app.modules.messages.models import Message, MessageRole
from app.modules.orders.models import DeliveryZone, Order, OrderStatus
from app.modules.overview.services import SHOP_TZ, today_start
from app.modules.products.models import Product

pytestmark = pytest.mark.anyio


def test_today_starts_at_dhaka_midnight():
    # 19:30 UTC is already 01:30 the next day in Dhaka (UTC+6)
    start = today_start(datetime(2026, 12, 4, 19, 30, tzinfo=UTC))
    assert start == datetime(2026, 12, 5, tzinfo=SHOP_TZ)


async def test_overview(client, db_session, page, customer, product):
    since = today_start()
    today, yesterday = since + timedelta(minutes=1), since - timedelta(minutes=1)

    def order(status, total, at):
        return Order(
            page_id=page.id,
            customer_id=customer.id,
            customer_name="Rahim",
            customer_phone="01712345678",
            customer_address="Mirpur",
            delivery_zone=DeliveryZone.INSIDE_DHAKA,
            delivery_charge=Decimal(60),
            total_amount=Decimal(total),
            status=status,
            created_at=at,
        )

    other = Customer(page_id=page.id, psid="psid-2", name="Karim")
    db_session.add(other)
    await db_session.flush()
    db_session.add_all(
        [
            order(OrderStatus.CONFIRMED, "1000", yesterday),  # unbooked, not today
            order(OrderStatus.CONFIRMED, "1500", today),
            order(OrderStatus.BOOKED, "500", today),
            order(OrderStatus.CANCELLED, "9999", today),
            # answered today, twice: one chat
            Message(customer_id=customer.id, role=MessageRole.MODEL, content="a", created_at=today),
            Message(customer_id=customer.id, role=MessageRole.MODEL, content="b", created_at=today),
            # only the customer spoke today; the reply was yesterday
            Message(customer_id=other.id, role=MessageRole.USER, content="c", created_at=today),
            Message(customer_id=other.id, role=MessageRole.MODEL, content="d", created_at=yesterday),
            *(
                Product(
                    page_id=page.id,
                    sku=f"S-{qty}",
                    name=f"Stock {qty}",
                    category="X",
                    selling_price=Decimal(100),
                    min_floor_price=Decimal(90),
                    stock_qty=qty,
                )
                for qty in (0, 3, 6)
            ),
        ]
    )
    await db_session.flush()

    res = await client.get(f"/api/v1/pages/{page.id}/overview")
    assert res.status_code == 200
    body = res.json()
    assert body["orders_today"] == 2
    assert Decimal(body["sales_today"]) == Decimal(2000)
    assert body["chats_answered"] == 1
    assert body["unbooked_count"] == 2
    assert datetime.fromisoformat(body["unbooked_oldest_at"]) == yesterday
    # the fixture product has 5 left, right at the threshold; 6 is fine
    assert body["low_stock_count"] == 3
    assert [p["stock_qty"] for p in body["low_stock"]] == [0, 3, 5]


async def test_overview_of_someone_elses_page_is_404(client):
    res = await client.get("/api/v1/pages/00000000-0000-0000-0000-000000000000/overview")
    assert res.status_code == 404
