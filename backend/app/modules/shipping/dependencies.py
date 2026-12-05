from typing import Annotated

from fastapi import Depends

from app.integrations.courier.dependencies import CourierDep
from app.modules.orders.dependencies import OrderRepositoryDep, OrderServiceDep
from app.modules.shipping.services import ShippingService


def get_shipping_service(
    order_service: OrderServiceDep, order_repo: OrderRepositoryDep, courier: CourierDep
) -> ShippingService:
    return ShippingService(order_service, order_repo, courier)


ShippingServiceDep = Annotated[ShippingService, Depends(get_shipping_service)]
