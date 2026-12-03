import uuid

import pytest

from app.modules.pages.models import Pages
from app.modules.users.models import User

pytestmark = pytest.mark.anyio

ENTRY = {"type": "faq", "title": "Cash on delivery?", "content": "Yes, COD all over Bangladesh."}


def url(page_id, entry_id=None):
    base = f"/api/v1/pages/{page_id}/knowledge/"
    return f"{base}{entry_id}" if entry_id else base


async def create(client, page, **override):
    res = await client.post(url(page.id), json={**ENTRY, **override})
    assert res.status_code == 201, res.text
    return res.json()


async def test_create_defaults_always_include_to_false(client, page):
    body = await create(client, page)
    assert body["page_id"] == str(page.id)
    assert body["title"] == ENTRY["title"] and body["always_include"] is False


@pytest.mark.parametrize(
    "override",
    [
        {"title": ""},
        {"content": ""},
        {"title": "x" * 201},
        {"content": "x" * 20001},
        {"type": "product"},
    ],
)
async def test_create_rejects_invalid_body(client, page, override):
    assert (await client.post(url(page.id), json={**ENTRY, **override})).status_code == 422


async def test_list_filters_and_get(client, page):
    pinned = await create(client, page, title="Delivery time", always_include=True)
    faq = await create(client, page)

    all_ids = {e["id"] for e in (await client.get(url(page.id))).json()}
    assert all_ids == {pinned["id"], faq["id"]}

    only_pinned = (await client.get(url(page.id), params={"always_include": True})).json()
    assert [e["id"] for e in only_pinned] == [pinned["id"]]

    assert (await client.get(url(page.id, faq["id"]))).json()["content"] == ENTRY["content"]


async def test_update_changes_only_given_fields(client, page):
    entry = await create(client, page)
    res = await client.patch(url(page.id, entry["id"]), json={"always_include": True})
    assert res.status_code == 200
    assert res.json()["always_include"] is True and res.json()["title"] == ENTRY["title"]


async def test_delete(client, page):
    entry = await create(client, page)
    assert (await client.delete(url(page.id, entry["id"]))).status_code == 204
    assert (await client.get(url(page.id, entry["id"]))).status_code == 404


async def test_unknown_entry_is_404(client, page):
    assert (await client.get(url(page.id, uuid.uuid4()))).status_code == 404


async def test_entry_of_another_page_is_404(client, page, db_session):
    # same owner, second page: the entry id must not work through the first page's url
    other = Pages(facebook_id="fb-page-9", name="Second Shop", access_token="t", user_id=page.user_id)
    db_session.add(other)
    await db_session.flush()
    entry = await create(client, other)

    assert (await client.get(url(page.id, entry["id"]))).status_code == 404
    assert (await client.patch(url(page.id, entry["id"]), json={"title": "x"})).status_code == 404
    assert (await client.delete(url(page.id, entry["id"]))).status_code == 404


async def test_another_owners_page_is_404(client, db_session):
    stranger = User(email="s@example.com", name="S", facebook_id="fb-user-9")
    db_session.add(stranger)
    await db_session.flush()
    their_page = Pages(facebook_id="fb-page-10", name="Theirs", access_token="t", user_id=stranger.id)
    db_session.add(their_page)
    await db_session.flush()

    assert (await client.post(url(their_page.id), json=ENTRY)).status_code == 404


async def test_content_cap_depends_on_type(client, page):
    long = "x" * 5000
    assert (await client.post(url(page.id), json={**ENTRY, "content": long})).status_code == 400
    policy = await create(client, page, type="return_policy", content=long)

    # turning a long policy into a faq would break the faq cap
    res = await client.patch(url(page.id, policy["id"]), json={"type": "faq"})
    assert res.status_code == 400


async def test_one_policy_of_each_type_per_page(client, page):
    first = await create(client, page, type="return_policy")
    dup = await client.post(url(page.id), json={**ENTRY, "type": "return_policy"})
    assert dup.status_code == 409

    # many faqs are fine, and a faq can't be turned into a second return policy
    faq = await create(client, page)
    await create(client, page)
    res = await client.patch(url(page.id, faq["id"]), json={"type": "return_policy"})
    assert res.status_code == 409

    # deleting the policy frees the slot
    await client.delete(url(page.id, first["id"]))
    assert (await client.patch(url(page.id, faq["id"]), json={"type": "return_policy"})).status_code == 200


async def test_list_filters_by_type(client, page):
    policy = await create(client, page, type="shipping_policy")
    await create(client, page)
    res = await client.get(url(page.id), params={"type": "shipping_policy"})
    assert [e["id"] for e in res.json()] == [policy["id"]]


async def test_update_reingests_only_when_chunks_change(client, page, monkeypatch):
    from unittest.mock import AsyncMock

    from app.modules.knowledge import controllers

    kiq = AsyncMock()
    monkeypatch.setattr(controllers.ingest_entry_task, "kiq", kiq)
    entry = await create(client, page)
    kiq.reset_mock()

    await client.patch(url(page.id, entry["id"]), json={"always_include": True})
    kiq.assert_not_awaited()

    res = await client.patch(url(page.id, entry["id"]), json={"content": "New answer"})
    assert res.status_code == 200
    kiq.assert_awaited_once_with(entry_id=uuid.UUID(entry["id"]))
