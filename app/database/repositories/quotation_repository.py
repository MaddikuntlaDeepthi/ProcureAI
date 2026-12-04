
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import select, func
from sqlalchemy.orm import Session, joinedload

from app.database.models import (
    Quotation,
    Supplier,
    Product,
)


class QuotationRepository:

    def __init__(self, db: Session):

        self.db = db

    def base_query(self):

        return select(Quotation).options(
            joinedload(Quotation.supplier),
            joinedload(Quotation.product),
        )

    def get_by_id(self, quotation_id: str):

        statement = self.base_query().where(
            Quotation.quotation_id == quotation_id
        )

        return self.db.scalars(statement).one_or_none()

    def search(
        self,
        product_id: str | None = None,
        supplier_id: str | None = None,
        min_quantity: int | None = None,
        max_delivery_days: int | None = None,
        max_unit_price: Decimal | None = None,
        verified_only: bool = False,
        exclude_high_risk: bool = False,
        limit: int = 100,
    ):

        if not 1 <= limit <= 100:
            raise ValueError("Invalid limit")

        statement = self.base_query().join(
            Quotation.supplier
        )

        if product_id:

            statement = statement.where(
                Quotation.product_id == product_id
            )

        if supplier_id:

            statement = statement.where(
                Quotation.supplier_id == supplier_id
            )

        if min_quantity is not None:

            if min_quantity <= 0:
                raise ValueError("Quantity must be positive")

            statement = statement.where(
                Quotation.available_quantity >= min_quantity
            )

        if max_delivery_days is not None:

            if max_delivery_days <= 0:
                raise ValueError("Invalid delivery deadline")

            statement = statement.where(
                Quotation.delivery_days <= max_delivery_days
            )

        if max_unit_price is not None:

            if (
                not max_unit_price.is_finite()
                or max_unit_price <= 0
            ):
                raise ValueError("Invalid unit price")

            statement = statement.where(
                Quotation.unit_price <= max_unit_price
            )

        if verified_only:

            statement = statement.where(
                Supplier.verified.is_(True)
            )

        if exclude_high_risk:

            statement = statement.where(
                Supplier.risk_level.in_(["Low", "Medium"])
            )

        statement = statement.order_by(
            Quotation.unit_price,
            Quotation.delivery_days,
            Quotation.quotation_id
        ).limit(limit)

        return self.db.scalars(statement).all()

    def get_by_product(self, product_id: str):

        return self.search(product_id=product_id)

    def get_by_supplier(self, supplier_id: str):

        return self.search(supplier_id=supplier_id)

    def get_eligible_quotations(
        self,
        product_id: str,
        quantity: int,
        max_delivery_days: int | None = None,
    ):

        return self.search(
            product_id=product_id,
            min_quantity=quantity,
            max_delivery_days=max_delivery_days,
            verified_only=True,
            exclude_high_risk=True,
        )

    def count(self):

        statement = (
            select(func.count())
            .select_from(Quotation)
        )

        return self.db.scalar(statement)

    @staticmethod
    def calculate_cost(
        quotation,
        quantity: int,
        tax_rate: Decimal = Decimal("0.18"),
    ):

        if quantity <= 0:
            raise ValueError("Quantity must be positive")

        if quantity > quotation.available_quantity:
            raise ValueError("Insufficient available quantity")

        if not tax_rate.is_finite() or not 0 <= tax_rate <= 1:
            raise ValueError("Invalid tax rate")

        def money(value):

            return value.quantize(
                Decimal("0.01"),
                rounding=ROUND_HALF_UP
            )

        subtotal = money(
            quotation.unit_price * quantity
        )

        tax_amount = money(
            subtotal * tax_rate
        )

        total_amount = money(
            subtotal + tax_amount
        )

        return {
            "quotation_id": quotation.quotation_id,
            "quantity": quantity,
            "unit_price": str(quotation.unit_price),
            "subtotal": str(subtotal),
            "tax_rate": str(tax_rate),
            "tax_amount": str(tax_amount),
            "total_amount": str(total_amount),
            "currency": quotation.currency,
        }

    @staticmethod
    def to_dict(quotation):

        if quotation is None:
            return None

        return {
            "quotation_id": quotation.quotation_id,
            "supplier_id": quotation.supplier_id,
            "supplier_name": quotation.supplier.supplier_name,
            "product_id": quotation.product_id,
            "product_name": quotation.product.product_name,
            "unit_price": str(quotation.unit_price),
            "currency": quotation.currency,
            "available_quantity": quotation.available_quantity,
            "delivery_days": quotation.delivery_days,
            "payment_terms_days": quotation.payment_terms_days,
            "warranty_months": quotation.warranty_months,
            "validity_days": quotation.validity_days,
            "quality_score": quotation.supplier.quality_score,
            "delivery_score": quotation.supplier.delivery_score,
            "risk_level": quotation.supplier.risk_level,
            "verified": quotation.supplier.verified,
        }
