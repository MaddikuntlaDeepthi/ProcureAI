
import json

from collections import Counter

from sqlalchemy import text

from app.database.connection import SessionLocal

from app.database.repositories import InvoiceRepository

from app.tools.invoice_tool import InvoiceMatchingTool


def main():

    print("=" * 65)
    print("PROCUREAI - INVOICE MATCHING TOOL VERIFICATION")
    print("=" * 65)

    passed = 0

    def check(name, condition):

        nonlocal passed

        print(f"\nTEST {passed + 1}: {name}")

        assert condition, f"FAILED: {name}"

        passed += 1

        print("PASSED")

    with SessionLocal() as db:

        db.execute(text("SET TRANSACTION READ ONLY"))

        tool = InvoiceMatchingTool(db)

        repository = InvoiceRepository(db)

        def execute(invoice_id):

            result = tool.execute({
                "invoice_id": invoice_id
            })

            assert result["status"] == "SUCCESS", result

            return result["data"]

        # TEST 1: Metadata

        metadata = tool.get_metadata()

        check(
            "TOOL METADATA",
            metadata["name"] == "match_invoice"
            and metadata["read_only"] is True
        )

        # TEST 2: JSON schema

        schema = tool.get_definition()[
            "function"
        ]["parameters"]

        check(
            "AUTOMATIC JSON SCHEMA",
            "invoice_id" in schema["properties"]
            and "invoice_id" in schema["required"]
            and schema["additionalProperties"] is False
        )

        # TEST 3: Matched invoice

        matched = execute("INV0002")

        check(
            "MATCHED INVOICE",
            matched["status"] == "MATCHED"
            and matched["payment_recommendation"]
            == "READY_FOR_HUMAN_APPROVAL"
        )

        print(json.dumps(matched, indent=4))

        # TEST 4: Missing goods receipt

        on_hold = execute("INV0001")

        check(
            "MISSING GOODS RECEIPT",
            on_hold["status"] == "ON_HOLD"
            and on_hold["payment_recommendation"]
            == "WAIT_FOR_DELIVERY"
            and len(on_hold["hold_reasons"]) > 0
        )

        print(json.dumps(on_hold, indent=4))

        # TEST 5: Failed quality inspection

        quality_failure = execute("INV0007")

        check(
            "FAILED QUALITY INSPECTION",
            quality_failure["status"] == "MISMATCH"
            and len(quality_failure["mismatches"]) > 0
        )

        # TEST 6: Partial delivery

        partial = execute("INV0009")

        check(
            "PARTIAL DELIVERY",
            partial["status"] == "ON_HOLD"
            and partial["received_quantity"]
            < partial["invoice_quantity"]
        )

        # TEST 7: Quantity mismatch

        quantity_mismatch = execute("INV0011")

        check(
            "QUANTITY MISMATCH",
            quantity_mismatch["status"] == "MISMATCH"
            and quantity_mismatch["invoice_quantity"]
            > quantity_mismatch["ordered_quantity"]
        )

        print(json.dumps(quantity_mismatch, indent=4))

        # TEST 8: Price mismatch

        price_mismatch = execute("INV0014")

        check(
            "PRICE MISMATCH",
            price_mismatch["status"] == "MISMATCH"
            and price_mismatch["invoice_unit_price"]
            != price_mismatch["ordered_unit_price"]
        )

        print(json.dumps(price_mismatch, indent=4))

        # TEST 9: Missing invoice

        missing = execute("INV9999")

        check(
            "NONEXISTENT INVOICE",
            missing["status"] == "NOT_FOUND"
            and missing["payment_recommendation"]
            == "DO_NOT_PAY"
        )

        # TEST 10: Invalid invoice ID

        check(
            "INVALID INVOICE ID",
            tool.execute({
                "invoice_id": "INVALID"
            })["status"] == "VALIDATION_ERROR"
        )

        # TEST 11: Missing argument

        check(
            "MISSING INVOICE ID",
            tool.execute({})["status"]
            == "VALIDATION_ERROR"
        )

        # TEST 12: Invalid argument type

        check(
            "INVALID INVOICE ID TYPE",
            tool.execute({
                "invoice_id": 123
            })["status"] == "VALIDATION_ERROR"
        )

        # TEST 13: Unauthorized payment argument

        check(
            "UNAUTHORIZED PAYMENT ARGUMENT",
            tool.execute({
                "invoice_id": "INV0002",
                "execute_payment": True
            })["status"] == "VALIDATION_ERROR"
        )

        # TEST 14: Injection-like input

        check(
            "INJECTION-LIKE INPUT",
            tool.execute({
                "invoice_id": "' OR 1=1 --"
            })["status"] == "VALIDATION_ERROR"
        )

        # TEST 15: JSON execution

        json_result = tool.execute(
            '{"invoice_id":"INV0002"}'
        )

        check(
            "JSON ARGUMENT EXECUTION",
            json_result["status"] == "SUCCESS"
            and json_result["data"]["status"] == "MATCHED"
        )

        # TEST 16: Human approval safeguards

        outcomes = [
            matched,
            on_hold,
            quality_failure,
            partial,
            quantity_mismatch,
            price_mismatch,
            missing
        ]

        check(
            "HUMAN APPROVAL SAFEGUARDS",
            all(
                result["human_approval_required"] is True
                and result["payment_authorized"] is False
                and result["payment_executed"] is False
                for result in outcomes
            )
        )

        # TEST 17: Payment recommendation

        check(
            "MISMATCH PAYMENT RECOMMENDATION",
            all(
                result["payment_recommendation"]
                == "DO_NOT_PAY"
                for result in [
                    quality_failure,
                    quantity_mismatch,
                    price_mismatch
                ]
            )
        )

        # TEST 18: Ground truth isolation

        check(
            "GROUND TRUTH ISOLATION",
            all(
                "ground_truth_scenario" not in result
                for result in outcomes
            )
        )

        # TEST 19: Repeatability

        repeated = execute("INV0002")

        check(
            "REPEATABLE MATCHING RESULTS",
            repeated == matched
        )

        # TEST 20: All invoice records

        invoices = repository.get_all(limit=100)

        all_results = [
            execute(invoice.invoice_id)
            for invoice in invoices
        ]

        check(
            "ALL DATABASE INVOICES",
            len(all_results) == 39
        )

        # TEST 21: Status distribution

        distribution = dict(Counter(
            result["status"]
            for result in all_results
        ))

        check(
            "MATCHING STATUS DISTRIBUTION",
            distribution == {
                "MATCHED": 8,
                "ON_HOLD": 20,
                "MISMATCH": 11
            }
        )

        print(json.dumps(distribution, indent=4))

        # TEST 22: Payment safety for all invoices

        check(
            "ALL INVOICE PAYMENT SAFEGUARDS",
            all(
                result["payment_authorized"] is False
                and result["payment_executed"] is False
                and result["human_approval_required"] is True
                for result in all_results
            )
        )

        # TEST 23: Database integrity

        check(
            "DATABASE INTEGRITY",
            repository.count() == 39
            and len(repository.get_pending_invoices()) == 39
        )

    print("\n" + "=" * 65)
    print("INVOICE MATCHING TOOL VERIFICATION SUMMARY")
    print("=" * 65)

    print("Total tests: 23")
    print(f"Passed: {passed}")
    print(f"Failed: {23 - passed}")

    print("\nALL INVOICE MATCHING TOOL TESTS PASSED")


if __name__ == "__main__":

    main()
