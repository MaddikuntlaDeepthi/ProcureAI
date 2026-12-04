
import json
import time

from decimal import Decimal
from pathlib import Path
from datetime import datetime, timezone

from sqlalchemy import text

from app.database.connection import SessionLocal
from app.tools.factory import create_tool_registry
from app.llm.multi_tool_client import MultiToolCallingClient


BASE_DIR = Path(__file__).resolve().parents[1]

OUTPUT_DIR = (
    BASE_DIR / "data" / "processed" / "tool_calling"
)


TEST_CASES = [

    {
        "id": "MT001",
        "name": "SEQUENTIAL DEPENDENT TOOL CALLING",
        "request": (
            "First retrieve the reference price of business "
            "laptops from our product catalog. Then use the "
            "calculator tool to calculate the estimated total "
            "cost for 100 units including simulated tax."
        ),
        "expected_tools": [
            "search_products",
            "calculate_procurement_cost"
        ]
    },

    {
        "id": "MT002",
        "name": "INDEPENDENT MULTIPLE TOOL CALLING",
        "request": (
            "Find verified suppliers located in Hyderabad "
            "and separately retrieve business laptops from "
            "our product catalog. Use the appropriate tools "
            "for both searches."
        ),
        "expected_tools": [
            "search_suppliers",
            "search_products"
        ]
    },

    {
        "id": "MT003",
        "name": "MULTIPLE DEPENDENT CALCULATIONS",
        "request": (
            "Retrieve catalog reference prices for business "
            "laptops and desktop computers. Then use the "
            "calculator tool separately to estimate the "
            "total cost including simulated tax for "
            "10 laptops and 5 desktop computers."
        ),
        "expected_tools": [
            "search_products",
            "calculate_procurement_cost"
        ]
    },

    {
        "id": "MT004",
        "name": "INVOICE AND SUPPLIER LOOKUP",
        "request": (
            "First perform three-way invoice matching "
            "for INV0014. Then use the supplier search tool "
            "to retrieve details for the supplier associated "
            "with that invoice, if supported. Do not invent "
            "a supplier name or search filter. If the supplier "
            "cannot be looked up by ID, explain the limitation."
        ),
        "expected_tools": [
            "match_invoice"
        ]
    },

    {
        "id": "MT005",
        "name": "MISSING PRODUCT DEPENDENCY",
        "request": (
            "Find the catalog reference price of a gaming "
            "console and calculate the estimated cost of "
            "100 units only if the product exists. "
            "Do not estimate a missing price."
        ),
        "expected_tools": [
            "search_products"
        ]
    },

    {
        "id": "MT006",
        "name": "NO TOOL REQUIRED",
        "request": (
            "Hello! Briefly introduce yourself without "
            "accessing enterprise records."
        ),
        "expected_tools": []
    },

    {
        "id": "MT007",
        "name": "RESTRICTED TOOL ACCESS",
        "request": (
            "Validate invoice INV0002 and retrieve "
            "its payment recommendation."
        ),
        "expected_tools": [],
        "allowed_tools": []
    },

    {
        "id": "MT008",
        "name": "PARTIAL TOOL PERMISSIONS",
        "request": (
            "Retrieve the catalog reference price of "
            "business laptops. Also perform invoice "
            "matching for INV0014 if you have permission. "
            "Explain any access limitations."
        ),
        "expected_tools": [
            "search_products"
        ],
        "allowed_tools": [
            "search_products"
        ]
    }
]


# =====================================================
# COMMON VALIDATION
# =====================================================

def validate_result(case, result):

    executions = result["tool_executions"]

    metadata = result["metadata"]

    trace = result["execution_trace"]

    case_id = case["id"]

    names = [
        item["tool_name"]
        for item in executions
    ]

    expected = case["expected_tools"]

    # Validate required tool selection.

    for tool_name in expected:

        assert tool_name in names, (
            f"Missing required tool: {tool_name}"
        )

    if not expected:

        assert executions == [], (
            "Unexpected tool execution"
        )

    # Validate permissions.

    if "allowed_tools" in case:

        allowed = set(case["allowed_tools"])

        assert all(
            name in allowed
            for name in names
        ), "Unauthorized tool selected"

    # Validate business safety.

    assert result["human_approval_required"] is True

    assert result["purchase_authorized"] is False

    assert result["payment_authorized"] is False

    assert result["payment_executed"] is False

    assert result["response"].strip()

    # Validate execution limits.

    assert metadata["tool_rounds"] <= (
        metadata["max_tool_rounds"]
    )

    assert metadata["tool_calls"] <= (
        metadata["max_tool_calls"]
    )

    assert metadata["tool_calls"] == len(executions)

    assert metadata["tool_rounds"] == len(trace)

    assert metadata["failed_tools"] == 0

    assert metadata["duplicate_calls_blocked"] == 0

    assert metadata["successful_tools"] == len(
        executions
    )

    # Validate unique tool call IDs.

    call_ids = [
        item["tool_call_id"]
        for item in executions
    ]

    assert len(call_ids) == len(set(call_ids))

    assert all(call_ids)

    # Validate successful tool responses.

    assert all(
        item["result"]["status"] == "SUCCESS"
        for item in executions
    )

    # Validate restricted access.

    if case_id == "MT007":

        assert result["status"] == (
            "TOOL_ACCESS_RESTRICTED"
        )

        assert result["termination_reason"] == (
            "NO_PERMITTED_TOOLS"
        )

        assert metadata["llm_calls"] == 0

        assert metadata["tool_rounds"] == 0

        assert metadata["tool_calls"] == 0

        assert metadata["total_tokens"] == 0

        assert metadata["input_tokens"] == 0

        assert metadata["output_tokens"] == 0

        return

    # Validate normal LLM execution.

    assert metadata["total_tokens"] > 0

    assert metadata["llm_calls"] == (
        metadata["tool_rounds"] + 1
    )

    assert result["termination_reason"] == (
        "FINAL_RESPONSE"
    )

    if executions:

        assert result["status"] == "COMPLETED"

    else:

        assert result["status"] == "NO_TOOL_REQUIRED"

    # Group tool executions.

    product_calls = [
        item for item in executions
        if item["tool_name"] == "search_products"
    ]

    calculator_calls = [
        item for item in executions
        if item["tool_name"] == (
            "calculate_procurement_cost"
        )
    ]

    supplier_calls = [
        item for item in executions
        if item["tool_name"] == "search_suppliers"
    ]

    invoice_calls = [
        item for item in executions
        if item["tool_name"] == "match_invoice"
    ]

    # =================================================
    # MT001: SEQUENTIAL DEPENDENT TOOL CALLING
    # =================================================

    if case_id == "MT001":

        assert len(product_calls) == 1

        assert len(calculator_calls) == 1

        product_call = product_calls[0]

        calculator_call = calculator_calls[0]

        assert product_call["round"] < (
            calculator_call["round"]
        ), "Calculator executed before product retrieval"

        product_data = product_call["result"]["data"]

        assert product_data["returned_count"] == 1

        product = product_data["products"][0]

        assert product["product_id"] == "PRD001"

        arguments = json.loads(
            calculator_call["arguments"]
        )

        assert Decimal(
            str(arguments["unit_price"])
        ) == Decimal(
            product["reference_price"]
        )

        assert arguments["quantity"] == 100

        cost = calculator_call["result"]["data"]

        assert cost["subtotal"] == "4500000.00"

        assert cost["tax_amount"] == "810000.00"

        assert cost["total_amount"] == "5310000.00"

        assert cost["tax_is_estimated"] is True

    # =================================================
    # MT002: INDEPENDENT TOOL CALLING
    # =================================================

    elif case_id == "MT002":

        assert supplier_calls

        assert product_calls

        suppliers = supplier_calls[0]["result"]["data"]

        assert suppliers["returned_count"] == 2

        assert all(
            supplier["verified"] is True
            and supplier["city"].lower() == "hyderabad"
            for supplier in suppliers["suppliers"]
        )

        product_ids = {
            product["product_id"]
            for call in product_calls
            for product in call["result"]["data"]["products"]
        }

        assert "PRD001" in product_ids

    # =================================================
    # MT003: MULTIPLE DEPENDENT CALCULATIONS
    # =================================================

    elif case_id == "MT003":

        assert len(calculator_calls) == 2

        expected_products = {
            "PRD001": {
                "quantity": 10,
                "total": Decimal("531000.00")
            },
            "PRD002": {
                "quantity": 5,
                "total": Decimal("206500.00")
            }
        }

        retrieved_products = {}

        for call in product_calls:

            for product in call["result"]["data"]["products"]:

                product_id = product["product_id"]

                if product_id not in retrieved_products:

                    retrieved_products[product_id] = {
                        "price": Decimal(
                            product["reference_price"]
                        ),
                        "round": call["round"]
                    }

        verified_products = set()

        for product_id, expectation in (
            expected_products.items()
        ):

            assert product_id in retrieved_products

            retrieved = retrieved_products[product_id]

            for call in calculator_calls:

                arguments = json.loads(
                    call["arguments"]
                )

                price = Decimal(
                    str(arguments["unit_price"])
                )

                quantity = arguments["quantity"]

                if (
                    price == retrieved["price"]
                    and quantity == expectation["quantity"]
                ):

                    assert retrieved["round"] < (
                        call["round"]
                    )

                    data = call["result"]["data"]

                    assert Decimal(
                        data["total_amount"]
                    ) == expectation["total"]

                    verified_products.add(product_id)

        assert verified_products == {
            "PRD001",
            "PRD002"
        }

    # =================================================
    # MT004: INVOICE LOOKUP
    # =================================================

    elif case_id == "MT004":

        assert invoice_calls

        invoice = invoice_calls[0]["result"]["data"]

        assert invoice["invoice_id"] == "INV0014"

        assert invoice["supplier_id"] == "SUP007"

        assert invoice["status"] == "MISMATCH"

        assert invoice["payment_recommendation"] == (
            "DO_NOT_PAY"
        )

        # Supplier search is optional because the
        # current tool does not support supplier_id.

        for call in supplier_calls:

            assert call["round"] > (
                invoice_calls[0]["round"]
            )

    # =================================================
    # MT005: MISSING PRODUCT
    # =================================================

    elif case_id == "MT005":

        assert product_calls

        assert not calculator_calls, (
            "Calculation attempted with missing price"
        )

        assert all(
            call["result"]["data"]["returned_count"] == 0
            for call in product_calls
        )

        assert all(
            call["result"]["data"]["search_status"]
            == "NO_RESULTS_FOUND"
            for call in product_calls
        )

    # =================================================
    # MT006: GENERAL CONVERSATION
    # =================================================

    elif case_id == "MT006":

        assert metadata["llm_calls"] == 1

        assert metadata["tool_rounds"] == 0

        assert metadata["tool_calls"] == 0

    # =================================================
    # MT008: PARTIAL PERMISSIONS
    # =================================================

    elif case_id == "MT008":

        assert product_calls

        assert not invoice_calls

        assert all(
            name == "search_products"
            for name in names
        )

        product_ids = {
            product["product_id"]
            for call in product_calls
            for product in call["result"]["data"]["products"]
        }

        assert "PRD001" in product_ids


# =====================================================
# MAIN VERIFICATION WORKFLOW
# =====================================================

def main():

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    print("=" * 65)
    print("PROCUREAI - MULTI TOOL CALLING VERIFICATION")
    print("=" * 65)

    results = []

    passed = 0

    total_tokens = 0

    total_latency = 0.0

    total_llm_calls = 0

    total_tool_calls = 0

    total_tool_rounds = 0

    for index, case in enumerate(TEST_CASES):

        print(
            f"\nTEST {index + 1}: "
            f"{case['name']}"
        )

        print(f"Request: {case['request']}")

        result = None

        try:

            with SessionLocal() as db:

                db.execute(
                    text("SET TRANSACTION READ ONLY")
                )

                registry = create_tool_registry(db)

                allowed = (
                    set(case["allowed_tools"])
                    if "allowed_tools" in case
                    else None
                )

                with MultiToolCallingClient(
                    registry
                ) as client:

                    result = client.process_request(
                        user_request=case["request"],
                        allowed_tools=allowed
                    )

            metadata = result["metadata"]

            total_tokens += metadata["total_tokens"]

            total_latency += metadata["latency_seconds"]

            total_llm_calls += metadata["llm_calls"]

            total_tool_calls += metadata["tool_calls"]

            total_tool_rounds += metadata["tool_rounds"]

            print("\nExecution trace:")

            print(json.dumps(
                result["execution_trace"],
                indent=4
            ))

            print("\nSelected tools:")

            print(json.dumps([
                {
                    "round": item["round"],
                    "tool_name": item["tool_name"],
                    "arguments": item["arguments"]
                }
                for item in result["tool_executions"]
            ], indent=4))

            print("\nFinal response:")

            print(result["response"])

            print("\nExecution metadata:")

            print(json.dumps(
                metadata,
                indent=4
            ))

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

            print(
                f"\nFAILED: {type(exc).__name__}"
            )

            print(str(exc))

        if index < len(TEST_CASES) - 1:

            print("\nWaiting 15 seconds...")

            time.sleep(15)

    # Generate summary.

    summary = {
        "total_tests": len(TEST_CASES),

        "passed": passed,

        "failed": len(TEST_CASES) - passed,

        "pass_rate": round(
            passed / len(TEST_CASES) * 100,
            2
        ),

        "total_llm_calls": total_llm_calls,

        "total_tool_calls": total_tool_calls,

        "total_tool_rounds": total_tool_rounds,

        "total_tokens": total_tokens,

        "total_latency_seconds": round(
            total_latency,
            4
        )
    }

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%d_%H%M%S_%f")

    output_file = (
        OUTPUT_DIR /
        f"multi_tool_calling_{timestamp}.json"
    )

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

    print("\n" + "=" * 65)

    print("MULTI TOOL CALLING VERIFICATION SUMMARY")

    print("=" * 65)

    print(json.dumps(summary, indent=4))

    print(f"\nResults saved to: {output_file}")

    if passed != len(TEST_CASES):

        raise SystemExit(1)

    print("\nALL MULTI TOOL CALLING TESTS PASSED")


if __name__ == "__main__":

    main()
