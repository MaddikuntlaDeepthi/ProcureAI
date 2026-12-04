
import json

from app.database.connection import SessionLocal

from app.database.repositories.supplier_repository import (
    SupplierRepository,
)


def display_results(title, records, repository):

    print("\n" + "=" * 65)
    print(title)
    print("=" * 65)

    print("Total results:", len(records))

    for record in records:

        print(
            json.dumps(
                repository.to_dict(record),
                indent=2
            )
        )


def main():

    with SessionLocal() as db:

        repository = SupplierRepository(db)

        print("=" * 65)
        print("PROCUREAI SUPPLIER REPOSITORY VERIFICATION")
        print("=" * 65)

        print(
            "Total suppliers:",
            repository.count()
        )

        supplier = repository.get_by_id("SUP001")

        print("\nSUPPLIER LOOKUP")

        print(
            json.dumps(
                repository.to_dict(supplier),
                indent=2
            )
        )

        display_results(
            "ALL SUPPLIERS",
            repository.get_all(),
            repository
        )

        display_results(
            "VERIFIED SUPPLIERS",
            repository.search(verified=True),
            repository
        )

        display_results(
            "HIGH-RISK SUPPLIERS",
            repository.search(risk_level="High"),
            repository
        )

        display_results(
            "HYDERABAD SUPPLIERS",
            repository.search(city="Hyderabad"),
            repository
        )

        display_results(
            "SUPPLIERS WITH QUALITY SCORE >= 90",
            repository.search(min_quality_score=90),
            repository
        )

        display_results(
            "ELIGIBLE SUPPLIERS",
            repository.get_eligible_suppliers(),
            repository
        )

        print("\n" + "=" * 65)
        print("SUPPLIER REPOSITORY EXECUTION COMPLETED")
        print("=" * 65)


if __name__ == "__main__":

    main()
