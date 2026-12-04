import uuid
from decimal import ROUND_CEILING, Decimal

from sqlalchemy.exc import IntegrityError

from app.core.exceptions.errors import BadRequestError, ConflictError, NotFoundError
from app.modules.products.importer import parse_products_csv
from app.modules.products.models import Product
from app.modules.products.repositories import ProductRepository
from app.modules.products.schemas import (
    ProductCreate,
    ProductImportResult,
    ProductUpdate,
)

CENTS = Decimal("0.01")
TAKA = Decimal("1")


def lowest_allowed_price(product: Product) -> Decimal:
    """The cheapest the AI may sell for: the max discount, but never under the floor."""
    discounted = product.selling_price * (1 - product.max_discount_pct / 100)
    return max(product.min_floor_price, discounted).quantize(CENTS, ROUND_CEILING)


class ProductService:
    def __init__(self, product_repo: ProductRepository):
        self.product_repo = product_repo

    async def create_product(self, page_id: uuid.UUID, data: ProductCreate) -> Product:
        try:
            return await self.product_repo.create_product(
                {**data.model_dump(), "page_id": page_id}
            )
        except IntegrityError:
            raise ConflictError("Product with this SKU")

    async def get_product(self, page_id: uuid.UUID, product_id: uuid.UUID) -> Product:
        product = await self.product_repo.get_product_by_id(product_id)
        if not product or product.page_id != page_id:
            raise NotFoundError("Product")
        return product

    async def evaluate_offer(
        self, page_id: uuid.UUID, product_id: uuid.UUID, offered_price: Decimal
    ) -> dict:
        """Bargaining decision for one unit. Never returns the floor itself, only a price."""
        product = await self.get_product(page_id, product_id)
        selling = product.selling_price
        lowest = lowest_allowed_price(product)

        if offered_price >= selling:
            return {"decision": "accepted", "price": selling}
        if offered_price >= lowest:
            return {"decision": "accepted", "price": offered_price.quantize(CENTS)}
        # meet halfway, rounded up to whole taka, but never below what we may sell for
        counter = max(
            lowest, ((offered_price + selling) / 2).quantize(TAKA, ROUND_CEILING)
        )
        return {"decision": "counter_offer", "price": min(counter, selling)}

    async def list_products(self, page_id: uuid.UUID, **filters) -> list[Product]:
        return await self.product_repo.list_products(page_id, **filters)

    async def update_product(
        self, page_id: uuid.UUID, product_id: uuid.UUID, data: ProductUpdate
    ) -> Product:
        product = await self.get_product(page_id, product_id)
        changes = data.model_dump(exclude_unset=True)

        # ProductUpdate can't see stored values, so check the floor against the merged result
        selling_price = changes.get("selling_price", product.selling_price)
        min_floor_price = changes.get("min_floor_price", product.min_floor_price)
        if min_floor_price > selling_price:
            raise BadRequestError("min_floor_price cannot exceed selling_price")

        try:
            return await self.product_repo.update_product(product, changes)
        except IntegrityError:
            raise ConflictError("Product with this SKU")

    async def delete_product(self, page_id: uuid.UUID, product_id: uuid.UUID) -> None:
        product = await self.get_product(page_id, product_id)
        await self.product_repo.delete_product(product)

    async def import_products(
        self, page_id: uuid.UUID, raw: bytes, dry_run: bool
    ) -> ProductImportResult:
        """Upsert products by sku. All or nothing: any bad row and nothing is saved."""
        parsed = parse_products_csv(raw)
        existing = await self.product_repo.existing_skus(
            page_id, [r.product.sku for r in parsed.rows]
        )
        save = not dry_run and not parsed.errors
        if save:
            for r in parsed.rows:
                await self.product_repo.upsert_product(
                    page_id,
                    r.product.model_dump(),
                    r.product.model_dump(include=r.provided - {"sku"}),
                )
        return ProductImportResult(
            imported=save,
            created=sum(r.product.sku not in existing for r in parsed.rows),
            updated=sum(r.product.sku in existing for r in parsed.rows),
            errors=parsed.errors,
            ignored_columns=parsed.ignored_columns,
        )
