import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.mcpserver.exceptions import ToolError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions.errors import AppError
from app.db.session import SessionLocal
from app.integrations.courier.dependencies import get_courier_client
from app.modules.customers.repositories import CustomerRepository
from app.modules.delivery.repositories import DeliveryRepository
from app.modules.messages.repositories import MessageRepository
from app.modules.orders.repositories import OrderRepository
from app.modules.orders.services import OrderService
from app.modules.pages.models import Pages
from app.modules.products.repositories import ProductRepository
from app.modules.products.services import ProductService
from app.modules.shipping.services import ShippingService


@dataclass
class OwnerToolContext:
    session: AsyncSession
    page: Pages
    product_service: ProductService
    order_service: OrderService
    customer_repo: CustomerRepository
    message_repo: MessageRepository
    shipping_service: ShippingService


stdio_page_id: uuid.UUID | None = None  # set in __main__.py, used in tools.py


@asynccontextmanager
async def owner_context() -> AsyncIterator[OwnerToolContext]:
    async with SessionLocal() as session:

        access = get_access_token()
        if access and access.claims:
            page_id = uuid.UUID(access.claims["page_id"])
        elif stdio_page_id:
            page_id = stdio_page_id
        else:
            raise ToolError("Not authenticated")
        page = await session.get(Pages, page_id)

        product_repo = ProductRepository(session)
        product_service = ProductService(product_repo)
        customer_repo = CustomerRepository(session)
        order_repo = OrderRepository(session)
        order_service = OrderService(
            order_repo, product_repo, customer_repo, DeliveryRepository(session)
        )
        msg_repo = MessageRepository(session)
        shipping_service = ShippingService(
            order_service, order_repo, get_courier_client()
        )

        ctx = OwnerToolContext(
            session=session,
            page=page,
            product_service=product_service,
            order_service=order_service,
            customer_repo=customer_repo,
            message_repo=msg_repo,
            shipping_service=shipping_service,
        )
        try:
            yield ctx
        except AppError as e:
            # MCP hides unexpected errors from the model; ToolError passes the reason on
            raise ToolError(str(e)) from e
        await session.commit()  # an error skips this, so closing the session rolls back
