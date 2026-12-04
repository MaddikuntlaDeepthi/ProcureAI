
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.database.models import PurchaseOrder


class PurchaseOrderRepository:

    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, po_id: str):
        return self.db.get(PurchaseOrder, po_id)

    def search(
        self,
        supplier_id: str | None = None,
        product_id: str | None = None,
        status: str | None = None,
        limit: int = 100,
    ):

        if not 1 <= limit <= 100:
            raise ValueError("Invalid limit")

        statement = select(PurchaseOrder)

        if supplier_id:
            statement = statement.where(
                PurchaseOrder.supplier_id == supplier_id
            )

        if product_id:
            statement = statement.where(
                PurchaseOrder.product_id == product_id
            )

        if status is not None:

            status = status.strip().title()

            allowed = [
                "Pending",
                "Approved",
                "Shipped",
                "Delivered",
            ]

            if status not in allowed:
                raise ValueError("Invalid purchase order status")

            statement = statement.where(
                PurchaseOrder.status == status
            )

        statement = statement.order_by(
            PurchaseOrder.order_date.desc(),
            PurchaseOrder.po_id
        ).limit(limit)

        return self.db.scalars(statement).all()

    def get_all(self, limit: int = 100):
        return self.search(limit=limit)

    def count(self):

        return self.db.scalar(
            select(func.count()).select_from(PurchaseOrder)
        )

    @staticmethod
    def to_dict(order):

        if order is None:
            return None

        return {
            "po_id": order.po_id,
            "quotation_id": order.quotation_id,
            "supplier_id": order.supplier_id,
            "product_id": order.product_id,
            "quantity": order.quantity,
            "unit_price": str(order.unit_price),
            "subtotal": str(order.subtotal),
            "tax_rate": str(order.tax_rate),
            "tax_amount": str(order.tax_amount),
            "total_amount": str(order.total_amount),
            "currency": order.currency,
            "order_date": order.order_date.isoformat(),
            "delivery_days": order.delivery_days,
            "status": order.status,
        }
