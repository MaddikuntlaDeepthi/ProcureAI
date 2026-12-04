from decimal import Decimal, ROUND_HALF_UP
from scripts.validate_data import load_csv


# Convert financial values to Decimal
def money(value):

    return Decimal(str(value)).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )


# Validate purchase orders
def validate_purchase_orders(purchase_orders, quotations):

    errors = []

    quotation_lookup = {
        q["quotation_id"]: q
        for q in quotations
    }

    for po in purchase_orders:

        po_id = po["po_id"]

        quotation = quotation_lookup.get(
            po["quotation_id"]
        )

        if quotation is None:
            errors.append(f"{po_id}: Quotation not found")
            continue

        quantity = int(po["quantity"])
        unit_price = money(po["unit_price"])

        if quantity <= 0:
            errors.append(f"{po_id}: Invalid quantity")

        if unit_price <= 0:
            errors.append(f"{po_id}: Invalid unit price")

        if quantity > int(quotation["available_quantity"]):
            errors.append(
                f"{po_id}: Insufficient supplier quantity"
            )

        if po["supplier_id"] != quotation["supplier_id"]:
            errors.append(
                f"{po_id}: Supplier mismatch"
            )

        if po["product_id"] != quotation["product_id"]:
            errors.append(
                f"{po_id}: Product mismatch"
            )

        if unit_price != money(quotation["unit_price"]):
            errors.append(
                f"{po_id}: Quotation price mismatch"
            )

        expected_subtotal = money(
            quantity * unit_price
        )

        expected_tax = money(
            expected_subtotal * Decimal(po["tax_rate"])
        )

        expected_total = money(
            expected_subtotal + expected_tax
        )

        if expected_subtotal != money(po["subtotal"]):
            errors.append(
                f"{po_id}: Incorrect subtotal"
            )

        if expected_tax != money(po["tax_amount"]):
            errors.append(
                f"{po_id}: Incorrect tax amount"
            )

        if expected_total != money(po["total_amount"]):
            errors.append(
                f"{po_id}: Incorrect total amount"
            )

    return errors


# Validate goods receipts
def validate_goods_receipts(receipts, purchase_orders):

    errors = []

    po_lookup = {
        po["po_id"]: po
        for po in purchase_orders
    }

    for receipt in receipts:

        grn_id = receipt["grn_id"]

        po = po_lookup.get(receipt["po_id"])

        if po is None:
            errors.append(f"{grn_id}: PO not found")
            continue

        received = int(receipt["received_quantity"])
        ordered = int(po["quantity"])

        if received <= 0:
            errors.append(
                f"{grn_id}: Invalid received quantity"
            )

        if received > ordered:
            errors.append(
                f"{grn_id}: Excess received quantity"
            )

        if int(receipt["ordered_quantity"]) != ordered:
            errors.append(
                f"{grn_id}: Ordered quantity mismatch"
            )

        if receipt["supplier_id"] != po["supplier_id"]:
            errors.append(
                f"{grn_id}: Supplier mismatch"
            )

        if receipt["product_id"] != po["product_id"]:
            errors.append(
                f"{grn_id}: Product mismatch"
            )

        expected_status = (
            "Complete"
            if received == ordered
            else "Partial"
        )

        if receipt["receipt_status"] != expected_status:
            errors.append(
                f"{grn_id}: Incorrect receipt status"
            )

    return errors


# Validate invoice calculations
def validate_invoices(invoices, purchase_orders):

    errors = []

    po_lookup = {
        po["po_id"]: po
        for po in purchase_orders
    }

    for invoice in invoices:

        invoice_id = invoice["invoice_id"]

        po = po_lookup.get(invoice["po_id"])

        if po is None:
            errors.append(
                f"{invoice_id}: PO not found"
            )
            continue

        quantity = int(invoice["quantity"])
        unit_price = money(invoice["unit_price"])

        if quantity <= 0 or unit_price <= 0:
            errors.append(
                f"{invoice_id}: Invalid quantity or price"
            )

        if invoice["supplier_id"] != po["supplier_id"]:
            errors.append(
                f"{invoice_id}: Supplier mismatch"
            )

        if invoice["product_id"] != po["product_id"]:
            errors.append(
                f"{invoice_id}: Product mismatch"
            )

        expected_subtotal = money(
            quantity * unit_price
        )

        expected_tax = money(
            expected_subtotal * Decimal(po["tax_rate"])
        )

        expected_total = money(
            expected_subtotal + expected_tax
        )

        if expected_subtotal != money(invoice["subtotal"]):
            errors.append(
                f"{invoice_id}: Incorrect subtotal"
            )

        if expected_tax != money(invoice["tax_amount"]):
            errors.append(
                f"{invoice_id}: Incorrect tax"
            )

        if expected_total != money(invoice["total_amount"]):
            errors.append(
                f"{invoice_id}: Incorrect total"
            )

    return errors


# Validate supplier performance
def validate_supplier_performance(records):

    errors = []

    for record in records:

        record_id = record["performance_id"]

        total = int(record["total_orders"])
        on_time = int(record["on_time_deliveries"])
        late = int(record["late_deliveries"])

        units = int(record["units_received"])
        defects = int(record["defective_units"])

        if total <= 0 or on_time < 0 or late < 0:
            errors.append(
                f"{record_id}: Invalid order counts"
            )

        if on_time + late != total:
            errors.append(
                f"{record_id}: Delivery count mismatch"
            )

        if units <= 0 or not 0 <= defects <= units:
            errors.append(
                f"{record_id}: Invalid unit counts"
            )

        score_fields = [
            "on_time_delivery_rate",
            "quality_acceptance_rate",
            "compliance_score",
            "performance_score"
        ]

        for field in score_fields:

            value = float(record[field])

            if not 0 <= value <= 100:
                errors.append(
                    f"{record_id}: Invalid {field}"
                )

    return errors


# Main execution
if __name__ == "__main__":

    print("=" * 50)
    print("PROCUREAI - BUSINESS RULE VALIDATION")
    print("=" * 50)

    quotations = load_csv("quotations.csv")

    purchase_orders = load_csv(
        "purchase_orders.csv"
    )

    goods_receipts = load_csv(
        "goods_receipts.csv"
    )

    invoices = load_csv("invoices.csv")

    performance = load_csv(
        "supplier_performance.csv"
    )

    results = {

        "Purchase Order Validation":
            validate_purchase_orders(
                purchase_orders,
                quotations
            ),

        "Goods Receipt Validation":
            validate_goods_receipts(
                goods_receipts,
                purchase_orders
            ),

        "Invoice Calculation Validation":
            validate_invoices(
                invoices,
                purchase_orders
            ),

        "Supplier Performance Validation":
            validate_supplier_performance(
                performance
            )
    }

    all_errors = []

    for name, errors in results.items():

        status = "FAILED" if errors else "PASSED"

        print(f"{name}: {status}")

        all_errors.extend(errors)

    print("\n" + "=" * 50)
    print("BUSINESS VALIDATION SUMMARY")
    print("=" * 50)

    print(f"Total errors: {len(all_errors)}")

    if all_errors:

        for error in all_errors:
            print(error)

        print("\nBUSINESS VALIDATION FAILED!")

    else:

        print("\nALL BUSINESS RULE CHECKS PASSED!")

    raise SystemExit(1 if all_errors else 0)