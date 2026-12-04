
from sqlalchemy import (
    String,
    Integer,
    Boolean,
    CheckConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base


class Supplier(Base):

    __tablename__ = "suppliers"

    supplier_id: Mapped[str] = mapped_column(
        String(20), primary_key=True
    )

    supplier_name: Mapped[str] = mapped_column(
        String(255), nullable=False
    )

    city: Mapped[str] = mapped_column(String(100))

    email: Mapped[str] = mapped_column(
        String(255), unique=True
    )

    quality_score: Mapped[int] = mapped_column(Integer)

    delivery_score: Mapped[int] = mapped_column(Integer)

    risk_level: Mapped[str] = mapped_column(
        String(20), index=True
    )

    verified: Mapped[bool] = mapped_column(
        Boolean, default=False
    )

    payment_terms_days: Mapped[int] = mapped_column(Integer)

    quotations = relationship(
        "Quotation", back_populates="supplier"
    )

    purchase_orders = relationship(
        "PurchaseOrder", back_populates="supplier"
    )

    goods_receipts = relationship(
        "GoodsReceipt", back_populates="supplier"
    )

    invoices = relationship(
        "Invoice", back_populates="supplier"
    )

    performance_records = relationship(
        "SupplierPerformance", back_populates="supplier"
    )

    __table_args__ = (
        CheckConstraint(
            "quality_score BETWEEN 0 AND 100",
            name="ck_supplier_quality_score"
        ),
        CheckConstraint(
            "delivery_score BETWEEN 0 AND 100",
            name="ck_supplier_delivery_score"
        ),
        CheckConstraint(
            "risk_level IN ('Low', 'Medium', 'High')",
            name="ck_supplier_risk_level"
        ),
        CheckConstraint(
            "payment_terms_days >= 0",
            name="ck_supplier_payment_terms"
        ),
    )
