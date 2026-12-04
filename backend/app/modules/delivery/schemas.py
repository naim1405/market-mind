from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.orders.models import DeliveryZone


class DeliveryRateSchema(BaseModel):
    zone: DeliveryZone
    charge: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    min_days: int = Field(ge=0, le=60)
    max_days: int = Field(ge=0, le=60)

    model_config = ConfigDict(from_attributes=True)

    @model_validator(mode="after")
    def check_days(self):
        if self.min_days > self.max_days:
            raise ValueError("min_days can't be more than max_days")
        return self


class DeliverySettingsResponse(BaseModel):
    # empty until the owner sets them up
    rates: list[DeliveryRateSchema]
    free_delivery_min_total: Decimal | None


# saved as a whole: every zone, once, so an order can always be priced
class DeliverySettingsUpdate(BaseModel):
    rates: list[DeliveryRateSchema]
    free_delivery_min_total: Decimal | None = Field(
        default=None, gt=0, max_digits=12, decimal_places=2
    )

    @model_validator(mode="after")
    def check_zones(self):
        zones = [r.zone for r in self.rates]
        if sorted(zones) != sorted(DeliveryZone):
            raise ValueError(
                "Set a rate for each zone exactly once: "
                + ", ".join(z.value for z in DeliveryZone)
            )
        return self
