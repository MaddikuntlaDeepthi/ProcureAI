
import json

from pathlib import Path
from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database.connection import SessionLocal

from app.database.models import Invoice, PurchaseOrder

from app.database.repositories import (
    InvoiceRepository,
    PurchaseOrderRepository,
    GoodsReceiptRepository,
)

from app.services.invoice_matching import match_invoice


BASE_DIR = Path(__file__).resolve().parents[2]

OUTPUT_DIR = BASE_DIR / "data" / "processed"


class DatabaseInvoiceMatchingService:

    def __init__(self, db: Session):

        self.db = db

        self.invoices = InvoiceRepository(db)

        self.orders = PurchaseOrderRepository(db)

        self.receipts = GoodsReceiptRepository(db)

    def match_single_invoice(self, invoice_id: str):

        """Perform three-way matching for one invoice."""

        invoice = self.invoices.get_by_id(invoice_id)

        if invoice is None:

            raise LookupError(
                f"Invoice not found: {invoice_id}"
            )

        purchase_order = self.orders.get_by_id(
            invoice.po_id
        )

        goods_receipts = (
            self.receipts.get_by_purchase_order(
                invoice.po_id
            )
        )

        invoice_data = self.invoices.to_dict(invoice)

        order_data = self.orders.to_dict(
            purchase_order
        )

        receipt_data = [
            self.receipts.to_dict(receipt)
            for receipt in goods_receipts
        ]

        return match_invoice(
            invoice_data,
            order_data,
            receipt_data
        )

    def match_all_invoices(self):

        """Perform batch matching with eager loading."""

        statement = (
            select(Invoice)
            .options(
                selectinload(
                    Invoice.purchase_order
                ).selectinload(
                    PurchaseOrder.goods_receipts
                )
            )
            .order_by(Invoice.invoice_id)
        )

        invoices = self.db.scalars(statement).all()

        results = []

        for invoice in invoices:

            purchase_order = invoice.purchase_order

            goods_receipts = (
                purchase_order.goods_receipts
                if purchase_order is not None
                else []
            )

            goods_receipts = sorted(
                goods_receipts,
                key=lambda receipt: (
                    receipt.receipt_date,
                    receipt.grn_id
                )
            )

            invoice_data = self.invoices.to_dict(
                invoice
            )

            order_data = self.orders.to_dict(
                purchase_order
            )

            receipt_data = [
                self.receipts.to_dict(receipt)
                for receipt in goods_receipts
            ]

            result = match_invoice(
                invoice_data,
                order_data,
                receipt_data
            )

            results.append(result)

        return results

    @staticmethod
    def generate_summary(results):

        counts = Counter(
            result["status"]
            for result in results
        )

        total = len(results)

        matched = counts.get("MATCHED", 0)

        on_hold = counts.get("ON_HOLD", 0)

        mismatch = counts.get("MISMATCH", 0)

        return {
            "total_invoices": total,
            "matched": matched,
            "on_hold": on_hold,
            "mismatch": mismatch,
            "requires_attention": on_hold + mismatch,
            "matched_percentage": round(
                matched / total * 100, 2
            ) if total else 0,
            "attention_percentage": round(
                (on_hold + mismatch) / total * 100, 2
            ) if total else 0,
        }

    @staticmethod
    def save_results(results, summary):

        OUTPUT_DIR.mkdir(
            parents=True,
            exist_ok=True
        )

        results_path = (
            OUTPUT_DIR
            / "database_invoice_matching_results.json"
        )

        summary_path = (
            OUTPUT_DIR
            / "database_invoice_matching_summary.json"
        )

        with results_path.open(
            "w", encoding="utf-8"
        ) as file:

            json.dump(results, file, indent=2)

        with summary_path.open(
            "w", encoding="utf-8"
        ) as file:

            json.dump(summary, file, indent=2)

        return results_path, summary_path


def main():

    print("=" * 65)
    print("PROCUREAI DATABASE INVOICE MATCHING")
    print("=" * 65)

    with SessionLocal() as db:

        service = DatabaseInvoiceMatchingService(db)

        results = service.match_all_invoices()

        summary = service.generate_summary(results)

        for result in results:

            print(
                f'{result["invoice_id"]:12} | '
                f'{result["po_id"]:10} | '
                f'{result["status"]:10} | '
                f'{result["payment_recommendation"]}'
            )

        results_path, summary_path = (
            service.save_results(results, summary)
        )

        print("\n" + "=" * 65)
        print("DATABASE MATCHING SUMMARY")
        print("=" * 65)

        print(json.dumps(summary, indent=2))

        print("\nResults saved:", results_path)

        print("Summary saved:", summary_path)

        print("\nDATABASE MATCHING COMPLETED")


if __name__ == "__main__":

    main()
