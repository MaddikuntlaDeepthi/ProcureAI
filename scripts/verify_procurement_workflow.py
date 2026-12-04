
import json
import time

from pathlib import Path
from decimal import Decimal

from app.database.connection import SessionLocal

from app.llm.client import LLMClient

from app.workflows.procurement_workflow import (
    ProcurementWorkflow
)


BASE_DIR = Path(__file__).resolve().parents[1]

OUTPUT_DIR = (
    BASE_DIR
    / "data"
    / "processed"
    / "workflow"
)


TEST_CASES = [
    {
        "id": "WF001",
        "name": "No eligible quotations",
        "input": (
            "I need 100 business laptops for Hyderabad "
            "within 7 days. "
            "My maximum budget is INR 50 lakhs."
        ),
        "expected_status": "NO_ELIGIBLE_QUOTATIONS"
    },
    {
        "id": "WF002",
        "name": "Missing information",
        "input": "I need 25 office chairs.",
        "expected_status": "CLARIFICATION_REQUIRED"
    },
    {
        "id": "WF003",
        "name": "Eligible desktop quotations",
        "input": (
            "Purchase 10 desktop computers for Hyderabad "
            "within 30 days. "
            "Maximum budget INR 5 lakhs. "
            "Only verified suppliers."
        ),
        "expected_status": "CANDIDATES_FOUND"
    },
    {
        "id": "WF004",
        "name": "Unknown catalog product",
        "input": (
            "Purchase 5 gaming consoles for Hyderabad "
            "within 15 days. "
            "Budget INR 3 lakhs."
        ),
        "expected_status": "NOT_FOUND"
    }
]


def validate_result(case, result):

    assert (
        result["status"]
        == case["expected_status"]
    ), (
        f"Expected {case['expected_status']}, "
        f"received {result['status']}"
    )

    assert (
        result["purchase_authorized"]
        is False
    )

    assert (
        result["human_approval_required"]
        is True
    )

    assert result["request_id"]

    evaluation = result["evaluation"]

    if case["id"] == "WF001":

        assert (
            evaluation["product"]["product_id"]
            == "PRD001"
        )

        assert (
            evaluation["summary"]["total_quotations"]
            == 3
        )

        assert (
            evaluation["summary"]["eligible_quotations"]
            == 0
        )

    elif case["id"] == "WF002":

        missing = set(
            evaluation["clarification"]["missing_fields"]
        )

        assert missing == {
            "budget",
            "currency",
            "delivery_days",
            "delivery_location"
        }

        assert evaluation["quotation_results"] == []

    elif case["id"] == "WF003":

        assert (
            evaluation["product"]["product_id"]
            == "PRD002"
        )

        assert (
            evaluation["summary"]["eligible_quotations"]
            == 2
        )

        candidates = evaluation["eligible_quotations"]

        assert {
            item["quotation_id"]
            for item in candidates
        } == {
            "QT0004",
            "QT0006"
        }

        for item in candidates:

            assert (
                item["supplier_details"]["verified"]
                is True
            )

            assert Decimal(
                item["cost"]["total_amount"]
            ) <= Decimal("500000")

    elif case["id"] == "WF004":

        assert (
            evaluation["product_resolution"]["status"]
            == "NOT_FOUND"
        )

        assert evaluation["quotation_results"] == []


def main():

    print("=" * 65)

    print(
        "PROCUREAI - END-TO-END WORKFLOW VERIFICATION"
    )

    print("=" * 65)

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    passed = 0
    failed = 0

    results = []

    with LLMClient() as llm_client:

        for index, case in enumerate(
            TEST_CASES,
            start=1
        ):

            print(
                f"\nTEST {index}: {case['name']}"
            )

            print("Input:", case["input"])

            # Separate database session for each request.

            with SessionLocal() as db:

                workflow = ProcurementWorkflow(
                    db,
                    llm_client
                )

                result = workflow.process_request(
                    case["input"]
                )

            output_file = (
                OUTPUT_DIR
                / f"{case['id']}_{result['request_id']}.json"
            )

            with output_file.open(
                "w",
                encoding="utf-8"
            ) as file:

                json.dump(
                    result,
                    file,
                    indent=4,
                    ensure_ascii=False
                )

            print("Request ID:", result["request_id"])

            print("Status:", result["status"])

            print(
                "Latency:",
                result["total_latency_seconds"],
                "seconds"
            )

            extraction = result["extraction"]

            if extraction:

                print(
                    "Extracted request:",
                    json.dumps(
                        extraction["procurement_request"],
                        indent=4
                    )
                )

            evaluation = result["evaluation"]

            if evaluation:

                if "summary" in evaluation:

                    print(
                        "Quotation summary:",
                        evaluation["summary"]
                    )

                if "clarification" in evaluation:

                    print(
                        "Clarification:",
                        evaluation["clarification"]
                    )

            try:

                validate_result(case, result)

            except AssertionError as exc:

                failed += 1

                test_status = "FAILED"

                print(
                    "TEST FAILED:",
                    str(exc) or "Assertion failed"
                )

            else:

                passed += 1

                test_status = "PASSED"

                print("TEST PASSED")

            results.append({
                "test_id": case["id"],
                "name": case["name"],
                "expected_status": (
                    case["expected_status"]
                ),
                "actual_status": result["status"],
                "test_status": test_status,
                "request_id": result["request_id"],
                "latency_seconds": (
                    result["total_latency_seconds"]
                ),
                "report": str(output_file)
            })

            print("Report:", output_file)

            # Reduce risk of Groq rate-limit errors.

            if index < len(TEST_CASES):

                time.sleep(15)

    summary = {
        "total_tests": len(TEST_CASES),
        "passed": passed,
        "failed": failed,
        "results": results
    }

    summary_file = (
        OUTPUT_DIR
        / "workflow_verification_summary.json"
    )

    with summary_file.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            summary,
            file,
            indent=4
        )

    print("\n" + "=" * 65)
    print("WORKFLOW VERIFICATION SUMMARY")
    print("=" * 65)

    print("Total tests:", len(TEST_CASES))
    print("Passed:", passed)
    print("Failed:", failed)

    print("Summary report:", summary_file)

    if failed:

        raise SystemExit(1)

    print("\nALL WORKFLOW TESTS PASSED")


if __name__ == "__main__":
    main()
