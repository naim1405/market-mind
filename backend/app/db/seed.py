"""Fill one page with demo data in every table, for testing.

    uv run python -m app.db.upload_seed_images  # uploads demo photos and prints SKU/URL pairs
    # Paste the printed URLs into SEED_IMAGE_URLS_BY_SKU below.
    uv run python -m app.db.seed

The uploader uses CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY and CLOUDINARY_API_SECRET
from backend/.env. If the URL map below is empty, new products get no seed photo and
existing product photos are left unchanged.

Which page:
- SEED_PAGE_ID in .env: that page (e.g. your own connected test page).
- unset: a demo shop owner and demo page are created (no Facebook needed), so anyone
  can run it; log in with SEED_DEMO_EMAIL / SEED_DEMO_PASSWORD.

Safe to re-run:
- products, delivery charges and knowledge are upserted;
- seed customers (psid "seed-…") and their messages and orders are deleted and recreated;
- real customers, messages and orders on the page are never touched.

Knowledge is indexed through the embedder (EMBEDDINGS_URL, or Google); if it's down, entries
are saved anyway and get indexed the next time they're edited or the seed re-runs.
"""

import asyncio
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import httpx
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

import app.db.all_models  # noqa: F401  register every model
from app.core.security import hash_password
from app.db.session import SessionLocal, engine
from app.integrations.embeddings.dependencies import get_embedding_client
from app.modules.customers.models import Customer
from app.modules.delivery.repositories import DeliveryRepository
from app.modules.knowledge.models import SINGLE_PER_PAGE, KnowledgeEntry, KnowledgeType
from app.modules.knowledge.repositories import KnowledgeRepository
from app.modules.knowledge.services import KnowledgeService
from app.modules.messages.models import Message, MessageRole
from app.modules.orders.models import DeliveryZone, Order, OrderItem, OrderStatus
from app.modules.pages.models import Pages
from app.modules.products.models import Product
from app.modules.products.schemas import ProductCreate
from app.modules.users.models import User


class SeedSettings(BaseSettings):
    # empty counts as unset, so the blank SEED_PAGE_ID= from .env.example means "demo page"
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    SEED_PAGE_ID: uuid.UUID | None = None
    # only used when SEED_PAGE_ID is unset; local demo login, not a real account
    SEED_DEMO_EMAIL: str = "demo@example.com"
    SEED_DEMO_PASSWORD: str = "demo-password"


SEED_PSID = "seed-"  # marks seed customers, so a re-run only replaces seed data
DEMO_FACEBOOK_ID = "seed-demo-page"

# Paste the uploader's product_id/SKU + URL log into this map after upload.
# Keep each SKU's URLs in main, then alt order.
# BEGIN SEED IMAGE URLS
SEED_IMAGE_URLS_BY_SKU: dict[str, list[str]] = {
    "TSH-001": [
        "https://res.cloudinary.com/dw4kt9ib7/image/upload/v1796835316/market-mind-seed/products/TSH-001.jpg",
        "https://res.cloudinary.com/dw4kt9ib7/image/upload/v1796836302/market-mind-seed/products/TSH-001/alt.jpg",
    ],
    "TSH-002": [
        "https://res.cloudinary.com/dw4kt9ib7/image/upload/v1796835318/market-mind-seed/products/TSH-002.jpg",
        "https://res.cloudinary.com/dw4kt9ib7/image/upload/v1796836304/market-mind-seed/products/TSH-002/alt.jpg",
    ],
    "PLO-001": [
        "https://res.cloudinary.com/dw4kt9ib7/image/upload/v1796835320/market-mind-seed/products/PLO-001.jpg",
        "https://res.cloudinary.com/dw4kt9ib7/image/upload/v1796836305/market-mind-seed/products/PLO-001/alt.jpg",
    ],
    "PNJ-001": [
        "https://res.cloudinary.com/dw4kt9ib7/image/upload/v1796835321/market-mind-seed/products/PNJ-001.jpg",
        "https://res.cloudinary.com/dw4kt9ib7/image/upload/v1796836307/market-mind-seed/products/PNJ-001/alt.jpg",
    ],
    "PNJ-002": [
        "https://res.cloudinary.com/dw4kt9ib7/image/upload/v1796835323/market-mind-seed/products/PNJ-002.jpg",
        "https://res.cloudinary.com/dw4kt9ib7/image/upload/v1796836309/market-mind-seed/products/PNJ-002/alt.jpg",
    ],
    "JNS-001": [
        "https://res.cloudinary.com/dw4kt9ib7/image/upload/v1796835325/market-mind-seed/products/JNS-001.jpg",
        "https://res.cloudinary.com/dw4kt9ib7/image/upload/v1796836310/market-mind-seed/products/JNS-001/alt.jpg",
    ],
    "SHR-001": [
        "https://res.cloudinary.com/dw4kt9ib7/image/upload/v1796835326/market-mind-seed/products/SHR-001.jpg",
        "https://res.cloudinary.com/dw4kt9ib7/image/upload/v1796836312/market-mind-seed/products/SHR-001/alt.jpg",
    ],
    "SHR-002": [
        "https://res.cloudinary.com/dw4kt9ib7/image/upload/v1796835328/market-mind-seed/products/SHR-002.jpg",
        "https://res.cloudinary.com/dw4kt9ib7/image/upload/v1796836313/market-mind-seed/products/SHR-002/alt.jpg",
    ],
    "ACC-001": [
        "https://res.cloudinary.com/dw4kt9ib7/image/upload/v1796835330/market-mind-seed/products/ACC-001.jpg",
        "https://res.cloudinary.com/dw4kt9ib7/image/upload/v1796836315/market-mind-seed/products/ACC-001/alt.jpg",
    ],
    "ACC-002": [
        "https://res.cloudinary.com/dw4kt9ib7/image/upload/v1796835331/market-mind-seed/products/ACC-002.jpg",
        "https://res.cloudinary.com/dw4kt9ib7/image/upload/v1796836316/market-mind-seed/products/ACC-002/alt.jpg",
    ],
    "GAD-001": [
        "https://res.cloudinary.com/dw4kt9ib7/image/upload/v1796835333/market-mind-seed/products/GAD-001.jpg",
        "https://res.cloudinary.com/dw4kt9ib7/image/upload/v1796836318/market-mind-seed/products/GAD-001/alt.jpg",
    ],
    "GAD-002": [
        "https://res.cloudinary.com/dw4kt9ib7/image/upload/v1796835335/market-mind-seed/products/GAD-002.jpg",
        "https://res.cloudinary.com/dw4kt9ib7/image/upload/v1796836319/market-mind-seed/products/GAD-002/alt.jpg",
    ],
}
# END SEED IMAGE URLS


# --- data ---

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

# zone: (charge, min days, max days)
DELIVERY = {
    DeliveryZone.INSIDE_DHAKA: (Decimal(60), 1, 2),
    DeliveryZone.SUB_DHAKA: (Decimal(100), 2, 3),
    DeliveryZone.OUTSIDE_DHAKA: (Decimal(120), 3, 5),
}
FREE_DELIVERY_FROM = Decimal(5000)

KNOWLEDGE = [
    (KnowledgeType.SHOP_INFO, "About the shop",
     ("We are an online clothing and accessories shop based in Mirpur 10, Dhaka. "
      "We reply on Messenger every day from 10am to 10pm. Call or WhatsApp 01700-000000 for urgent help. "
      "Payment: cash on delivery everywhere, or bKash / Nagad in advance.")),
    (KnowledgeType.SHIPPING_POLICY, "Delivery policy",
     ("We deliver all over Bangladesh through Steadfast and Pathao.\n\n"
      "Inside Dhaka: 60 taka, 1-2 days. Sub Dhaka (Savar, Gazipur, Narayanganj, Keraniganj): 100 taka, 2-3 days. "
      "Outside Dhaka: 120 taka, 3-5 days.\n\n"
      "Delivery is free on orders of 5000 taka or more. Cash on delivery is available everywhere; "
      "you can check the product in front of the rider before paying.")),
    (KnowledgeType.RETURN_POLICY, "Return and exchange policy",
     ("Exchange within 3 days of delivery if the size doesn't fit or the product is faulty. "
      "The product must be unused, unwashed and have its tag.\n\n"
      "If we sent the wrong or a faulty item, we pay delivery both ways. For a size exchange the customer pays the delivery charge. "
      "Refunds go to bKash or Nagad within 5 working days after we receive the product. "
      "If you refuse a parcel at the door without a reason, please pay the delivery charge.")),
    (KnowledgeType.PRIVACY_POLICY, "Privacy policy",
     ("We only use your name, phone number and address to deliver your order and contact you about it. "
      "We share them only with the courier delivering your parcel and never sell them.")),

    (KnowledgeType.FAQ, "Do you have sizes above XXL?",
     "T-shirts and polos go up to XXL. Panjabis go up to 46 (XXXL). Ask us for a specific product."),
    (KnowledgeType.FAQ, "Can I pay in advance with bKash?",
     "Yes. Send money to our bKash merchant number 01700-000000 and share the transaction id in the chat."),
    (KnowledgeType.FAQ, "How do I wash cotton panjabi?",
     "Hand wash or gentle machine wash in cold water, dry in shade, iron on medium heat."),
    (KnowledgeType.FAQ, "Is there a physical shop?",
     "No, we are online only. You can check the product in front of the delivery rider before paying."),
]

# key, name, phone, address, zone, conversation (customer first, then alternating)
CUSTOMERS = [
    ("1", "Karim Ahmed", "01712345678", "House 12, Road 5, Mirpur 10, Dhaka", DeliveryZone.INSIDE_DHAKA, [
        "Eid premium panjabi ase? dam koto?",
        "Ji, Eid Premium Panjabi stock e ase. Dam ৳2,450.",
        "2200 dibo",
        "Apnar jonno ৳2,300 korte pari, er niche somvob na.",
        "ok 2300 e nibo, size L",
        "Order summary: 1x Eid Premium Panjabi (L) ৳2,300 + delivery ৳60 = ৳2,360. Confirm korben?",
        "confirm",
        "Order confirm hoyeche! Order number dewa holo, 1-2 diner moddhe pouche jabe.",
    ]),
    ("2", "Rahima Begum", "01898765432", "Flat 3B, Agrabad C/A, Chattogram", DeliveryZone.OUTSIDE_DHAKA, [
        "kurti er size ki ki ase?",
        "Cotton Kurti S theke XL porjonto ase. Dam ৳950.",
        "2 ta nibo, M size. chattogram e delivery charge koto?",
        "Chattogram outside Dhaka, delivery ৳120, 3-5 din lagbe. Total ৳2,020.",
        "thik ase confirm",
        "Order confirm hoyeche. Dhonnobad!",
    ]),
    ("3", "Jamal Hossain", "01555123456", "Tongi Station Road, Gazipur", DeliveryZone.SUB_DHAKA, [
        "earbuds er battery koto ghonta?",
        "TWS Wireless Earbuds e case soho 30 ghonta battery. Dam ৳1,450.",
        "power bank o nibo",
        "20000mAh Power Bank ৳2,100. Duto mile ৳3,550 + Gazipur delivery ৳100 = ৳3,650.",
        "ok",
        "Order confirm hoyeche!",
    ]),
    ("4", "Nusrat Jahan", "01911223344", "Zindabazar, Sylhet", DeliveryZone.OUTSIDE_DHAKA, [
        "three piece er color ki ki?",
        "Ladies Georgette Three-Piece printed dupatta soho, kayekta color e ase. Dam ৳2,200.",
        "2 ta nibo",
        "2 ta ৳4,400 + delivery ৳120 = ৳4,520. Confirm korben?",
        "ji",
        "Order confirm hoyeche.",
    ]),
    ("5", "Tanvir Rahman", "01633445566", "Dhanmondi 27, Dhaka", DeliveryZone.INSIDE_DHAKA, [
        "jeans waist 32 ase?",
        "Slim Fit Denim Jeans waist 28 theke 36 porjonto ase, 32 o ase. Dam ৳1,650.",
        "belt soho nibo",
        "Jeans ৳1,650 + Leather Belt ৳750 + delivery ৳60 = ৳2,460.",
        "confirm",
        "Order confirm hoyeche!",
    ]),
    ("6", "Sharmin Akter", "01744556677", "Fatullah, Narayanganj", DeliveryZone.SUB_DHAKA, [
        "watch ta ki water proof?",
        "Analog Wrist Watch 30m water resistant, mane brishti ba hat dhowa te somossa nei.",
        "order korbo",
        "Watch ৳1,890 + delivery ৳100 = ৳1,990. Confirm?",
        "yes",
        "Order confirm hoyeche.",
    ]),
    ("7", "Arif Chowdhury", "01822334455", "Shaheb Bazar, Rajshahi", DeliveryZone.OUTSIDE_DHAKA, [
        "casual panjabi ase?",
        "Dukkhito, Casual Cotton Panjabi ekhon stock e nei. Eid Premium Panjabi ase ৳2,450.",
        "taile polo shirt 3 ta",
        "3 ta Pique Polo Shirt ৳2,550 + delivery ৳120 = ৳2,670.",
        "confirm",
        "Order confirm hoyeche!",
    ]),
    ("8", "Mitu Das", "01599887766", "Mohammadpur, Dhaka", DeliveryZone.INSIDE_DHAKA, [
        "return policy ki?",
        "Size na mile delivery er 3 diner moddhe exchange kora jay, product unused ar tag soho thakte hobe.",
        "ok, oversized tee black ta kemon?",
        "Oversized Drop Shoulder Tee 220 GSM heavy cotton, relaxed fit. Dam ৳650.",
    ]),
]

COURIERS = ["Steadfast", "Pathao", "RedX"]

# customer key, status, days ago, items (sku, qty, agreed unit price or None), note
ORDERS = [
    ("1", OrderStatus.CONFIRMED, 0, [("PNJ-001", 1, 2300)], "Size L"),
    ("2", OrderStatus.CONFIRMED, 0, [("SHR-002", 2, None)], "Size M"),
    ("3", OrderStatus.CONFIRMED, 1, [("GAD-001", 1, None), ("GAD-002", 1, None)], None),
    ("4", OrderStatus.BOOKED, 1, [("SHR-001", 2, None)], None),
    ("5", OrderStatus.BOOKED, 2, [("JNS-001", 1, None), ("ACC-001", 1, None)], "Waist 32"),
    ("6", OrderStatus.IN_TRANSIT, 3, [("ACC-002", 1, None)], None),
    ("7", OrderStatus.IN_TRANSIT, 3, [("PLO-001", 3, None)], "Navy, maroon, white"),
    ("1", OrderStatus.DELIVERED, 9, [("TSH-001", 3, 420)], None),
    ("2", OrderStatus.DELIVERED, 12, [("SHR-001", 1, None), ("SHR-002", 3, None)], None),
    ("3", OrderStatus.DELIVERED, 20, [("GAD-001", 2, 1400)], None),
    ("5", OrderStatus.RETURNED, 15, [("PNJ-001", 1, None)], "Customer refused at the door"),
    ("6", OrderStatus.CANCELLED, 6, [("TSH-002", 2, None)], "Customer cancelled on Messenger"),
]


# --- steps ---


async def resolve_page(session: AsyncSession, settings: SeedSettings) -> Pages:
    if settings.SEED_PAGE_ID:
        page = await session.get(Pages, settings.SEED_PAGE_ID)
        if not page:
            raise SystemExit("SEED_PAGE_ID doesn't match any page. Check it, or unset it for a demo page.")
        return page

    # no page given: a demo owner and page, never someone's real page
    user = await session.scalar(select(User).where(User.email == settings.SEED_DEMO_EMAIL))
    if not user:
        user = User(
            email=settings.SEED_DEMO_EMAIL,
            name="Demo Owner",
            password_hash=hash_password(settings.SEED_DEMO_PASSWORD),
        )
        session.add(user)
        await session.flush()
    page = await session.scalar(select(Pages).where(Pages.facebook_id == DEMO_FACEBOOK_ID))
    if not page:
        # not a real Facebook page: Messenger replies to it will fail, the dashboard works
        page = Pages(facebook_id=DEMO_FACEBOOK_ID, name="Demo Fashion House", access_token="demo", user_id=user.id)
        session.add(page)
        await session.flush()
    print(f"Using the demo page; log in as {settings.SEED_DEMO_EMAIL}")
    return page


async def seed_products(
    session: AsyncSession,
    page: Pages,
    image_urls_by_sku: dict[str, list[str]] | None = None,
) -> dict[str, Product]:
    image_urls_by_sku = image_urls_by_sku or {}
    for sku, name, category, description, selling, floor, pct, stock in PRODUCTS:
        # validate through the same schema the API uses
        product_image_urls = image_urls_by_sku.get(sku, [])
        data = ProductCreate(
            sku=sku,
            name=name,
            category=category,
            description=description,
            selling_price=Decimal(selling),
            min_floor_price=Decimal(floor),
            max_discount_pct=Decimal(pct),
            stock_qty=stock,
            image_urls=product_image_urls,
        ).model_dump()
        stmt = insert(Product).values(page_id=page.id, **data)
        update_fields = {k: stmt.excluded[k] for k in data if k != "sku"}
        # If the optional upload step hasn't run, leave existing product photos alone.
        # A newly inserted seeded product still gets an empty image_urls list.
        if sku not in image_urls_by_sku:
            update_fields.pop("image_urls", None)
        stmt = stmt.on_conflict_do_update(
            index_elements=["page_id", "sku"],
            set_=update_fields,
        )
        await session.execute(stmt)
    products = await session.scalars(select(Product).where(Product.page_id == page.id))
    return {p.sku: p for p in products}


async def seed_delivery(session: AsyncSession, page: Pages) -> None:
    rates = [
        {"zone": zone, "charge": charge, "min_days": lo, "max_days": hi}
        for zone, (charge, lo, hi) in DELIVERY.items()
    ]
    await DeliveryRepository(session).replace_settings(page.id, rates, FREE_DELIVERY_FROM)


async def seed_knowledge(session: AsyncSession, page: Pages) -> list[uuid.UUID]:
    existing = (
        await session.scalars(select(KnowledgeEntry).where(KnowledgeEntry.page_id == page.id))
    ).all()
    ids = []
    for type_, title, content in KNOWLEDGE:
        # one of each policy per page; FAQs and shop info are matched by title
        entry = next(
            (e for e in existing if e.type == type_ and (type_ in SINGLE_PER_PAGE or e.title == title)),
            None,
        )
        if entry:
            entry.title, entry.content = title, content
        else:
            entry = KnowledgeEntry(page_id=page.id, type=type_, title=title, content=content)
            session.add(entry)
        await session.flush()
        ids.append(entry.id)
    return ids


async def seed_conversations_and_orders(
    session: AsyncSession, page: Pages, products: dict[str, Product]
) -> int:
    # replace last run's seed customers; their messages go with them (cascade), orders don't
    old = select(Customer.id).where(Customer.page_id == page.id, Customer.psid.startswith(SEED_PSID))
    await session.execute(delete(Order).where(Order.customer_id.in_(old)))
    await session.execute(delete(Customer).where(Customer.id.in_(old)))

    now = datetime.now(UTC)
    customers = {}
    for key, name, phone, address, _zone, chat in CUSTOMERS:
        customer = Customer(page_id=page.id, psid=f"{SEED_PSID}{key}", name=name, phone=phone, address=address)
        session.add(customer)
        await session.flush()
        customers[key] = customer
        started = now - timedelta(hours=int(key) * 5)
        for i, text in enumerate(chat):
            session.add(
                Message(
                    customer_id=customer.id,
                    role=MessageRole.USER if i % 2 == 0 else MessageRole.MODEL,
                    content=text,
                    mid=f"{SEED_PSID}{page.id}-{key}-{i}",
                    created_at=started + timedelta(minutes=i),
                )
            )

    zones = {key: zone for key, _, _, _, zone, _ in CUSTOMERS}
    for n, (key, status, days_ago, items, note) in enumerate(ORDERS, start=1):
        customer = customers[key]
        lines = [
            (products[sku], qty, Decimal(price) if price else products[sku].selling_price)
            for sku, qty, price in items
        ]
        subtotal = sum((price * qty for _, qty, price in lines), Decimal(0))
        zone = zones[key]
        charge = Decimal(0) if subtotal >= FREE_DELIVERY_FROM else DELIVERY[zone][0]
        shipped = status in {OrderStatus.BOOKED, OrderStatus.IN_TRANSIT, OrderStatus.DELIVERED, OrderStatus.RETURNED}
        placed = now - timedelta(days=days_ago, hours=n)
        session.add(
            Order(
                page_id=page.id,
                customer_id=customer.id,
                status=status,
                customer_name=customer.name,
                customer_phone=customer.phone,
                customer_address=customer.address,
                note=note,
                delivery_zone=zone,
                delivery_charge=charge,
                total_amount=subtotal + charge,
                courier_name=COURIERS[n % len(COURIERS)] if shipped else None,
                # unique across pages too, so include the page
                tracking_id=f"SEED-{str(page.id)[:6].upper()}-{n:04d}" if shipped else None,
                created_at=placed,
                updated_at=placed,
                items=[
                    OrderItem(product_id=p.id, product_name=p.name, quantity=qty, unit_price=price)
                    for p, qty, price in lines
                ],
            )
        )
    await session.flush()
    return len(ORDERS)


async def index_knowledge(entry_ids: list[uuid.UUID]) -> int:
    """Embed the entries so search works; same code path as the background task."""
    indexed = 0
    for entry_id in entry_ids:
        async with SessionLocal() as session:
            service = KnowledgeService(
                KnowledgeRepository(session), embedding_client=get_embedding_client()
            )
            try:
                await service.ingest_entry(entry_id=entry_id)
                await session.commit()
                indexed += 1
            except httpx.HTTPError as e:
                print(f"  Embedder unavailable ({e.__class__.__name__}); knowledge saved but not searchable yet.")
                return indexed
    return indexed


async def seed() -> None:
    settings = SeedSettings()
    seed_image_urls = SEED_IMAGE_URLS_BY_SKU
    if seed_image_urls:
        photo_count = sum(len(urls) for urls in seed_image_urls.values())
        print(
            f"Using {photo_count} uploaded Cloudinary photos "
            f"across {len(seed_image_urls)} products"
        )
    else:
        print(
            "No Cloudinary seed URLs are embedded yet. Run the uploader, then paste its "
            "URL log into SEED_IMAGE_URLS_BY_SKU; existing product photos will be preserved."
        )

    async with SessionLocal() as session:
        page = await resolve_page(session, settings)
        products = await seed_products(session, page, seed_image_urls)
        await seed_delivery(session, page)
        entry_ids = await seed_knowledge(session, page)
        orders = await seed_conversations_and_orders(session, page, products)
        await session.commit()
        print(
            f"Seeded '{page.name}': {len(products)} products, delivery charges, "
            f"{len(entry_ids)} knowledge entries, {len(CUSTOMERS)} customers with chats, {orders} orders"
        )

    indexed = await index_knowledge(entry_ids)
    print(f"Indexed {indexed} of {len(entry_ids)} knowledge entries for search")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed())
