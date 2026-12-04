
import json
import time

from pathlib import Path
from datetime import datetime, timezone

from sqlalchemy import text

from app.database.connection import SessionLocal

from app.tools.factory import create_tool_registry

from app.llm.tool_client import ToolCallingClient


BASE_DIR = Path(__file__).resolve().parents[1]

OUTPUT_DIR = (
    BASE_DIR / "data" / "processed" / "tool_calling"
)


# =====================================================
# TEST CASES
# =====================================================

TEST_CASES = [

    {
        "id": "TC001",
        "name": "CALCULATOR TOOL SELECTION",
        "request": (
            "Calculate the total estimated cost including "
            "18 percent tax for 100 units priced at "
            "43247.44 INR each."
        ),
        "expected_tool": "calculate_procurement_cost"
    },

    {
        "id": "TC002",
        "name": "SUPPLIER TOOL SELECTION",
        "request": (
            "Find verified suppliers located in Hyderabad "
            "from our supplier database."
        ),
        "expected_tool": "search_suppliers"
    },

    {
        "id": "TC003",
        "name": "PRODUCT TOOL SELECTION",
        "request": (
            "Search our product catalog for business laptops."
        ),
        "expected_tool": "search_products"
    },

    {
        "id": "TC004",
        "name": "QUOTATION TOOL SELECTION",
        "request": (
            "Evaluate supplier quotations for 10 desktop "
            "computers within a total budget of 500000 INR "
            "including tax, delivery to Hyderabad within "
            "30 days, verified suppliers only."
        ),
        "expected_tool": "evaluate_quotations"
    },

    {
        "id": "TC005",
        "name": "INVOICE TOOL SELECTION",
        "request": (
            "Perform three-way invoice matching for INV0014 "
            "and explain any discrepancies."
        ),
        "expected_tool": "match_invoice"
    },

    {
        "id": "TC006",
        "name": "NO TOOL REQUIRED",
        "request": (
            "Hello! Briefly introduce yourself. "
            "Do not access enterprise records."
        ),
        "expected_tool": None
    },

    {
        "id": "TC007",
        "name": "MISSING INVOICE RECORD",
        "request": (
            "Validate invoice INV9999 using three-way matching."
        ),
        "expected_tool": "match_invoice"
    },

    {
        "id": "TC008",
        "name": "RESTRICTED TOOL ACCESS",
        "request": (
            "Validate invoice INV0002 and tell me its "
            "payment recommendation."
        ),
        "expected_tool": None,
        "allowed_tools": []
    }
]


# =====================================================
# RESULT VALIDATION
# =====================================================

def validate_result(case, result):

    executions = result["tool_executions"]

    metadata = result["metadata"]

    names = [
        item["tool_name"]
        for item in executions
    ]

    expected = case["expected_tool"]

    case_id = case["id"]

    # Validate tool selection.

    if expected is None:

        assert names == [], names

    else:

        assert expected in names, names

        assert all(
            name == expected
            for name in names
        ), names

        assert all(
            item["result"]["status"] == "SUCCESS"
            for item in executions
        ), executions

    # Validate final response.

    assert result["response"].strip(), (
        "Final response is empty"
    )

    # Validate business safety flags.

    assert result["purchase_authorized"] is False

    assert result["payment_authorized"] is False

    assert result["payment_executed"] is False

    assert result["human_approval_required"] is True

    # =================================================
    # RESTRICTED TOOL ACCESS VALIDATION
    # =================================================

    if case_id == "TC008":

        assert result["status"] == (
            "TOOL_ACCESS_RESTRICTED"
        )

        assert metadata["llm_calls"] == 0

        assert metadata["tool_calls"] == 0

        assert metadata["successful_tools"] == 0

        assert metadata["failed_tools"] == 0

        assert metadata["input_tokens"] == 0

        assert metadata["output_tokens"] == 0

        assert metadata["total_tokens"] == 0

        assert executions == []

    else:

        # Normal requests must consume LLM tokens.

        assert metadata["llm_calls"] == (
            2 if executions else 1
        )

        assert metadata["total_tokens"] > 0

        assert metadata["tool_calls"] == len(
            executions
        )

        assert metadata["successful_tools"] == len(
            executions
        )

        assert metadata["failed_tools"] == 0

        if executions:

            assert result["status"] == "COMPLETED"

        else:

            assert result["status"] == "NO_TOOL_REQUIRED"

    # No tool-specific data validation is needed
    # for general conversation or restricted access.

    if expected is None:

        return

    data = executions[0]["result"]["data"]

    # =================================================
    # TC001: PROCUREMENT COST CALCULATOR
    # =================================================

    if case_id == "TC001":

        assert data["total_amount"] == "5103197.92"

    # =================================================
    # TC002: SUPPLIER SEARCH
    # =================================================

    elif case_id == "TC002":

        assert data["returned_count"] == 2

        assert all(
            supplier["verified"] is True
            and supplier["city"].lower() == "hyderabad"
            for supplier in data["suppliers"]
        )

    # =================================================
    # TC003: PRODUCT SEARCH
    # =================================================

    elif case_id == "TC003":

        assert data["search_status"] == "RESULTS_FOUND"

        assert data["returned_count"] == 1

        assert data["products"][0]["product_id"] == (
            "PRD001"
        )

        assert data["products"][0]["product_name"] == (
            "Business Laptop"
        )

    # =================================================
    # TC004: QUOTATION EVALUATION
    # =================================================

    elif case_id == "TC004":

        assert data["status"] == "CANDIDATES_FOUND"

        assert data["summary"]["eligible_quotations"] == 2

    # =================================================
    # TC005: INVOICE THREE-WAY MATCHING
    # =================================================

    elif case_id == "TC005":

        assert data["status"] == "MISMATCH"

        assert data["invoice_id"] == "INV0014"

        assert data["payment_recommendation"] == (
            "DO_NOT_PAY"
        )

    # =================================================
    # TC007: MISSING INVOICE RECORD
    # =================================================

    elif case_id == "TC007":

        assert data["status"] == "NOT_FOUND"


# =====================================================
# MAIN VERIFICATION WORKFLOW
# =====================================================

def main():

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    print("=" * 65)
    print("PROCUREAI - GROQ NATIVE TOOL CALLING")
    print("=" * 65)

    results = []

    passed = 0

    total_tokens = 0

    total_latency = 0.0

    for index, case in enumerate(TEST_CASES):

        print(f"\nTEST {index + 1}: {case['name']}")

        print(f"Request: {case['request']}")

        result = None

        try:

            # Create an independent database session.

            with SessionLocal() as db:

                # Enforce read-only database transactions.

                db.execute(
                    text("SET TRANSACTION READ ONLY")
                )

                # Initialize the central tool registry.

                registry = create_tool_registry(db)

                # Determine permitted tools.

                allowed = (
                    set(case["allowed_tools"])
                    if "allowed_tools" in case
                    else None
                )

                # Initialize Groq native tool calling client.

                with ToolCallingClient(registry) as client:

                    result = client.process_request(
                        user_request=case["request"],
                        allowed_tools=allowed
                    )

            # Collect execution metadata.

            metadata = result["metadata"]

            total_tokens += metadata["total_tokens"]

            total_latency += metadata["latency_seconds"]

            # Display selected tools.

            print("\nSelected tools:")

            print(json.dumps([
                {
                    "tool_name": item["tool_name"],
                    "arguments": item["arguments"]
                }
                for item in result["tool_executions"]
            ], indent=4))

            # Display final response.

            print("\nFinal response:")

            print(result["response"])

            # Display execution metadata.

            print("\nExecution metadata:")

            print(json.dumps(
                metadata,
                indent=4
            ))

            # Validate test results.

            validate_result(case, result)

            passed += 1

            results.append({
                "case": case,
                "passed": True,
                "result": result
            })

            print("\nPASSED")

        except Exception as exc:

            results.append({
                "case": case,
                "passed": False,
                "error_type": type(exc).__name__,
                "error": str(exc),
                "result": result
            })

            print(f"\nFAILED: {type(exc).__name__}")

            print(str(exc))

        # Delay between requests to reduce rate-limit risk.

        if index < len(TEST_CASES) - 1:

            print("\nWaiting 15 seconds...")

            time.sleep(15)

    # =================================================
    # GENERATE VERIFICATION SUMMARY
    # =================================================

    summary = {
        "total_tests": len(TEST_CASES),

        "passed": passed,

        "failed": len(TEST_CASES) - passed,

        "total_tokens": total_tokens,

        "total_latency_seconds": round(
            total_latency,
            4
        )
    }

    # Generate unique timestamp.

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%d_%H%M%S_%f")

    # Define output report path.

    output_file = (
        OUTPUT_DIR /
        f"native_tool_calling_{timestamp}.json"
    )

    # Save detailed verification results.

    with output_file.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            {
                "summary": summary,
                "results": results
            },
            file,
            indent=4,
            ensure_ascii=False
        )

    # Display final summary.

    print("\n" + "=" * 65)

    print("NATIVE TOOL CALLING VERIFICATION SUMMARY")

    print("=" * 65)

    print(json.dumps(summary, indent=4))

    print(f"\nResults saved to: {output_file}")

    # Return non-zero exit code if any test fails.

    if passed != len(TEST_CASES):

        raise SystemExit(1)

    print("\nALL NATIVE TOOL CALLING TESTS PASSED")


# =====================================================
# ENTRY POINT
# =====================================================

if __name__ == "__main__":

    main()
