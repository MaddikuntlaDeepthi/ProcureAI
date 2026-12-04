
from datetime import date
from decimal import Decimal

from sqlalchemy import (
    String,
    Integer,
    Numeric,
    Date,
    ForeignKey,
    CheckConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base


class Invoice(Base):

    __tablename__ = "invoices"

    invoice_id: Mapped[str] = mapped_column(
        String(20), primary_key=True
    )

    po_id: Mapped[str] = mapped_column(
        ForeignKey("purchase_orders.po_id"),
        index=True
    )

    supplier_id: Mapped[str] = mapped_column(
        ForeignKey("suppliers.supplier_id"),
        index=True
    )

    product_id: Mapped[str] = mapped_column(
        ForeignKey("products.product_id"),
        index=True
    )

    invoice_date: Mapped[date] = mapped_column(
        Date, index=True
    )

    quantity: Mapped[int] = mapped_column(Integer)

    unit_price: Mapped[Decimal] = mapped_column(Numeric(15, 2))

    subtotal: Mapped[Decimal] = mapped_column(Numeric(15, 2))

    tax_amount: Mapped[Decimal] = mapped_column(Numeric(15, 2))

    total_amount: Mapped[Decimal] = mapped_column(Numeric(15, 2))

    currency: Mapped[str] = mapped_column(
        String(3), default="INR"
    )

    payment_status: Mapped[str] = mapped_column(
        String(30), default="Pending", index=True
    )

    purchase_order = relationship(
        "PurchaseOrder", back_populates="invoices"
    )

    supplier = relationship(
        "Supplier", back_populates="invoices"
    )

    product = relationship(
        "Product", back_populates="invoices"
    )

    __table_args__ = (
        CheckConstraint(
            "quantity > 0",
            name="ck_invoice_quantity"
        ),
        CheckConstraint(
            "unit_price > 0",
            name="ck_invoice_unit_price"
        ),
        CheckConstraint(
            "subtotal = quantity * unit_price",
            name="ck_invoice_subtotal"
        ),
        CheckConstraint(
            "tax_amount >= 0",
            name="ck_invoice_tax_amount"
        ),
        CheckConstraint(
            "total_amount = subtotal + tax_amount",
            name="ck_invoice_total"
        ),
    )
