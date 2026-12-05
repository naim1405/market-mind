from typing import Annotated

from fastapi import Depends

from app.modules.messages.dependencies import MessageRepositoryDep
from app.modules.orders.dependencies import OrderRepositoryDep
from app.modules.overview.services import OverviewService
from app.modules.products.dependencies import ProductRepositoryDep


def get_overview_service(
    order_repo: OrderRepositoryDep,
    product_repo: ProductRepositoryDep,
    message_repo: MessageRepositoryDep,
) -> OverviewService:
    return OverviewService(order_repo, product_repo, message_repo)


OverviewServiceDep = Annotated[OverviewService, Depends(get_overview_service)]
