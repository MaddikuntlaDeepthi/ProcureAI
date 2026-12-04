
from decimal import Decimal

from sqlalchemy import (
    String,
    Integer,
    Numeric,
    CheckConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base


class Product(Base):

    __tablename__ = "products"

    product_id: Mapped[str] = mapped_column(
        String(20), primary_key=True
    )

    product_name: Mapped[str] = mapped_column(
        String(255), index=True
    )

    category: Mapped[str] = mapped_column(
        String(100), index=True
    )

    reference_price: Mapped[Decimal] = mapped_column(
        Numeric(15, 2)
    )

    currency: Mapped[str] = mapped_column(
        String(3), default="INR"
    )

    stock_quantity: Mapped[int] = mapped_column(Integer)

    quotations = relationship(
        "Quotation", back_populates="product"
    )

    purchase_orders = relationship(
        "PurchaseOrder", back_populates="product"
    )

    goods_receipts = relationship(
        "GoodsReceipt", back_populates="product"
    )

    invoices = relationship(
        "Invoice", back_populates="product"
    )

    __table_args__ = (
        CheckConstraint(
            "reference_price > 0",
            name="ck_product_reference_price"
        ),
        CheckConstraint(
            "stock_quantity >= 0",
            name="ck_product_stock_quantity"
        ),
    )
