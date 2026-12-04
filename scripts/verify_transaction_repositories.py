
import json

from app.database.connection import SessionLocal

from app.database.repositories import (
    PurchaseOrderRepository,
    GoodsReceiptRepository,
    InvoiceRepository,
    PerformanceRepository,
)


def display(title, data):

    print("\n" + "=" * 65)
    print(title)
    print("=" * 65)

    print(json.dumps(data, indent=2))


def main():

    with SessionLocal() as db:

        orders = PurchaseOrderRepository(db)
        receipts = GoodsReceiptRepository(db)
        invoices = InvoiceRepository(db)
        performance = PerformanceRepository(db)

        print("=" * 65)
        print("TRANSACTION REPOSITORY VERIFICATION")
        print("=" * 65)

        print("Purchase orders:", orders.count())
        print("Goods receipts:", receipts.count())
        print("Invoices:", invoices.count())
        print("Performance records:", performance.count())

        display(
            "PURCHASE ORDER PO0001",
            orders.to_dict(
                orders.get_by_id("PO0001")
            )
        )

        display(
            "GOODS RECEIPT GRN0001",
            receipts.to_dict(
                receipts.get_by_id("GRN0001")
            )
        )

        display(
            "INVOICE INV0001",
            invoices.to_dict(
                invoices.get_by_id("INV0001")
            )
        )

        display(
            "RECEIPTS FOR PO0002",
            [
                receipts.to_dict(record)
                for record in receipts.get_by_purchase_order(
                    "PO0002"
                )
            ]
        )

        print(
            "\nAccepted quantity for PO0002:",
            receipts.get_accepted_quantity("PO0002")
        )

        print(
            "Pending invoices:",
            len(invoices.get_pending_invoices())
        )

        display(
            "LATEST PERFORMANCE FOR SUP001",
            performance.to_dict(
                performance.get_latest("SUP001")
            )
        )

        display(
            "SUP001 HISTORICAL PERFORMANCE SUMMARY",
            performance.get_summary("SUP001")
        )

        # Automated verification

        assert orders.count() == 50

        assert receipts.count() == 18

        assert invoices.count() == 39

        assert performance.count() == 100

        assert orders.get_by_id("PO0001") is not None

        assert receipts.get_by_id("GRN0001") is not None

        assert invoices.get_by_id("INV0001") is not None

        assert len(
            performance.get_by_supplier("SUP001")
        ) == 10

        assert len(
            invoices.get_pending_invoices()
        ) == 39

        assert receipts.get_accepted_quantity(
            "PO0002"
        ) == 71

        assert performance.get_latest(
            "SUP001"
        ).month == "2026-10"

        assert performance.get_summary(
            "SUP001"
        )["months_analyzed"] == 10

        assert orders.get_by_id("INVALID_ID") is None

        assert receipts.get_accepted_quantity(
            "INVALID_ID"
        ) == 0

        assert performance.get_summary(
            "INVALID_ID"
        ) is None

        print("\n" + "=" * 65)
        print("ALL 15 ASSERTIONS PASSED")
        print("TRANSACTION REPOSITORIES VERIFIED")
        print("=" * 65)


if __name__ == "__main__":
    main()
