
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.database.models import GoodsReceipt


class GoodsReceiptRepository:

    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, grn_id: str):
        return self.db.get(GoodsReceipt, grn_id)

    def get_by_purchase_order(self, po_id: str):

        statement = (
            select(GoodsReceipt)
            .where(GoodsReceipt.po_id == po_id)
            .order_by(
                GoodsReceipt.receipt_date,
                GoodsReceipt.grn_id
            )
        )

        return self.db.scalars(statement).all()

    def search(
        self,
        supplier_id: str | None = None,
        receipt_status: str | None = None,
        quality_check: str | None = None,
        limit: int = 100,
    ):

        if not 1 <= limit <= 100:
            raise ValueError("Invalid limit")

        statement = select(GoodsReceipt)

        if supplier_id:
            statement = statement.where(
                GoodsReceipt.supplier_id == supplier_id
            )

        if receipt_status is not None:

            receipt_status = receipt_status.strip().title()

            if receipt_status not in ["Complete", "Partial"]:
                raise ValueError("Invalid receipt status")

            statement = statement.where(
                GoodsReceipt.receipt_status == receipt_status
            )

        if quality_check is not None:

            quality_check = quality_check.strip().title()

            if quality_check not in ["Passed", "Failed"]:
                raise ValueError("Invalid quality check")

            statement = statement.where(
                GoodsReceipt.quality_check == quality_check
            )

        statement = statement.order_by(
            GoodsReceipt.receipt_date.desc(),
            GoodsReceipt.grn_id
        ).limit(limit)

        return self.db.scalars(statement).all()

    def get_accepted_quantity(self, po_id: str):

        statement = select(
            func.coalesce(
                func.sum(GoodsReceipt.received_quantity),
                0
            )
        ).where(
            GoodsReceipt.po_id == po_id,
            GoodsReceipt.quality_check == "Passed"
        )

        return self.db.scalar(statement)

    def count(self):

        return self.db.scalar(
            select(func.count()).select_from(GoodsReceipt)
        )

    @staticmethod
    def to_dict(receipt):

        if receipt is None:
            return None

        return {
            "grn_id": receipt.grn_id,
            "po_id": receipt.po_id,
            "supplier_id": receipt.supplier_id,
            "product_id": receipt.product_id,
            "ordered_quantity": receipt.ordered_quantity,
            "received_quantity": receipt.received_quantity,
            "receipt_date": receipt.receipt_date.isoformat(),
            "receipt_status": receipt.receipt_status,
            "quality_check": receipt.quality_check,
        }
