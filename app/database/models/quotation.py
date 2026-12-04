
from decimal import Decimal

from sqlalchemy import (
    String,
    Integer,
    Numeric,
    ForeignKey,
    CheckConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base


class Quotation(Base):

    __tablename__ = "quotations"

    quotation_id: Mapped[str] = mapped_column(
        String(20), primary_key=True
    )

    supplier_id: Mapped[str] = mapped_column(
        ForeignKey("suppliers.supplier_id"),
        index=True
    )

    product_id: Mapped[str] = mapped_column(
        ForeignKey("products.product_id"),
        index=True
    )

    unit_price: Mapped[Decimal] = mapped_column(
        Numeric(15, 2)
    )

    currency: Mapped[str] = mapped_column(
        String(3), default="INR"
    )

    available_quantity: Mapped[int] = mapped_column(Integer)

    delivery_days: Mapped[int] = mapped_column(Integer)

    payment_terms_days: Mapped[int] = mapped_column(Integer)

    warranty_months: Mapped[int] = mapped_column(Integer)

    validity_days: Mapped[int] = mapped_column(Integer)

    supplier = relationship(
        "Supplier", back_populates="quotations"
    )

    product = relationship(
        "Product", back_populates="quotations"
    )

    purchase_orders = relationship(
        "PurchaseOrder", back_populates="quotation"
    )

    __table_args__ = (
        CheckConstraint(
            "unit_price > 0",
            name="ck_quotation_unit_price"
        ),
        CheckConstraint(
            "available_quantity >= 0",
            name="ck_quotation_quantity"
        ),
        CheckConstraint(
            "delivery_days >= 0",
            name="ck_quotation_delivery"
        ),
        CheckConstraint(
            "payment_terms_days >= 0",
            name="ck_quotation_payment_terms"
        ),
        CheckConstraint(
            "warranty_months >= 0",
            name="ck_quotation_warranty"
        ),
        CheckConstraint(
            "validity_days > 0",
            name="ck_quotation_validity"
        ),
    )
