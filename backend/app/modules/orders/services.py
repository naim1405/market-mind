import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy.exc import IntegrityError

from app.core.exceptions.errors import (
    AppError,
    BadRequestError,
    ConflictError,
    NotFoundError,
)
from app.modules.customers.models import Customer
from app.modules.customers.repositories import CustomerRepository
from app.modules.delivery.repositories import DeliveryRepository
from app.modules.orders.models import DeliveryZone, Order, OrderStatus
from app.modules.orders.repositories import OrderRepository
from app.modules.orders.schemas import (
    BulkStatusResult,
    OrderCreate,
    OrderItemCreate,
    OrderUpdate,
)
from app.modules.products.repositories import ProductRepository
from app.modules.products.services import lowest_allowed_price

# match the db's NUMERIC(12, 2) so a fresh order serializes like a reloaded one
CENTS = Decimal("0.01")

ALLOWED_TRANSITIONS = {
    OrderStatus.CONFIRMED: {OrderStatus.BOOKED, OrderStatus.CANCELLED},
    OrderStatus.BOOKED: {OrderStatus.IN_TRANSIT, OrderStatus.CANCELLED},
    OrderStatus.IN_TRANSIT: {OrderStatus.DELIVERED, OrderStatus.RETURNED},
    OrderStatus.DELIVERED: set(),
    OrderStatus.RETURNED: set(),
    OrderStatus.CANCELLED: set(),
}

# statuses where the goods are back on the shelf
STOCK_RESTORING = {OrderStatus.CANCELLED, OrderStatus.RETURNED}


def normalize_phone(phone: str) -> str:
    """+8801712345678 / 8801712345678 / 01712345678 -> 01712345678"""
    return phone.removeprefix("+").removeprefix("88")


class OrderService:
    def __init__(
        self,
        order_repo: OrderRepository,
        product_repo: ProductRepository,
        customer_repo: CustomerRepository,
        delivery_repo: DeliveryRepository,
    ):
        self.order_repo = order_repo
        self.product_repo = product_repo
        self.customer_repo = customer_repo
        self.delivery_repo = delivery_repo

    async def quote_order(
        self,
        page_id: uuid.UUID,
        items: list[OrderItemCreate],
        delivery_zone: DeliveryZone,
        enforce_max_discount: bool = False,
    ) -> dict:
        """Price a cart without creating anything; same numbers create_order would use."""
        priced = await self._price_items(page_id, items, enforce_max_discount)
        for line in priced:
            if line["product"].stock_qty < line["quantity"]:
                raise BadRequestError(f"Not enough stock for {line['product'].name}")
        subtotal = sum(
            (line["unit_price"] * line["quantity"] for line in priced), Decimal(0)
        )
        delivery_charge = await self._delivery_charge(page_id, delivery_zone, subtotal)
        return {
            "items": [
                {
                    "product_id": line["product"].id,
                    "product_name": line["product"].name,
                    "quantity": line["quantity"],
                    "unit_price": line["unit_price"],
                    "line_total": line["unit_price"] * line["quantity"],
                }
                for line in priced
            ],
            "subtotal": subtotal,
            "delivery_charge": delivery_charge,
            "total": subtotal + delivery_charge,
        }

    # enforce_max_discount: the AI may only sell down to the max discount; the owner
    # (dashboard) may go down to the floor
    async def create_order(
        self, page_id: uuid.UUID, data: OrderCreate, enforce_max_discount: bool = False
    ) -> Order:
        phone = normalize_phone(data.customer_phone)
        customer = await self._get_or_create_customer(page_id, data, phone)

        priced = await self._price_items(page_id, data.items, enforce_max_discount)

        items = []
        for line in priced:
            product = line["product"]
            # any failure raises, and the request rollback undoes earlier deductions
            if not await self.product_repo.deduct_stock(product.id, line["quantity"]):
                raise BadRequestError(f"Not enough stock for {product.name}")
            items.append(
                {
                    "product_id": product.id,
                    "product_name": product.name,
                    "quantity": line["quantity"],
                    "unit_price": line["unit_price"],
                }
            )

        subtotal = sum((i["unit_price"] * i["quantity"] for i in items), Decimal(0))
        delivery_charge = await self._delivery_charge(
            page_id, data.delivery_zone, subtotal
        )

        return await self.order_repo.create_order(
            {
                "page_id": page_id,
                "customer_id": customer.id,
                "customer_name": data.customer_name,
                "customer_phone": phone,
                "customer_address": data.customer_address,
                "delivery_zone": data.delivery_zone,
                "note": data.note,
                "delivery_charge": delivery_charge,
                "total_amount": subtotal + delivery_charge,
            },
            items,
        )

    async def _delivery_charge(
        self, page_id: uuid.UUID, zone: DeliveryZone, subtotal: Decimal
    ) -> Decimal:
        found = await self.delivery_repo.get_rate(page_id, zone)
        if not found:
            raise BadRequestError("Delivery charges aren't set up for this page yet")
        rate, free_from = found
        if free_from is not None and subtotal >= free_from:
            return Decimal("0.00")
        return rate.charge

    async def bulk_update_status(
        self, page_id: uuid.UUID, order_ids: list[uuid.UUID], status: OrderStatus
    ) -> list[BulkStatusResult]:
        """Move many orders at once, e.g. the morning's parcels to in transit.
        Each order succeeds or fails on its own; one bad order doesn't stop the rest."""
        if status == OrderStatus.BOOKED:
            # booking needs each parcel's own tracking id
            raise BadRequestError("Book orders one at a time with their tracking id")
        results = []
        for order_id in dict.fromkeys(order_ids):  # drop repeats, keep order
            try:
                # savepoint: a failed order (e.g. half-restored stock) leaves nothing behind
                async with self.order_repo.db_session.begin_nested():
                    await self.update_order(page_id, order_id, OrderUpdate(status=status))
                results.append(BulkStatusResult(order_id=order_id, ok=True))
            except AppError as e:
                results.append(BulkStatusResult(order_id=order_id, ok=False, error=str(e)))
        return results

    async def get_order(self, page_id: uuid.UUID, order_id: uuid.UUID) -> Order:
        order = await self.order_repo.get_order_by_id(order_id)
        if not order or order.page_id != page_id:
            raise NotFoundError("Order")
        return order

    async def list_orders(self, page_id: uuid.UUID, **filters) -> list[Order]:
        return await self.order_repo.list_orders(page_id, **filters)

    async def sales_summary(self, page_id: uuid.UUID, since: datetime) -> dict:
        rows = await self.order_repo.sales_by_status(page_id, since)
        return {
            "since": since,
            "orders": sum(count for _, count, _ in rows),
            # cancelled and returned orders never turn into money
            "order_value": sum(
                (amount for status, _, amount in rows if status not in STOCK_RESTORING),
                Decimal("0.00"),
            ),
            "delivered_value": sum(
                (
                    amount
                    for status, _, amount in rows
                    if status == OrderStatus.DELIVERED
                ),
                Decimal("0.00"),
            ),
            "by_status": {
                status: {"orders": count, "amount": amount}
                for status, count, amount in rows
            },
        }

    async def update_order(
        self, page_id: uuid.UUID, order_id: uuid.UUID, data: OrderUpdate
    ) -> Order:
        order = await self.get_order(page_id, order_id)
        changes = data.model_dump(exclude_unset=True)

        if "customer_phone" in changes:
            changes["customer_phone"] = normalize_phone(changes["customer_phone"])

        new_status = changes.get("status")
        if new_status and new_status != order.status:
            if new_status not in ALLOWED_TRANSITIONS[order.status]:
                raise BadRequestError(f"Cannot change order from {order.status} to {new_status}")
            if new_status == OrderStatus.BOOKED and not changes.get("tracking_id", order.tracking_id):
                raise BadRequestError("A tracking_id is required to book the parcel")
            if new_status in STOCK_RESTORING:
                for item in order.items:
                    if item.product_id:  # product may have been deleted since
                        await self.product_repo.restore_stock(item.product_id, item.quantity)

        try:
            return await self.order_repo.update_order(order, changes)
        except IntegrityError:
            raise ConflictError("Order with this tracking_id")

    async def _price_items(
        self,
        page_id: uuid.UUID,
        items: list[OrderItemCreate],
        enforce_max_discount: bool,
    ) -> list[dict]:
        product_ids = [item.product_id for item in items]
        if len(set(product_ids)) != len(product_ids):
            raise BadRequestError(
                "Each product can appear only once; use quantity instead"
            )

        products = {
            p.id: p
            for p in await self.product_repo.get_products_by_ids(page_id, product_ids)
        }
        if len(products) != len(product_ids):
            raise NotFoundError("Product")

        priced = []
        for item in items:
            product = products[item.product_id]
            unit_price = (
                item.unit_price
                if item.unit_price is not None
                else product.selling_price
            )
            unit_price = Decimal(unit_price).quantize(CENTS)
            minimum = (
                lowest_allowed_price(product)
                if enforce_max_discount
                else product.min_floor_price
            )
            if unit_price < minimum:
                # don't reveal the floor: this message can reach customers via the AI
                raise BadRequestError(
                    f"Price for {product.name} is below the allowed minimum"
                )
            priced.append(
                {
                    "product": product,
                    "quantity": item.quantity,
                    "unit_price": unit_price,
                }
            )
        return priced

    async def _get_or_create_customer(
        self, page_id: uuid.UUID, data: OrderCreate, phone: str
    ) -> Customer:
        if data.customer_psid:
            customer = await self.customer_repo.get_customer_by_psid(page_id, data.customer_psid)
        else:
            customer = await self.customer_repo.get_customer_by_phone(page_id, phone)

        details = {"name": data.customer_name, "phone": phone, "address": data.customer_address}
        if customer:
            # keep the latest delivery details as the customer's saved ones
            return await self.customer_repo.update_customer(customer, details)
        return await self.customer_repo.create_customer(
            {"page_id": page_id, "psid": data.customer_psid, **details}
        )
