from datetime import UTC, datetime

import pytest

from app.modules.knowledge.models import KnowledgeEntry, KnowledgeType

pytestmark = pytest.mark.anyio


def setup_url(page_id):
    return f"/api/v1/pages/{page_id}/setup"


async def add_required_knowledge(db_session, page):
    db_session.add_all(
        KnowledgeEntry(page_id=page.id, type=t, title=t.value, content="...")
        for t in (
            KnowledgeType.SHOP_INFO,
            KnowledgeType.SHIPPING_POLICY,
            KnowledgeType.RETURN_POLICY,
        )
    )
    await db_session.flush()


async def test_new_page_lists_what_is_missing(client, page):
    body = (await client.get(setup_url(page.id))).json()
    assert body == {
        "has_products": False,
        "missing_knowledge": ["shop_info", "shipping_policy", "return_policy"],
        "delivery_set": True,
        "tested": False,
        "ready": False,
        "assistant_enabled": True,
    }


async def test_ready_once_required_steps_are_done(client, page, product, db_session):
    await add_required_knowledge(db_session, page)
    page.tested_at = datetime.now(UTC)
    body = (await client.get(setup_url(page.id))).json()
    assert body["ready"] is True
    assert body["tested"] is True
    assert body["missing_knowledge"] == []


async def test_cannot_go_live_before_setup(client, page, db_session):
    page.assistant_enabled = False
    await db_session.flush()
    res = await client.patch(
        f"/api/v1/pages/{page.id}", json={"assistant_enabled": True}
    )
    assert res.status_code == 400
    # switching off is always allowed
    page.assistant_enabled = True
    await db_session.flush()
    res = await client.patch(
        f"/api/v1/pages/{page.id}", json={"assistant_enabled": False}
    )
    assert res.status_code == 200
    assert res.json()["assistant_enabled"] is False


async def test_go_live(client, page, product, db_session):
    page.assistant_enabled = False
    await add_required_knowledge(db_session, page)
    res = await client.patch(
        f"/api/v1/pages/{page.id}", json={"assistant_enabled": True}
    )
    assert res.status_code == 200, res.text
    assert res.json()["assistant_enabled"] is True
