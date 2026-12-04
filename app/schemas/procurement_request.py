
from decimal import Decimal
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator
)


class ProcurementRequest(BaseModel):

    """
    Structured representation of a user's
    procurement requirements.
    """

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    product_name: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
        description="Product requested by the user"
    )

    quantity: int | None = Field(
        default=None,
        gt=0,
        strict=True,
        description="Required product quantity"
    )

    budget: Decimal | None = Field(
        default=None,
        gt=0,
        max_digits=15,
        decimal_places=2,
        allow_inf_nan=False,
        description="Maximum procurement budget"
    )

    currency: Literal["INR"] | None = Field(
        default=None,
        description="Budget currency"
    )

    delivery_days: int | None = Field(
        default=None,
        gt=0,
        strict=True,
        description="Maximum acceptable delivery days"
    )

    delivery_location: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
        description="Requested delivery location"
    )

    verified_suppliers_only: bool | None = Field(
        default=None,
        strict=True,
        description="User preference for verified suppliers"
    )

    minimum_warranty_months: int | None = Field(
        default=None,
        ge=0,
        strict=True,
        description="Minimum required warranty"
    )

    additional_requirements: list[str] = Field(
        default_factory=list,
        max_length=20,
        description="Other explicit procurement requirements"
    )

    @field_validator("currency", mode="before")
    @classmethod
    def normalize_currency(cls, value):

        if isinstance(value, str):
            return value.strip().upper()

        return value

    @field_validator("budget", mode="before")
    @classmethod
    def validate_budget_input(cls, value):

        if isinstance(value, bool):
            raise ValueError(
                "Budget cannot be a boolean"
            )

        return value

    @field_validator("additional_requirements")
    @classmethod
    def validate_requirements(cls, values):

        cleaned = []

        for value in values:

            value = value.strip()

            if not value:
                raise ValueError(
                    "Additional requirements cannot be empty"
                )

            if len(value) > 500:
                raise ValueError(
                    "Requirement exceeds 500 characters"
                )

            if value not in cleaned:
                cleaned.append(value)

        return cleaned

    def get_missing_fields(self) -> list[str]:

        required_fields = [
            "product_name",
            "quantity",
            "budget",
            "currency",
            "delivery_days",
            "delivery_location"
        ]

        return [
            field
            for field in required_fields
            if getattr(self, field) is None
        ]

    def is_complete(self) -> bool:

        return not self.get_missing_fields()
