from typing import Annotated

from fastapi import Depends

from app.integrations.courier.client import CourierClient
from app.integrations.courier.mock import MockCourier


# the one place to switch couriers: return a real client here when it's ready
def get_courier_client() -> CourierClient:
    return MockCourier()


CourierDep = Annotated[CourierClient, Depends(get_courier_client)]
