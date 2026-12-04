from typing import Annotated

from fastapi import Depends

from app.db.session import SessionDep
from app.modules.delivery.repositories import DeliveryRepository


def get_delivery_repository(session: SessionDep) -> DeliveryRepository:
    return DeliveryRepository(session=session)


DeliveryRepositoryDep = Annotated[DeliveryRepository, Depends(get_delivery_repository)]
