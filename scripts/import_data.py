
import csv
from pathlib import Path
from datetime import date
from decimal import Decimal

from sqlalchemy import (
    select,
    func,
    String,
    Integer,
    Numeric,
    Boolean,
    Date,
)

from app.database.connection import SessionLocal

from app.database.models import (
    Supplier,
    Product,
    Quotation,
    PurchaseOrder,
    GoodsReceipt,
    Invoice,
    SupplierPerformance,
)


BASE_DIR = Path(__file__).resolve().parents[1]

DATA_DIR = BASE_DIR / "data" / "synthetic"


# Tables in foreign key dependency order

DATASETS = [
    ("suppliers.csv", Supplier),
    ("products.csv", Product),
    ("quotations.csv", Quotation),
    ("purchase_orders.csv", PurchaseOrder),
    ("goods_receipts.csv", GoodsReceipt),
    ("invoices.csv", Invoice),
    ("supplier_performance.csv", SupplierPerformance),
]


# Columns reserved exclusively for evaluation

EXCLUDED_COLUMNS = {
    "invoices.csv": {"ground_truth_scenario"}
}


def convert_value(value, column):

    """Convert CSV strings into database-compatible values."""

    if value is None or value.strip() == "":

        if column.nullable:
            return None

        raise ValueError(
            f"Missing required value: {column.name}"
        )

    value = value.strip()

    column_type = column.type

    if isinstance(column_type, Boolean):

        normalized = value.lower()

        if normalized in ("true", "1", "yes"):
            return True

        if normalized in ("false", "0", "no"):
            return False

        raise ValueError(
            f"Invalid boolean value: {value}"
        )

    if isinstance(column_type, Integer):
        return int(value)

    if isinstance(column_type, Numeric):

        number = Decimal(value)

        if not number.is_finite():
            raise ValueError(
                f"Invalid numeric value: {value}"
            )

        return number

    if isinstance(column_type, Date):
        return date.fromisoformat(value)

    if isinstance(column_type, String):

        if (
            column_type.length
            and len(value) > column_type.length
        ):
            raise ValueError(
                f"Value too long for {column.name}"
            )

        return value

    raise TypeError(
        f"Unsupported column type: {column_type}"
    )


def extract_records(filename, model):

    """Read and transform CSV records."""

    filepath = DATA_DIR / filename

    if not filepath.exists():
        raise FileNotFoundError(filepath)

    columns = {
        column.name: column
        for column in model.__table__.columns
    }

    excluded = EXCLUDED_COLUMNS.get(filename, set())

    records = []

    primary_key = next(
        iter(model.__table__.primary_key.columns)
    ).name

    seen_ids = set()

    with filepath.open(
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        reader = csv.DictReader(file)

        headers = reader.fieldnames or []

        if len(headers) != len(set(headers)):
            raise ValueError(
                f"Duplicate headers in {filename}"
            )

        actual_headers = set(headers) - excluded

        expected_headers = set(columns)

        if actual_headers != expected_headers:

            missing = expected_headers - actual_headers
            unexpected = actual_headers - expected_headers

            raise ValueError(
                f"{filename}: "
                f"Missing columns={missing}, "
                f"Unexpected columns={unexpected}"
            )

        for row_number, row in enumerate(reader, start=2):

            try:

                if None in row:
                    raise ValueError("Extra CSV values")

                record = {
                    name: convert_value(row[name], column)
                    for name, column in columns.items()
                }

                record_id = record[primary_key]

                if record_id in seen_ids:
                    raise ValueError(
                        f"Duplicate primary key: {record_id}"
                    )

                seen_ids.add(record_id)

                records.append(record)

            except Exception as error:

                raise ValueError(
                    f"{filename}, row {row_number}: {error}"
                ) from error

    return records


def load_records(db, model, records):

    """Insert new records and verify existing records."""

    primary_key = next(
        iter(model.__table__.primary_key.columns)
    ).name

    inserted = 0
    skipped = 0

    for record in records:

        record_id = record[primary_key]

        existing = db.get(model, record_id)

        if existing is not None:

            differences = [
                field
                for field, value in record.items()
                if getattr(existing, field) != value
            ]

            if differences:
                raise ValueError(
                    f"Existing record conflict: "
                    f"{model.__tablename__}/{record_id}. "
                    f"Different fields: {differences}"
                )

            skipped += 1

            continue

        db.add(model(**record))

        inserted += 1

    # Execute pending inserts and validate constraints.
    # This does not permanently commit the transaction.

    db.flush()

    return inserted, skipped


def import_all_datasets():

    """Import every dataset in one atomic transaction."""

    results = []

    print("=" * 65)
    print("PROCUREAI ETL DATA MIGRATION")
    print("=" * 65)

    try:

        with SessionLocal.begin() as db:

            for filename, model in DATASETS:

                records = extract_records(filename, model)

                inserted, skipped = load_records(
                    db,
                    model,
                    records
                )

                results.append({
                    "table": model.__tablename__,
                    "source": len(records),
                    "inserted": inserted,
                    "skipped": skipped,
                })

                print(
                    f"{model.__tablename__:25} "
                    f"Source: {len(records):3} | "
                    f"Inserted: {inserted:3} | "
                    f"Skipped: {skipped:3}"
                )

            # Verify record counts before committing

            for result, (_, model) in zip(results, DATASETS):

                count = db.scalar(
                    select(func.count()).select_from(model)
                )

                if count != result["source"]:

                    raise ValueError(
                        f"Count mismatch for "
                        f"{model.__tablename__}: "
                        f"Expected {result['source']}, "
                        f"Found {count}"
                    )

        # Successful context exit commits the transaction.

    except Exception:

        print("\nIMPORT FAILED")
        print("Import transaction rolled back.")

        raise

    print("\n" + "=" * 65)
    print("IMPORT SUMMARY")
    print("=" * 65)

    print(
        "Total source records :",
        sum(r["source"] for r in results)
    )

    print(
        "Total inserted       :",
        sum(r["inserted"] for r in results)
    )

    print(
        "Total skipped        :",
        sum(r["skipped"] for r in results)
    )

    print("Transaction status   : COMMITTED")

    return results


def verify_database():

    """Verify persisted records using a new session."""

    print("\n" + "=" * 65)
    print("POSTGRESQL RECORD VERIFICATION")
    print("=" * 65)

    total = 0

    with SessionLocal() as db:

        for _, model in DATASETS:

            count = db.scalar(
                select(func.count()).select_from(model)
            )

            total += count

            print(f"{model.__tablename__:25}: {count}")

    print("-" * 65)
    print(f"{'TOTAL RECORDS':25}: {total}")
    print("=" * 65)


if __name__ == "__main__":

    import_all_datasets()

    verify_database()
