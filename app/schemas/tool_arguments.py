
from decimal import Decimal
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator
)


class ToolArguments(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )


class CostCalculatorArguments(ToolArguments):

    unit_price: Decimal = Field(
        gt=0,
        le=100000000,
        decimal_places=2,
        allow_inf_nan=False,
        description="Price of one unit in INR"
    )

    quantity: int = Field(
        gt=0,
        le=1000000,
        strict=True,
        description="Number of units required"
    )

    @field_validator("unit_price", mode="before")
    @classmethod
    def reject_boolean_price(cls, value):

        if isinstance(value, bool):

            raise ValueError(
                "Unit price cannot be a boolean"
            )

        return value


class SupplierSearchArguments(ToolArguments):

    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
        description="Supplier name or partial name"
    )

    city: str | None = Field(
        default=None,
        min_length=1,
        max_length=100,
        description="Supplier city"
    )

    verified: bool | None = Field(
        default=None,
        strict=True,
        description="Filter by supplier verification status"
    )

    risk_level: Literal[
        "Low",
        "Medium",
        "High"
    ] | None = Field(
        default=None,
        description="Supplier risk classification"
    )

    min_quality_score: int | None = Field(
        default=None,
        ge=0,
        le=100,
        strict=True,
        description="Minimum supplier quality score"
    )

    min_delivery_score: int | None = Field(
        default=None,
        ge=0,
        le=100,
        strict=True,
        description="Minimum supplier delivery score"
    )

    limit: int = Field(
        default=10,
        ge=1,
        le=50,
        strict=True,
        description="Maximum number of suppliers returned"
    )


class ProductSearchArguments(ToolArguments):

    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
        description="Product name or partial name"
    )

    category: str | None = Field(
        default=None,
        min_length=1,
        max_length=100,
        description="Product category"
    )

    min_price: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=15,
        decimal_places=2,
        allow_inf_nan=False,
        description="Minimum reference price in INR"
    )

    max_price: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=15,
        decimal_places=2,
        allow_inf_nan=False,
        description="Maximum reference price in INR"
    )

    min_stock: int | None = Field(
        default=None,
        ge=0,
        strict=True,
        description="Minimum available catalog stock"
    )

    limit: int = Field(
        default=10,
        ge=1,
        le=50,
        strict=True,
        description="Maximum number of products returned"
    )

    @field_validator(
        "min_price",
        "max_price",
        mode="before"
    )
    @classmethod
    def reject_boolean_price(cls, value):

        if isinstance(value, bool):

            raise ValueError(
                "Price cannot be a boolean"
            )

        return value
    @model_validator(mode="after")
    def validate_price_range(self):

        if (
            self.min_price is not None
            and self.max_price is not None
            and self.min_price > self.max_price
        ):

            raise ValueError(
                "Minimum price cannot exceed maximum price"
            )

        return self

class InvoiceMatchingArguments(ToolArguments):

    invoice_id: str = Field(
        pattern=r"^INV[0-9]{4,10}$",
        description="Unique invoice identifier, such as INV0001"
    )
