import uuid

import pytest
from sqlalchemy import delete

from app.modules.delivery.models import DeliveryRate

pytestmark = pytest.mark.anyio

RATES = [
    {"zone": "inside_dhaka", "charge": "70.00", "min_days": 1, "max_days": 2},
    {"zone": "sub_dhaka", "charge": "110.00", "min_days": 2, "max_days": 3},
    {"zone": "outside_dhaka", "charge": "130.00", "min_days": 3, "max_days": 5},
]


def url(page_id):
    return f"/api/v1/pages/{page_id}/delivery/"


async def test_replace_and_read_back(client, page):
    res = await client.put(
        url(page.id), json={"rates": RATES, "free_delivery_min_total": "3000"}
    )
    assert res.status_code == 200, res.text
    assert res.json() == {"rates": RATES, "free_delivery_min_total": "3000.00"}
    assert (await client.get(url(page.id))).json() == res.json()


async def test_empty_until_set(client, page, db_session):
    await db_session.execute(
        delete(DeliveryRate).where(DeliveryRate.page_id == page.id)
    )
    res = await client.get(url(page.id))
    assert res.json() == {"rates": [], "free_delivery_min_total": None}


@pytest.mark.parametrize(
    "rates",
    [
        RATES[:2],  # a zone missing
        [*RATES, RATES[0]],  # a zone twice
        [{**RATES[0], "min_days": 3, "max_days": 1}, *RATES[1:]],
        [{**RATES[0], "charge": "-1"}, *RATES[1:]],
    ],
)
async def test_rejects_bad_rates(client, page, rates):
    res = await client.put(url(page.id), json={"rates": rates})
    assert res.status_code == 422


async def test_other_page_is_404(client):
    assert (await client.get(url(uuid.uuid4()))).status_code == 404
    assert (
        await client.put(url(uuid.uuid4()), json={"rates": RATES})
    ).status_code == 404
