"""Seed demo products into every connected page.

    uv run python -m app.db.seed

Safe to re-run: products are matched by (page_id, sku) and updated in place.
Pages themselves come from the Facebook login flow, so connect a page first.
"""

import asyncio
from urllib.parse import quote

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

import app.db.all_models  # noqa: F401  register every model
from app.db.session import SessionLocal, engine
from app.modules.pages.models import Pages
from app.modules.products.models import Product
from app.modules.products.schemas import ProductCreate


def image(name: str) -> str:
    return f"https://placehold.co/600x600?text={quote(name)}"


# prices in BDT; a mix of categories, discount room, low and zero stock
PRODUCTS = [
    # sku, name, category, description, selling, floor, max_discount_pct, stock
    ("TSH-001", "Classic Cotton T-Shirt", "T-Shirts", "100% combed cotton, 180 GSM. Sizes M, L, XL.", 450, 380, 10, 40),
    ("TSH-002", "Oversized Drop Shoulder Tee", "T-Shirts", "Heavy 220 GSM cotton, relaxed fit. Black, white, olive.", 650, 550, 10, 25),
    ("PLO-001", "Pique Polo Shirt", "Polo Shirts", "Breathable pique knit with ribbed collar. Navy, maroon, white.", 850, 720, 12, 18),
    ("PNJ-001", "Eid Premium Panjabi", "Panjabi", "Soft cotton-silk blend with embroidered placket.", 2450, 2050, 15, 12),
    ("PNJ-002", "Casual Cotton Panjabi", "Panjabi", "Everyday cotton panjabi, short length.", 1350, 1150, 10, 0),
    ("JNS-001", "Slim Fit Denim Jeans", "Jeans", "Stretch denim, mid-rise. Waist 28 to 36.", 1650, 1400, 12, 20),
    ("SHR-001", "Ladies Georgette Three-Piece", "Women's Wear", "Unstitched three-piece with printed dupatta.", 2200, 1850, 15, 8),
    ("SHR-002", "Cotton Kurti", "Women's Wear", "Block print cotton kurti, sizes S to XL.", 950, 800, 10, 30),
    ("ACC-001", "Leather Belt", "Accessories", "Genuine cow leather, auto lock buckle.", 750, 600, 15, 3),
    ("ACC-002", "Analog Wrist Watch", "Accessories", "Stainless steel case, water resistant 30m.", 1890, 1600, 10, 10),
    ("GAD-001", "TWS Wireless Earbuds", "Gadgets", "Bluetooth 5.3, 30h battery with case, type-C.", 1450, 1250, 8, 15),
    ("GAD-002", "20000mAh Power Bank", "Gadgets", "22.5W fast charging, dual USB + type-C.", 2100, 1850, 8, 2),
]


async def seed() -> None:
    async with SessionLocal() as session:
        pages = (await session.scalars(select(Pages))).all()
        if not pages:
            print("No pages found. Connect a Facebook page first, then re-run.")
            return

        for page in pages:
            for sku, name, category, description, selling, floor, pct, stock in PRODUCTS:
                # validate through the same schema the API uses
                data = ProductCreate(
                    sku=sku,
                    name=name,
                    category=category,
                    description=description,
                    selling_price=selling,
                    min_floor_price=floor,
                    max_discount_pct=pct,
                    stock_qty=stock,
                    image_urls=[image(name)],
                ).model_dump()
                stmt = insert(Product).values(page_id=page.id, **data)
                stmt = stmt.on_conflict_do_update(
                    index_elements=["page_id", "sku"],
                    set_={k: stmt.excluded[k] for k in data if k != "sku"},
                )
                await session.execute(stmt)
            print(f"Seeded {len(PRODUCTS)} products into '{page.name}'")

        await session.commit()
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed())
