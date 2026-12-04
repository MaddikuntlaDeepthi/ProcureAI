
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


class PurchaseOrder(Base):

    __tablename__ = "purchase_orders"

    po_id: Mapped[str] = mapped_column(
        String(20), primary_key=True
    )

    quotation_id: Mapped[str] = mapped_column(
        ForeignKey("quotations.quotation_id"),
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

    quantity: Mapped[int] = mapped_column(Integer)

    unit_price: Mapped[Decimal] = mapped_column(Numeric(15, 2))

    subtotal: Mapped[Decimal] = mapped_column(Numeric(15, 2))

    tax_rate: Mapped[Decimal] = mapped_column(Numeric(5, 4))

    tax_amount: Mapped[Decimal] = mapped_column(Numeric(15, 2))

    total_amount: Mapped[Decimal] = mapped_column(Numeric(15, 2))

    currency: Mapped[str] = mapped_column(
        String(3), default="INR"
    )

    order_date: Mapped[date] = mapped_column(
        Date, index=True
    )

    delivery_days: Mapped[int] = mapped_column(Integer)

    status: Mapped[str] = mapped_column(
        String(30), index=True
    )

    quotation = relationship(
        "Quotation", back_populates="purchase_orders"
    )

    supplier = relationship(
        "Supplier", back_populates="purchase_orders"
    )

    product = relationship(
        "Product", back_populates="purchase_orders"
    )

    goods_receipts = relationship(
        "GoodsReceipt", back_populates="purchase_order"
    )

    invoices = relationship(
        "Invoice", back_populates="purchase_order"
    )

    __table_args__ = (
        CheckConstraint(
            "quantity > 0",
            name="ck_po_quantity"
        ),
        CheckConstraint(
            "unit_price > 0",
            name="ck_po_unit_price"
        ),
        CheckConstraint(
            "tax_rate BETWEEN 0 AND 1",
            name="ck_po_tax_rate"
        ),
        CheckConstraint(
            "subtotal = quantity * unit_price",
            name="ck_po_subtotal"
        ),
        CheckConstraint(
            "tax_amount = ROUND(subtotal * tax_rate, 2)",
            name="ck_po_tax_amount"
        ),
        CheckConstraint(
            "total_amount = subtotal + tax_amount",
            name="ck_po_total"
        ),
        CheckConstraint(
            "delivery_days >= 0",
            name="ck_po_delivery_days"
        ),
        CheckConstraint(
            "status IN ('Pending', 'Approved', 'Shipped', 'Delivered')",
            name="ck_po_status"
        ),
    )
