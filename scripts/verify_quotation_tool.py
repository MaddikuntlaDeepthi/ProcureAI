
import json
from decimal import Decimal
from sqlalchemy import text

from app.database.connection import SessionLocal
from app.tools.quotation_tool import QuotationEvaluationTool


def main():

    print("=" * 65)
    print("PROCUREAI - QUOTATION TOOL VERIFICATION")
    print("=" * 65)

    laptop_request = {
        "product_name": "business laptops",
        "quantity": 100,
        "budget": "5000000",
        "currency": "INR",
        "delivery_days": 7,
        "delivery_location": "Hyderabad",
        "verified_suppliers_only": True
    }

    desktop_request = {
        "product_name": "desktop computers",
        "quantity": 10,
        "budget": "500000",
        "currency": "INR",
        "delivery_days": 30,
        "delivery_location": "Hyderabad",
        "verified_suppliers_only": True
    }

    passed = 0

    def check(name, condition):
        nonlocal passed
        print(f"\nTEST {passed + 1}: {name}")
        assert condition, f"FAILED: {name}"
        passed += 1
        print("PASSED")

    with SessionLocal() as db:

        db.execute(text("SET TRANSACTION READ ONLY"))

        tool = QuotationEvaluationTool(db)

        def execute(arguments):
            result = tool.execute(arguments)
            assert result["status"] == "SUCCESS", result
            return result["data"]

        def rejection_codes(quotation):
            return {
                reason["code"]
                for reason in quotation["rejection_reasons"]
            }

        # TEST 1: Metadata
        metadata = tool.get_metadata()

        check(
            "TOOL METADATA",
            metadata["name"] == "evaluate_quotations"
            and metadata["read_only"] is True
        )

        # TEST 2: JSON schema
        schema = tool.get_definition()["function"]["parameters"]

        check(
            "AUTOMATIC TOOL SCHEMA",
            len(schema["properties"]) == 9
            and schema["additionalProperties"] is False
            and "budget" in schema["properties"]
            and "delivery_days" in schema["properties"]
        )

        # TEST 3: Incomplete request
        incomplete = execute({
            "product_name": "office chairs",
            "quantity": 25
        })

        check(
            "INCOMPLETE PROCUREMENT REQUEST",
            incomplete["status"] == "CLARIFICATION_REQUIRED"
        )

        # TEST 4: Unknown product
        unknown = execute({
            **laptop_request,
            "product_name": "gaming console"
        })

        check(
            "UNKNOWN PRODUCT",
            unknown["status"] == "NOT_FOUND"
        )

        # TEST 5: Ambiguous product
        ambiguous = execute({
            **laptop_request,
            "product_name": "network"
        })

        check(
            "AMBIGUOUS PRODUCT",
            ambiguous["status"] in {
                "CLARIFICATION_REQUIRED",
                "AMBIGUOUS"
            }
        )

        # TEST 6: Laptop evaluation
        laptop_data = execute(laptop_request)

        check(
            "NO ELIGIBLE LAPTOP QUOTATIONS",
            laptop_data["status"] == "NO_ELIGIBLE_QUOTATIONS"
            and laptop_data["summary"]["total_quotations"] == 3
            and laptop_data["summary"]["eligible_quotations"] == 0
            and laptop_data["summary"]["rejected_quotations"] == 3
        )

        print(json.dumps(laptop_data["summary"], indent=4))

        rejected = laptop_data["rejected_quotations"]

        # TEST 7: Budget enforcement
        check(
            "BUDGET ENFORCEMENT",
            all(
                "BUDGET_EXCEEDED" in rejection_codes(q)
                and Decimal(q["cost"]["total_amount"])
                > Decimal("5000000")
                for q in rejected
            )
        )

        # TEST 8: Delivery deadline
        check(
            "DELIVERY DEADLINE ENFORCEMENT",
            all(
                "DELIVERY_DEADLINE_EXCEEDED"
                in rejection_codes(q)
                for q in rejected
            )
        )

        # TEST 9: Supplier policy
        check(
            "SUPPLIER POLICY ENFORCEMENT",
            all(
                "HIGH_RISK_SUPPLIER" in rejection_codes(q)
                or "UNVERIFIED_SUPPLIER" in rejection_codes(q)
                for q in rejected
            )
        )

        # TEST 10: Desktop evaluation
        desktop_data = execute(desktop_request)

        check(
            "ELIGIBLE DESKTOP QUOTATIONS",
            desktop_data["status"] == "CANDIDATES_FOUND"
            and desktop_data["summary"]["total_quotations"] == 3
            and desktop_data["summary"]["eligible_quotations"] == 2
        )

        eligible = desktop_data["eligible_quotations"]

        print(json.dumps(eligible, indent=4))

        # TEST 11: Financial sorting
        totals = [
            Decimal(q["cost"]["total_amount"])
            for q in eligible
        ]

        check(
            "FINANCIAL SORTING",
            totals == sorted(totals)
            and eligible[0]["quotation_id"] == "QT0004"
            and eligible[1]["quotation_id"] == "QT0006"
        )

        # TEST 12: Financial accuracy
        cost = eligible[0]["cost"]

        check(
            "FINANCIAL ACCURACY",
            Decimal(cost["subtotal"]) == Decimal("325844.50")
            and Decimal(cost["tax_amount"]) == Decimal("58652.01")
            and Decimal(cost["total_amount"]) == Decimal("384496.51")
        )

        # TEST 13: Quantity enforcement
        quantity_data = execute({
            **desktop_request,
            "quantity": 10000,
            "budget": "1000000000"
        })

        check(
            "QUANTITY ENFORCEMENT",
            quantity_data["status"] == "NO_ELIGIBLE_QUOTATIONS"
            and len(quantity_data["rejected_quotations"]) == 3
            and all(
                "INSUFFICIENT_QUANTITY" in rejection_codes(q)
                for q in quantity_data["rejected_quotations"]
            )
        )

        # TEST 14: Warranty enforcement
        warranty_data = execute({
            **desktop_request,
            "minimum_warranty_months": 60
        })

        check(
            "WARRANTY ENFORCEMENT",
            warranty_data["status"] == "NO_ELIGIBLE_QUOTATIONS"
            and len(warranty_data["rejected_quotations"]) == 3
            and all(
                "INSUFFICIENT_WARRANTY" in rejection_codes(q)
                for q in warranty_data["rejected_quotations"]
            )
        )

        # TEST 15: Invalid quantity
        check(
            "INVALID QUANTITY",
            tool.execute({
                **desktop_request,
                "quantity": -10
            })["status"] == "VALIDATION_ERROR"
        )

        # TEST 16: Invalid budget
        check(
            "INVALID BUDGET",
            tool.execute({
                **desktop_request,
                "budget": -500000
            })["status"] == "VALIDATION_ERROR"
        )

        # TEST 17: Unsupported currency
        check(
            "UNSUPPORTED CURRENCY",
            tool.execute({
                **desktop_request,
                "currency": "USD"
            })["status"] == "VALIDATION_ERROR"
        )

        # TEST 18: Unauthorized argument
        check(
            "UNAUTHORIZED ARGUMENT",
            tool.execute({
                **desktop_request,
                "approve_purchase": True
            })["status"] == "VALIDATION_ERROR"
        )

        # TEST 19: JSON execution
        json_data = execute(json.dumps(desktop_request))

        check(
            "JSON ARGUMENT EXECUTION",
            json_data["status"] == "CANDIDATES_FOUND"
        )

        # TEST 20: Additional requirements
        requirements = [
            "Installation required",
            "On-site technical support"
        ]

        additional_data = execute({
            **desktop_request,
            "additional_requirements": requirements
        })

        check(
            "ADDITIONAL REQUIREMENTS",
            additional_data["additional_requirements"]
            == requirements
            and "Additional requirements validation"
            in additional_data["pending_checks"]
        )

        # TEST 21: Human approval
        check(
            "HUMAN APPROVAL SAFEGUARDS",
            all(
                data["human_approval_required"] is True
                and data["purchase_authorized"] is False
                for data in [
                    laptop_data,
                    desktop_data,
                    incomplete,
                    unknown,
                    ambiguous
                ]
            )
        )

        # TEST 22: Pending compliance
        check(
            "PENDING COMPLIANCE CHECKS",
            len(desktop_data["pending_checks"]) > 0
            and desktop_data["evaluation_type"]
            == "PRELIMINARY_QUOTATION_SCREENING"
            and desktop_data["tax_is_estimated"] is True
        )

        print(json.dumps(
            desktop_data["pending_checks"],
            indent=4
        ))

        # TEST 23: Repeatability
        repeated = execute(desktop_request)

        check(
            "REPEATABLE BUSINESS RESULTS",
            repeated == desktop_data
        )

    print("\n" + "=" * 65)
    print("QUOTATION TOOL VERIFICATION SUMMARY")
    print("=" * 65)

    print("Total tests: 23")
    print(f"Passed: {passed}")
    print(f"Failed: {23 - passed}")

    print("\nALL QUOTATION TOOL TESTS PASSED")


if __name__ == "__main__":
    main()
