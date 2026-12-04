
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.database.models import Invoice


class InvoiceRepository:

    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, invoice_id: str):
        return self.db.get(Invoice, invoice_id)

    def get_by_purchase_order(self, po_id: str):

        statement = (
            select(Invoice)
            .where(Invoice.po_id == po_id)
            .order_by(
                Invoice.invoice_date,
                Invoice.invoice_id
            )
        )

        return self.db.scalars(statement).all()

    def search(
        self,
        supplier_id: str | None = None,
        product_id: str | None = None,
        payment_status: str | None = None,
        limit: int = 100,
    ):

        if not 1 <= limit <= 100:
            raise ValueError("Invalid limit")

        statement = select(Invoice)

        if supplier_id:
            statement = statement.where(
                Invoice.supplier_id == supplier_id
            )

        if product_id:
            statement = statement.where(
                Invoice.product_id == product_id
            )

        if payment_status is not None:

            statement = statement.where(
                func.lower(Invoice.payment_status)
                == payment_status.strip().lower()
            )

        statement = statement.order_by(
            Invoice.invoice_date.desc(),
            Invoice.invoice_id
        ).limit(limit)

        return self.db.scalars(statement).all()

    def get_all(self, limit: int = 100):
        return self.search(limit=limit)

    def get_pending_invoices(self, limit: int = 100):

        return self.search(
            payment_status="Pending",
            limit=limit
        )

    def count(self):

        return self.db.scalar(
            select(func.count()).select_from(Invoice)
        )

    @staticmethod
    def to_dict(invoice):

        if invoice is None:
            return None

        return {
            "invoice_id": invoice.invoice_id,
            "po_id": invoice.po_id,
            "supplier_id": invoice.supplier_id,
            "product_id": invoice.product_id,
            "invoice_date": invoice.invoice_date.isoformat(),
            "quantity": invoice.quantity,
            "unit_price": str(invoice.unit_price),
            "subtotal": str(invoice.subtotal),
            "tax_amount": str(invoice.tax_amount),
            "total_amount": str(invoice.total_amount),
            "currency": invoice.currency,
            "payment_status": invoice.payment_status,
        }
