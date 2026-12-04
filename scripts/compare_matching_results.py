
import json

from pathlib import Path
from decimal import Decimal


BASE_DIR = Path(__file__).resolve().parents[1]

DATA_DIR = BASE_DIR / "data" / "processed"


def load_results(filename):

    filepath = DATA_DIR / filename

    with filepath.open(
        "r", encoding="utf-8"
    ) as file:

        return json.load(file)


def main():

    print("=" * 65)
    print("CSV VS POSTGRESQL MATCHING VERIFICATION")
    print("=" * 65)

    csv_results = load_results(
        "invoice_matching_results.json"
    )

    database_results = load_results(
        "database_invoice_matching_results.json"
    )

    csv_lookup = {
        result["invoice_id"]: result
        for result in csv_results
    }

    database_lookup = {
        result["invoice_id"]: result
        for result in database_results
    }

    assert len(csv_results) == len(csv_lookup), (
        "Duplicate invoice IDs in CSV results"
    )

    assert len(database_results) == len(database_lookup), (
        "Duplicate invoice IDs in database results"
    )

    assert csv_lookup.keys() == database_lookup.keys(), (
        "Invoice IDs do not match"
    )

    differences = []

    fields = [
        "po_id",
        "supplier_id",
        "status",
        "payment_recommendation",
        "mismatches",
        "hold_reasons",
        "invoice_amount",
        "ordered_quantity",
        "received_quantity",
        "invoice_quantity",
        "ordered_unit_price",
        "invoice_unit_price",
    ]

    money_fields = {
        "invoice_amount",
        "ordered_unit_price",
        "invoice_unit_price",
    }

    for invoice_id, csv_result in csv_lookup.items():

        database_result = database_lookup[invoice_id]

        for field in fields:

            csv_value = csv_result.get(field)

            database_value = database_result.get(field)

            if (
                field in money_fields
                and csv_value is not None
                and database_value is not None
            ):

                csv_value = Decimal(str(csv_value))

                database_value = Decimal(
                    str(database_value)
                )

            if csv_value != database_value:

                differences.append({
                    "invoice_id": invoice_id,
                    "field": field,
                    "csv_value": str(csv_value),
                    "database_value": str(database_value),
                })

    failed_invoices = {
        difference["invoice_id"]
        for difference in differences
    }

    total = len(csv_lookup)

    matched = total - len(failed_invoices)

    print("CSV invoices:", len(csv_results))

    print("Database invoices:", len(database_results))

    print("Equivalent invoices:", matched)

    print("Different invoices:", len(failed_invoices))

    print("Field differences:", len(differences))

    if differences:

        print(json.dumps(differences, indent=2))

        raise AssertionError(
            "Matching results are not equivalent"
        )

    print("\nALL INVOICE COMPARISONS PASSED")

    print("CSV AND DATABASE RESULTS ARE EQUIVALENT")


if __name__ == "__main__":

    main()
