import csv
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data" / "synthetic"


# Load CSV records
def load_csv(filename):

    filepath = DATA_DIR / filename

    if not filepath.exists():
        raise FileNotFoundError(
            f"Dataset not found: {filename}"
        )

    with open(
        filepath,
        "r",
        encoding="utf-8",
        newline=""
    ) as file:

        records = list(csv.DictReader(file))

    return records


# Validate primary keys
def validate_primary_key(records, key, dataset):

    seen = set()
    errors = []

    for record in records:

        value = record.get(key)

        if not value or not value.strip():

            errors.append(
                f"{dataset}: Missing primary key"
            )

        elif value in seen:

            errors.append(
                f"{dataset}: Duplicate key {value}"
            )

        else:

            seen.add(value)

    return errors


# Validate foreign keys
def validate_foreign_key(
    child_records,
    parent_records,
    child_key,
    parent_key,
    dataset
):

    parent_ids = {
        record[parent_key]
        for record in parent_records
    }

    errors = []

    for record in child_records:

        value = record.get(child_key)

        if value not in parent_ids:

            errors.append(
                f"{dataset}: Invalid {child_key}: {value}"
            )

    return errors


# Main validation function
def validate_all_datasets():

    print("=" * 50)
    print("PROCUREAI - DATA VALIDATION ENGINE")
    print("=" * 50)

    datasets = {
        "suppliers": load_csv("suppliers.csv"),
        "products": load_csv("products.csv"),
        "quotations": load_csv("quotations.csv"),
        "purchase_orders": load_csv("purchase_orders.csv"),
        "goods_receipts": load_csv("goods_receipts.csv"),
        "invoices": load_csv("invoices.csv"),
        "supplier_performance": load_csv(
            "supplier_performance.csv"
        )
    }

    errors = []

    primary_keys = {
        "suppliers": "supplier_id",
        "products": "product_id",
        "quotations": "quotation_id",
        "purchase_orders": "po_id",
        "goods_receipts": "grn_id",
        "invoices": "invoice_id",
        "supplier_performance": "performance_id"
    }

    print("\nPRIMARY KEY VALIDATION")

    for dataset, key in primary_keys.items():

        result = validate_primary_key(
            datasets[dataset],
            key,
            dataset
        )

        errors.extend(result)

        status = "FAILED" if result else "PASSED"

        print(f"{dataset}: {status}")

    print("\nFOREIGN KEY VALIDATION")

    relationships = [
        ("quotations", "suppliers", "supplier_id"),
        ("quotations", "products", "product_id"),

        ("purchase_orders", "quotations", "quotation_id"),
        ("purchase_orders", "suppliers", "supplier_id"),
        ("purchase_orders", "products", "product_id"),

        ("goods_receipts", "purchase_orders", "po_id"),
        ("goods_receipts", "suppliers", "supplier_id"),
        ("goods_receipts", "products", "product_id"),

        ("invoices", "purchase_orders", "po_id"),
        ("invoices", "suppliers", "supplier_id"),
        ("invoices", "products", "product_id"),

        ("supplier_performance", "suppliers", "supplier_id")
    ]

    for child, parent, key in relationships:

        result = validate_foreign_key(
            datasets[child],
            datasets[parent],
            key,
            key,
            child
        )

        errors.extend(result)

        status = "FAILED" if result else "PASSED"

        print(f"{child} -> {parent}: {status}")

    print("\n" + "=" * 50)
    print("VALIDATION SUMMARY")
    print("=" * 50)

    total_records = sum(
        len(records)
        for records in datasets.values()
    )

    print(f"Datasets validated: {len(datasets)}")
    print(f"Total records: {total_records}")
    print(f"Total errors: {len(errors)}")

    if errors:

        print("\nValidation errors:")

        for error in errors:
            print(f"- {error}")

        print("\nDATA VALIDATION FAILED!")

    else:

        print("\nALL INTEGRITY CHECKS PASSED!")

    return errors


if __name__ == "__main__":

    errors = validate_all_datasets()

    raise SystemExit(1 if errors else 0)