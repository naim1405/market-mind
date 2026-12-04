from typing import Annotated

from fastapi import Depends

from app.db.session import SessionDep
from app.modules.customers.dependencies import CustomerRepositoryDep
from app.modules.delivery.dependencies import DeliveryRepositoryDep
from app.modules.orders.repositories import OrderRepository
from app.modules.orders.services import OrderService
from app.modules.products.dependencies import ProductRepositoryDep


def get_order_repository(session: SessionDep) -> OrderRepository:
    return OrderRepository(session=session)


OrderRepositoryDep = Annotated[OrderRepository, Depends(get_order_repository)]


def get_order_service(
    order_repo: OrderRepositoryDep,
    product_repo: ProductRepositoryDep,
    customer_repo: CustomerRepositoryDep,
    delivery_repo: DeliveryRepositoryDep,
) -> OrderService:
    return OrderService(
        order_repo=order_repo,
        product_repo=product_repo,
        customer_repo=customer_repo,
        delivery_repo=delivery_repo,
    )


OrderServiceDep = Annotated[OrderService, Depends(get_order_service)]
