
import json

from app.database.connection import SessionLocal

from app.services.product_resolution import (
    ProductResolutionService
)


def main():

    print("=" * 65)
    print("PROCUREAI - PRODUCT RESOLUTION VERIFICATION")
    print("=" * 65)

    test_cases = [
        (
            "Business Laptop",
            "RESOLVED",
            "PRD001",
            "EXACT"
        ),
        (
            "business laptops",
            "RESOLVED",
            "PRD001",
            "ALIAS"
        ),
        (
            "laptops",
            "RESOLVED",
            "PRD001",
            "ALIAS"
        ),
        (
            "monitors",
            "RESOLVED",
            "PRD003",
            "ALIAS"
        ),
        (
            "office chairs",
            "RESOLVED",
            "PRD011",
            "ALIAS"
        ),
        (
            "CCTV cameras",
            "RESOLVED",
            "PRD017",
            "ALIAS"
        ),
        (
            "external SSDs",
            "RESOLVED",
            "PRD009",
            "ALIAS"
        ),
        (
            "   BUSINESS   LAPTOP   ",
            "RESOLVED",
            "PRD001",
            "EXACT"
        ),
        (
            "network",
            "CLARIFICATION_REQUIRED",
            None,
            "PARTIAL"
        ),
        (
            "Gaming Console",
            "NOT_FOUND",
            None,
            None
        )
    ]

    passed = 0

    with SessionLocal() as db:

        service = ProductResolutionService(db)

        for index, case in enumerate(
            test_cases,
            start=1
        ):

            (
                query,
                expected_status,
                expected_id,
                expected_method
            ) = case

            print(
                f"\nTEST {index}: {query}"
            )

            result = service.resolve(query)

            print(
                json.dumps(
                    result.to_dict(),
                    indent=4,
                    ensure_ascii=False
                )
            )

            assert result.status == expected_status

            assert (
                result.match_method
                == expected_method
            )

            if expected_id:

                assert result.product is not None

                assert (
                    result.product["product_id"]
                    == expected_id
                )

            else:

                assert result.product is None

            if query == "network":

                candidate_ids = {
                    product["product_id"]
                    for product in result.candidates
                }

                assert candidate_ids == {
                    "PRD006",
                    "PRD007"
                }

            passed += 1

            print(f"TEST {index}: PASSED")

        print("\nTEST 11: EMPTY PRODUCT NAME")

        try:

            service.resolve("   ")

        except ValueError:

            passed += 1

            print("Empty product name: PASSED")

        else:

            raise AssertionError(
                "Empty product name was accepted"
            )

        print("\nTEST 12: INVALID INPUT TYPE")

        try:

            service.resolve(123)

        except TypeError:

            passed += 1

            print("Invalid input type: PASSED")

        else:

            raise AssertionError(
                "Invalid input type was accepted"
            )

    print("\n" + "=" * 65)
    print("PRODUCT RESOLUTION SUMMARY")
    print("=" * 65)

    print("Total tests: 12")
    print("Passed:", passed)
    print("Failed:", 12 - passed)

    print(
        "\nALL PRODUCT RESOLUTION TESTS PASSED"
    )


if __name__ == "__main__":
    main()
