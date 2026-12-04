import csv
import json
import re

from pathlib import Path
from decimal import Decimal


# ==================================================
# CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parents[1]

DATA_DIR = BASE_DIR / "data" / "synthetic"

OUTPUT_DIR = BASE_DIR / "data" / "processed"

EXTRACTED_FILE = (
    OUTPUT_DIR / "extracted_documents.json"
)


# ==================================================
# UTILITY FUNCTIONS
# ==================================================

def load_csv(filename):

    with open(
        DATA_DIR / filename,
        "r",
        encoding="utf-8",
        newline=""
    ) as file:

        return list(csv.DictReader(file))


def load_extracted_documents():

    with open(
        EXTRACTED_FILE,
        "r",
        encoding="utf-8"
    ) as file:

        return json.load(file)


def normalize_text(text):

    return re.sub(
        r"\s+",
        " ",
        str(text)
    ).strip()


def format_money(value):

    return f"INR {Decimal(str(value)):,.2f}"


# ==================================================
# VALIDATE DOCUMENT FIELDS
# ==================================================

def validate_fields(document, expected_fields):

    errors = []

    text = normalize_text(
        document["full_text"]
    )

    document_id = document["document_id"]

    for label, value in expected_fields.items():

        expected_text = normalize_text(
            f"{label} {value}"
        )

        pattern = (
            r"(?<!\w)"
            + re.escape(expected_text)
            + r"(?![\w.,])"
        )

        if not re.search(pattern, text):

            errors.append(
                f"{document_id}: Missing or incorrect "
                f"field - {label}: {value}"
            )

    return errors


# ==================================================
# VALIDATE QUOTATIONS
# ==================================================

def validate_quotations(documents):

    errors = []

    quotations = load_csv("quotations.csv")

    for quotation in quotations:

        document_id = quotation["quotation_id"]

        document = documents.get(
            ("supplier_quotation", document_id)
        )

        if document is None:

            errors.append(
                f"{document_id}: PDF extraction missing"
            )

            continue

        expected_fields = {

            "Quotation ID":
                quotation["quotation_id"],

            "Supplier ID":
                quotation["supplier_id"],

            "Product ID":
                quotation["product_id"],

            "Unit Price":
                format_money(quotation["unit_price"]),

            "Available Quantity":
                quotation["available_quantity"],

            "Delivery Period":
                f"{quotation['delivery_days']} days"
        }

        errors.extend(
            validate_fields(
                document,
                expected_fields
            )
        )

    return errors


# ==================================================
# VALIDATE PURCHASE ORDERS
# ==================================================

def validate_purchase_orders(documents):

    errors = []

    purchase_orders = load_csv(
        "purchase_orders.csv"
    )

    for po in purchase_orders:

        document_id = po["po_id"]

        document = documents.get(
            ("purchase_order", document_id)
        )

        if document is None:

            errors.append(
                f"{document_id}: PDF extraction missing"
            )

            continue

        expected_fields = {

            "Purchase Order ID":
                po["po_id"],

            "Quotation Reference":
                po["quotation_id"],

            "Supplier ID":
                po["supplier_id"],

            "Product ID":
                po["product_id"],

            "Ordered Quantity":
                po["quantity"],

            "Unit Price":
                format_money(po["unit_price"]),

            "Subtotal":
                format_money(po["subtotal"]),

            "Tax Amount":
                format_money(po["tax_amount"]),

            "Total Amount":
                format_money(po["total_amount"])
        }

        errors.extend(
            validate_fields(
                document,
                expected_fields
            )
        )

    return errors


# ==================================================
# VALIDATE INVOICES
# ==================================================

def validate_invoices(documents):

    errors = []

    invoices = load_csv("invoices.csv")

    for invoice in invoices:

        document_id = invoice["invoice_id"]

        document = documents.get(
            ("supplier_invoice", document_id)
        )

        if document is None:

            errors.append(
                f"{document_id}: PDF extraction missing"
            )

            continue

        expected_fields = {

            "Invoice ID":
                invoice["invoice_id"],

            "Purchase Order Reference":
                invoice["po_id"],

            "Supplier ID":
                invoice["supplier_id"],

            "Product ID":
                invoice["product_id"],

            "Billed Quantity":
                invoice["quantity"],

            "Unit Price":
                format_money(invoice["unit_price"]),

            "Subtotal":
                format_money(invoice["subtotal"]),

            "Tax Amount":
                format_money(invoice["tax_amount"]),

            "Total Invoice Amount":
                format_money(invoice["total_amount"])
        }

        errors.extend(
            validate_fields(
                document,
                expected_fields
            )
        )

        # Ensure evaluation labels are not exposed
        if "ground_truth_scenario" in (
            document["full_text"].lower()
        ):

            errors.append(
                f"{document_id}: Evaluation label leakage"
            )

    return errors


# ==================================================
# VALIDATE GOODS RECEIPTS
# ==================================================

def validate_goods_receipts(documents):

    errors = []

    receipts = load_csv("goods_receipts.csv")

    for receipt in receipts:

        document_id = receipt["grn_id"]

        document = documents.get(
            ("goods_receipt", document_id)
        )

        if document is None:

            errors.append(
                f"{document_id}: PDF extraction missing"
            )

            continue

        expected_fields = {

            "Goods Receipt ID":
                receipt["grn_id"],

            "Purchase Order Reference":
                receipt["po_id"],

            "Supplier ID":
                receipt["supplier_id"],

            "Product ID":
                receipt["product_id"],

            "Ordered Quantity":
                receipt["ordered_quantity"],

            "Received Quantity":
                receipt["received_quantity"],

            "Quality Inspection":
                receipt["quality_check"]
        }

        errors.extend(
            validate_fields(
                document,
                expected_fields
            )
        )

    return errors


# ==================================================
# VALIDATE PROCUREMENT POLICIES
# ==================================================

def validate_policies(documents):

    errors = []

    expected_policies = {

        "supplier_eligibility_policy": "POL001",

        "purchase_approval_policy": "POL002",

        "invoice_validation_policy": "POL003",

        "quotation_evaluation_policy": "POL004",

        "responsible_ai_policy": "POL005"
    }

    for document_id, policy_id in (
        expected_policies.items()
    ):

        document = documents.get(
            ("procurement_policy", document_id)
        )

        if document is None:

            errors.append(
                f"{document_id}: Policy missing"
            )

            continue

        if policy_id not in document["full_text"]:

            errors.append(
                f"{document_id}: Policy ID missing"
            )

        if document["word_count"] < 50:

            errors.append(
                f"{document_id}: Insufficient policy text"
            )

    return errors


# ==================================================
# VALIDATE DOCUMENT METADATA
# ==================================================

def validate_metadata(documents):

    errors = []

    seen = set()

    for document in documents:

        document_id = document["document_id"]

        key = (
            document["document_type"],
            document_id
        )

        if key in seen:

            errors.append(
                f"{document_id}: Duplicate document"
            )

        seen.add(key)

        if not document["full_text"].strip():

            errors.append(
                f"{document_id}: Empty document text"
            )

        if document["page_count"] <= 0:

            errors.append(
                f"{document_id}: Invalid page count"
            )

        if document["page_count"] != len(
            document["pages"]
        ):

            errors.append(
                f"{document_id}: Page count mismatch"
            )

        if not document["source"]:

            errors.append(
                f"{document_id}: Missing source path"
            )

        if document["requires_ocr"]:

            errors.append(
                f"{document_id}: OCR required"
            )

    return errors


# ==================================================
# MAIN EXECUTION
# ==================================================

if __name__ == "__main__":

    print("=" * 60)

    print("PROCUREAI - DOCUMENT VALIDATION ENGINE")

    print("=" * 60)

    extracted_documents = load_extracted_documents()

    documents = {

        (
            document["document_type"],
            document["document_id"]
        ): document

        for document in extracted_documents
    }

    results = {

        "Quotation Validation":
            validate_quotations(documents),

        "Purchase Order Validation":
            validate_purchase_orders(documents),

        "Invoice Validation":
            validate_invoices(documents),

        "Goods Receipt Validation":
            validate_goods_receipts(documents),

        "Procurement Policy Validation":
            validate_policies(documents),

        "Metadata Validation":
            validate_metadata(extracted_documents)
    }

    all_errors = []

    for category, errors in results.items():

        status = "FAILED" if errors else "PASSED"

        print(f"{category}: {status}")

        all_errors.extend(errors)

    print("\n" + "=" * 60)

    print("DOCUMENT VALIDATION SUMMARY")

    print("=" * 60)

    print(
        f"Documents loaded: "
        f"{len(extracted_documents)}"
    )

    print(f"Total errors: {len(all_errors)}")

    report = {

        "documents_loaded":
            len(extracted_documents),

        "total_errors":
            len(all_errors),

        "validation_results":
            results,

        "status":
            "FAILED" if all_errors else "PASSED"
    }

    report_path = (
        OUTPUT_DIR
        / "document_validation_report.json"
    )

    with open(
        report_path,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(report, file, indent=4)

    if all_errors:

        print("\nVALIDATION ERRORS:")

        for error in all_errors:

            print(f"- {error}")

        print("\nDOCUMENT VALIDATION FAILED!")

    else:

        print("\nALL DOCUMENT VALIDATION CHECKS PASSED!")

    print(f"\nReport saved to: {report_path}")

    raise SystemExit(1 if all_errors else 0)