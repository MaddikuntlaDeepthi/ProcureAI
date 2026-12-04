import csv
import json

from pathlib import Path
from decimal import Decimal, ROUND_HALF_UP
from collections import Counter


# ==================================================
# CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parents[2]

DATA_DIR = BASE_DIR / "data" / "synthetic"


# ==================================================
# UTILITY FUNCTIONS
# ==================================================

def money(value):

    return Decimal(str(value)).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )


def load_csv(filename):

    filepath = DATA_DIR / filename

    with open(
        filepath,
        "r",
        encoding="utf-8",
        newline=""
    ) as file:

        return list(csv.DictReader(file))


# ==================================================
# THREE-WAY MATCHING ENGINE
# ==================================================

def match_invoice(invoice, purchase_order, receipts):

    mismatches = []
    hold_reasons = []

    invoice_id = invoice["invoice_id"]

    result = {
        "invoice_id": invoice_id,
        "po_id": invoice["po_id"],
        "supplier_id": invoice["supplier_id"],
        "currency": invoice["currency"],
        "status": None,
        "mismatches": mismatches,
        "hold_reasons": hold_reasons,
        "invoice_amount": str(
            money(invoice["total_amount"])
        ),
        "payment_recommendation": None
    }

    # ----------------------------------------------
    # 1. Purchase order verification
    # ----------------------------------------------

    if purchase_order is None:

        mismatches.append(
            "Purchase order not found"
        )

        result["status"] = "MISMATCH"

        result["payment_recommendation"] = (
            "DO_NOT_PAY"
        )

        return result

    # ----------------------------------------------
    # 2. Supplier verification
    # ----------------------------------------------

    if (
        invoice["supplier_id"]
        != purchase_order["supplier_id"]
    ):

        mismatches.append(
            "Supplier ID mismatch"
        )

    # ----------------------------------------------
    # 3. Product verification
    # ----------------------------------------------

    if (
        invoice["product_id"]
        != purchase_order["product_id"]
    ):

        mismatches.append(
            "Product ID mismatch"
        )

    # ----------------------------------------------
    # 4. Currency verification
    # ----------------------------------------------

    if (
        invoice["currency"]
        != purchase_order["currency"]
    ):

        mismatches.append(
            "Currency mismatch"
        )

    # ----------------------------------------------
    # 5. Quantity and price verification
    # ----------------------------------------------

    invoice_quantity = int(
        invoice["quantity"]
    )

    ordered_quantity = int(
        purchase_order["quantity"]
    )

    invoice_price = money(
        invoice["unit_price"]
    )

    ordered_price = money(
        purchase_order["unit_price"]
    )

    if invoice_quantity <= 0:

        mismatches.append(
            "Invalid invoice quantity"
        )

    if invoice_price <= 0:

        mismatches.append(
            "Invalid invoice unit price"
        )

    if invoice_quantity > ordered_quantity:

        mismatches.append(
            f"Invoice quantity exceeds PO quantity: "
            f"{invoice_quantity} vs {ordered_quantity}"
        )

    if invoice_price != ordered_price:

        mismatches.append(
            f"Unit price mismatch: "
            f"Invoice={invoice_price}, "
            f"PO={ordered_price}"
        )

    # ----------------------------------------------
    # 6. Purchase order status verification
    # ----------------------------------------------

    if purchase_order["status"] not in [
        "Approved",
        "Shipped",
        "Delivered"
    ]:

        mismatches.append(
            "Purchase order is not approved"
        )

    # ----------------------------------------------
    # 7. Goods receipt verification
    # ----------------------------------------------

    received_quantity = 0

    if not receipts:

        hold_reasons.append(
            "Goods receipt not available"
        )

    else:

        for receipt in receipts:

            if (
                receipt["po_id"]
                != purchase_order["po_id"]
                or receipt["supplier_id"]
                != purchase_order["supplier_id"]
                or receipt["product_id"]
                != purchase_order["product_id"]
            ):

                mismatches.append(
                    "Goods receipt reference mismatch"
                )

                continue

            quantity = int(
                receipt["received_quantity"]
            )

            if quantity <= 0:

                mismatches.append(
                    "Invalid received quantity"
                )

                continue

            if receipt["quality_check"] != "Passed":

                mismatches.append(
                    f"Quality inspection failed: "
                    f"{receipt['grn_id']}"
                )

            else:

                received_quantity += quantity

        if received_quantity > ordered_quantity:

            mismatches.append(
                "Received quantity exceeds PO quantity"
            )

        if received_quantity < invoice_quantity:

            hold_reasons.append(
                f"Insufficient accepted goods: "
                f"Received={received_quantity}, "
                f"Invoiced={invoice_quantity}"
            )

    # ----------------------------------------------
    # 8. Financial calculation verification
    # ----------------------------------------------

    expected_subtotal = money(
        invoice_quantity * invoice_price
    )

    tax_rate = Decimal(
        purchase_order["tax_rate"]
    )

    expected_tax = money(
        expected_subtotal * tax_rate
    )

    expected_total = money(
        expected_subtotal + expected_tax
    )

    if expected_subtotal != money(
        invoice["subtotal"]
    ):

        mismatches.append(
            "Incorrect invoice subtotal"
        )

    if expected_tax != money(
        invoice["tax_amount"]
    ):

        mismatches.append(
            "Incorrect invoice tax amount"
        )

    if expected_total != money(
        invoice["total_amount"]
    ):

        mismatches.append(
            "Incorrect invoice total"
        )

    # ----------------------------------------------
    # 9. Final decision
    # ----------------------------------------------

    if mismatches:

        result["status"] = "MISMATCH"

        result["payment_recommendation"] = (
            "DO_NOT_PAY"
        )

    elif hold_reasons:

        result["status"] = "ON_HOLD"

        result["payment_recommendation"] = (
            "WAIT_FOR_DELIVERY"
        )

    else:

        result["status"] = "MATCHED"

        result["payment_recommendation"] = (
            "READY_FOR_HUMAN_APPROVAL"
        )

    result["ordered_quantity"] = ordered_quantity

    result["received_quantity"] = received_quantity

    result["invoice_quantity"] = invoice_quantity

    result["ordered_unit_price"] = str(
        ordered_price
    )

    result["invoice_unit_price"] = str(
        invoice_price
    )

    return result


# ==================================================
# PROCESS ALL INVOICES
# ==================================================

def process_all_invoices():

    invoices = load_csv("invoices.csv")

    purchase_orders = load_csv(
        "purchase_orders.csv"
    )

    goods_receipts = load_csv(
        "goods_receipts.csv"
    )

    po_lookup = {

        po["po_id"]: po

        for po in purchase_orders
    }

    receipt_lookup = {}

    for receipt in goods_receipts:

        po_id = receipt["po_id"]

        receipt_lookup.setdefault(
            po_id, []
        ).append(receipt)

    results = []

    for invoice in invoices:

        # Remove evaluation labels to avoid leakage
        clean_invoice = {

            key: value

            for key, value in invoice.items()

            if key != "ground_truth_scenario"
        }

        purchase_order = po_lookup.get(
            invoice["po_id"]
        )

        receipts = receipt_lookup.get(
            invoice["po_id"], []
        )

        result = match_invoice(
            clean_invoice,
            purchase_order,
            receipts
        )

        results.append(result)

    return results


# ==================================================
# MAIN EXECUTION
# ==================================================

if __name__ == "__main__":

    print("=" * 60)

    print(
        "PROCUREAI - THREE-WAY INVOICE MATCHING ENGINE"
    )

    print("=" * 60)

    results = process_all_invoices()

    for result in results:

        print(
            f"\nInvoice: {result['invoice_id']}"
        )

        print(
            f"Purchase Order: {result['po_id']}"
        )

        print(
            f"Status: {result['status']}"
        )

        print(
            f"Recommendation: "
            f"{result['payment_recommendation']}"
        )

        for reason in result["mismatches"]:

            print(f"Mismatch: {reason}")

        for reason in result["hold_reasons"]:

            print(f"Hold Reason: {reason}")

    summary = Counter(
        result["status"]
        for result in results
    )

    print("\n" + "=" * 60)

    print("INVOICE MATCHING SUMMARY")

    print("=" * 60)

    print(f"Total Invoices: {len(results)}")

    print(
        f"Matched: {summary['MATCHED']}"
    )

    print(
        f"On Hold: {summary['ON_HOLD']}"
    )

    print(
        f"Mismatched: {summary['MISMATCH']}"
    )

    # Save structured results
    output_dir = BASE_DIR / "data" / "processed"

    output_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    output_file = (
        output_dir
        / "invoice_matching_results.json"
    )

    with open(
        output_file,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            results,
            file,
            indent=4
        )

    print(f"\nResults saved to: {output_file}")

    print("\nInvoice matching completed!")