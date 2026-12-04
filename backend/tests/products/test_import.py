import uuid
from decimal import Decimal

import pytest

from app.core.exceptions.errors import BadRequestError
from app.modules.products.importer import parse_products_csv, template_csv

pytestmark = pytest.mark.anyio

HEADER = "sku,name,category,selling_price,min_floor_price,stock_qty,image_urls\n"


def csv_bytes(*rows, header=HEADER):
    return (header + "".join(r + "\n" for r in rows)).encode()


# --- parsing, no db ---


def test_template_parses_cleanly():
    parsed = parse_products_csv(template_csv().encode())
    assert parsed.errors == [] and len(parsed.rows) == 1
    assert len(parsed.rows[0].product.image_urls) == 2


def test_excel_style_file():
    # byte-order mark, title-case headers, bangla text, a blank trailing line
    raw = "﻿SKU,Name,Category,Selling Price,Min Floor Price\nPJ-1,পাঞ্জাবি,Panjabi,1500,1200\n,,,,\n"
    parsed = parse_products_csv(raw.encode())
    assert parsed.errors == []
    assert parsed.rows[0].product.name == "পাঞ্জাবি"
    assert parsed.rows[0].product.image_urls == []


def test_keeps_sku_as_text():
    parsed = parse_products_csv(csv_bytes("007,Shirt,Shirts,500,400,,"))
    assert parsed.rows[0].product.sku == "007"


def test_missing_required_column_rejects_the_file():
    with pytest.raises(BadRequestError, match="min_floor_price"):
        parse_products_csv(b"sku,name,category,selling_price\nA,B,C,1\n")


def test_reports_unknown_columns():
    parsed = parse_products_csv(
        csv_bytes("A,B,C,10,5,1,,x", header=HEADER.strip() + ",stok_qty\n")
    )
    assert parsed.ignored_columns == ["stok_qty"]


def test_row_errors_point_at_row_and_column():
    parsed = parse_products_csv(
        csv_bytes(
            "A,Shirt,Shirts,abc,5,1,",  # line 2: bad price
            "B,Shirt,Shirts,100,200,1,",  # line 3: floor above price
            "C,Shirt,Shirts,100,50,1,",  # line 4: fine
            "C,Shirt,Shirts,100,50,1,",  # line 5: duplicate sku
        )
    )
    assert [(e.row, e.column) for e in parsed.errors] == [
        (2, "selling_price"),
        (3, None),
        (5, "sku"),
    ]
    assert [r.row for r in parsed.rows] == [4]


def test_blank_cells_are_not_provided():
    parsed = parse_products_csv(csv_bytes("A,Shirt,Shirts,100,50,,"))
    row = parsed.rows[0]
    assert "stock_qty" not in row.provided and "image_urls" not in row.provided
    assert row.product.stock_qty == 0  # default, used only when creating


def test_not_utf8():
    with pytest.raises(BadRequestError, match="CSV UTF-8"):
        parse_products_csv("sku,name\nA,Café\n".encode("cp1252"))


def test_header_only():
    with pytest.raises(BadRequestError, match="no products"):
        parse_products_csv(HEADER.encode())


# --- api ---


def url(page_id, suffix="import"):
    return f"/api/v1/pages/{page_id}/products/{suffix}"


async def upload(client, page, raw, dry_run=False):
    return await client.post(
        url(page.id),
        params={"dry_run": dry_run},
        files={"file": ("products.csv", raw, "text/csv")},
    )


async def list_products(client, page_id):
    return (await client.get(f"/api/v1/pages/{page_id}/products/")).json()


async def test_template_download(client, page):
    res = await client.get(url(page.id, "import-template"))
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/csv")
    assert res.text.startswith("sku,name,category")


async def test_dry_run_saves_nothing(client, page):
    res = await upload(
        client, page, csv_bytes("A,Shirt,Shirts,100,50,3,"), dry_run=True
    )
    assert res.status_code == 200, res.text
    assert res.json() == {
        "imported": False,
        "created": 1,
        "updated": 0,
        "errors": [],
        "ignored_columns": [],
    }
    assert await list_products(client, page.id) == []


async def test_creates_and_upserts_only_filled_columns(
    client, db_session, page, product
):
    # the product fixture is PJ-01 with stock 5 and one image
    raw = csv_bytes(
        "PJ-01,Cotton Panjabi v2,Panjabi,1600,1200,,",  # blank stock and images: keep them
        "NEW-1,Saree,Saree,3000,2500,2,https://x.test/a.jpg|https://x.test/b.jpg",
    )
    res = await upload(client, page, raw)
    assert res.json()["imported"] is True
    assert (res.json()["created"], res.json()["updated"]) == (1, 1)
    # the test shares one session with the app; drop its cached copy of the fixture
    page_id = page.id
    db_session.expire_all()

    by_sku = {p["sku"]: p for p in await list_products(client, page_id)}
    old = by_sku["PJ-01"]
    assert old["name"] == "Cotton Panjabi v2"
    assert Decimal(old["selling_price"]) == 1600
    assert old["stock_qty"] == 5
    assert old["image_urls"] == ["https://res.cloudinary.com/demo/a.jpg"]
    assert by_sku["NEW-1"]["image_urls"] == [
        "https://x.test/a.jpg",
        "https://x.test/b.jpg",
    ]


async def test_any_bad_row_imports_nothing(client, page):
    raw = csv_bytes("A,Shirt,Shirts,100,50,1,", "B,Shirt,Shirts,abc,50,1,")
    res = await upload(client, page, raw)
    body = res.json()
    assert body["imported"] is False
    assert body["errors"][0]["row"] == 3
    assert await list_products(client, page.id) == []


async def test_bad_file_is_400(client, page):
    res = await upload(client, page, b"name\nShirt\n")
    assert res.status_code == 400
    assert "Missing columns" in res.text


async def test_too_large(client, page):
    res = await upload(client, page, b"x" * (1024 * 1024 + 1))
    assert res.status_code == 400


async def test_other_page_is_404(client):
    res = await client.post(
        url(uuid.uuid4()),
        files={"file": ("p.csv", csv_bytes("A,B,C,1,1,,"), "text/csv")},
    )
    assert res.status_code == 404
