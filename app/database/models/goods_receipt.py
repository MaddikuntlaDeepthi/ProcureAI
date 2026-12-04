
from datetime import date

from sqlalchemy import (
    String,
    Integer,
    Date,
    ForeignKey,
    CheckConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base


class GoodsReceipt(Base):

    __tablename__ = "goods_receipts"

    grn_id: Mapped[str] = mapped_column(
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

    ordered_quantity: Mapped[int] = mapped_column(Integer)

    received_quantity: Mapped[int] = mapped_column(Integer)

    receipt_date: Mapped[date] = mapped_column(Date)

    receipt_status: Mapped[str] = mapped_column(String(20))

    quality_check: Mapped[str] = mapped_column(String(20))

    purchase_order = relationship(
        "PurchaseOrder", back_populates="goods_receipts"
    )

    supplier = relationship(
        "Supplier", back_populates="goods_receipts"
    )

    product = relationship(
        "Product", back_populates="goods_receipts"
    )

    __table_args__ = (
        CheckConstraint(
            "ordered_quantity > 0",
            name="ck_grn_ordered_quantity"
        ),
        CheckConstraint(
            "received_quantity > 0",
            name="ck_grn_received_quantity"
        ),
        CheckConstraint(
            "received_quantity <= ordered_quantity",
            name="ck_grn_quantity_limit"
        ),
        CheckConstraint(
            "receipt_status IN ('Complete', 'Partial')",
            name="ck_grn_receipt_status"
        ),
        CheckConstraint(
            "quality_check IN ('Passed', 'Failed')",
            name="ck_grn_quality_check"
        ),
        CheckConstraint(
            """
            (receipt_status = 'Complete'
             AND received_quantity = ordered_quantity)
            OR
            (receipt_status = 'Partial'
             AND received_quantity < ordered_quantity)
            """,
            name="ck_grn_status_consistency"
        ),
    )
