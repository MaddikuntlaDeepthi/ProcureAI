
import json

from decimal import Decimal

from app.database.connection import SessionLocal

from app.schemas.procurement_request import (
    ProcurementRequest
)

from app.services.quotation_evaluation import (
    QuotationEvaluationService
)


def display(result):

    print(
        json.dumps(
            result,
            indent=4,
            ensure_ascii=False
        )
    )


def main():

    print("=" * 65)
    print("PROCUREAI - QUOTATION EVALUATION VERIFICATION")
    print("=" * 65)

    passed = 0

    with SessionLocal() as db:

        service = QuotationEvaluationService(db)

        # TEST 1: Financial calculation

        print("\nTEST 1: FINANCIAL CALCULATION")

        cost = service.calculate_cost(
            Decimal("43247.44"),
            100
        )

        display(cost)

        assert cost["subtotal"] == "4324744.00"
        assert cost["tax_amount"] == "778453.92"
        assert cost["total_amount"] == "5103197.92"

        passed += 1

        print("Financial calculation: PASSED")

        # TEST 2: Incomplete request

        print("\nTEST 2: INCOMPLETE REQUEST")

        request = ProcurementRequest(
            product_name="laptops",
            quantity=100
        )

        result = service.evaluate_request(request)

        assert (
            result["status"]
            == "CLARIFICATION_REQUIRED"
        )

        assert result["quotation_results"] == []

        passed += 1

        print("Incomplete request: PASSED")

        # TEST 3: Unknown product

        print("\nTEST 3: UNKNOWN PRODUCT")

        request = ProcurementRequest(
            product_name="gaming console",
            quantity=10,
            budget=500000,
            currency="INR",
            delivery_days=10,
            delivery_location="Hyderabad"
        )

        result = service.evaluate_request(request)

        assert result["status"] == "NOT_FOUND"

        passed += 1

        print("Unknown product: PASSED")

        # TEST 4: Ambiguous product

        print("\nTEST 4: AMBIGUOUS PRODUCT")

        request = ProcurementRequest(
            product_name="network",
            quantity=10,
            budget=500000,
            currency="INR",
            delivery_days=10,
            delivery_location="Hyderabad"
        )

        result = service.evaluate_request(request)

        assert (
            result["status"]
            == "CLARIFICATION_REQUIRED"
        )

        assert len(
            result["product_resolution"]["candidates"]
        ) == 2

        passed += 1

        print("Ambiguous product: PASSED")

        # TEST 5: Original laptop request

        print("\nTEST 5: LAPTOP QUOTATION EVALUATION")

        laptop_request = ProcurementRequest(
            product_name="business laptops",
            quantity=100,
            budget=5000000,
            currency="INR",
            delivery_days=7,
            delivery_location="Hyderabad"
        )

        result = service.evaluate_request(
            laptop_request
        )

        display(result)

        assert (
            result["status"]
            == "NO_ELIGIBLE_QUOTATIONS"
        )

        assert (
            result["summary"]["total_quotations"]
            == 3
        )

        assert (
            result["summary"]["eligible_quotations"]
            == 0
        )

        assert (
            result["summary"]["rejected_quotations"]
            == 3
        )

        passed += 1

        print("Laptop evaluation: PASSED")

        # TEST 6: Verify exact rejection reasons

        print("\nTEST 6: REJECTION REASONS")

        quotation = next(
            item
            for item in result["quotation_results"]
            if item["quotation_id"] == "QT0002"
        )

        codes = {
            reason["code"]
            for reason in quotation["rejection_reasons"]
        }

        assert codes == {
            "HIGH_RISK_SUPPLIER",
            "BUDGET_EXCEEDED",
            "DELIVERY_DEADLINE_EXCEEDED"
        }

        passed += 1

        print("Rejection reasons: PASSED")

        # TEST 7: Supplier policy enforcement

        print("\nTEST 7: SUPPLIER POLICY ENFORCEMENT")

        request = ProcurementRequest(
            product_name="laptops",
            quantity=100,
            budget=10000000,
            currency="INR",
            delivery_days=30,
            delivery_location="Hyderabad",
            verified_suppliers_only=False
        )

        result = service.evaluate_request(request)

        assert (
            result["summary"]["eligible_quotations"]
            == 0
        )

        for item in result["quotation_results"]:

            codes = {
                reason["code"]
                for reason in item["rejection_reasons"]
            }

            assert codes.intersection({
                "HIGH_RISK_SUPPLIER",
                "UNVERIFIED_SUPPLIER"
            })

        passed += 1

        print("Supplier policy enforcement: PASSED")

        # TEST 8: Quantity validation

        print("\nTEST 8: QUANTITY VALIDATION")

        request = ProcurementRequest(
            product_name="laptops",
            quantity=2000,
            budget=200000000,
            currency="INR",
            delivery_days=30,
            delivery_location="Hyderabad"
        )

        result = service.evaluate_request(request)

        for item in result["quotation_results"]:

            codes = {
                reason["code"]
                for reason in item["rejection_reasons"]
            }

            assert "INSUFFICIENT_QUANTITY" in codes

        passed += 1

        print("Quantity validation: PASSED")

        # TEST 9: Warranty validation

        print("\nTEST 9: WARRANTY VALIDATION")

        request = ProcurementRequest(
            product_name="laptops",
            quantity=10,
            budget=10000000,
            currency="INR",
            delivery_days=30,
            delivery_location="Hyderabad",
            minimum_warranty_months=60
        )

        result = service.evaluate_request(request)

        for item in result["quotation_results"]:

            codes = {
                reason["code"]
                for reason in item["rejection_reasons"]
            }

            assert "INSUFFICIENT_WARRANTY" in codes

        passed += 1

        print("Warranty validation: PASSED")

        # TEST 10: Find an eligible quotation
        # using the existing synthetic catalog

        print("\nTEST 10: ELIGIBLE QUOTATION DISCOVERY")

        products = (
            service.product_resolver.repository.get_all(
                limit=100
            )
        )

        successful_result = None

        for product in products:

            request = ProcurementRequest(
                product_name=product.product_name,
                quantity=1,
                budget=10000000,
                currency="INR",
                delivery_days=30,
                delivery_location="Hyderabad"
            )

            result = service.evaluate_request(
                request
            )

            if result["status"] == "CANDIDATES_FOUND":

                successful_result = result
                break

        assert successful_result is not None

        assert (
            successful_result["summary"][
                "eligible_quotations"
            ] > 0
        )

        print(
            "Product:",
            successful_result["product"]["product_name"]
        )

        display(
            successful_result["eligible_quotations"]
        )

        passed += 1

        print("Eligible quotation discovery: PASSED")

        # TEST 11: Candidate sorting

        print("\nTEST 11: CANDIDATE SORTING")

        totals = [
            Decimal(item["cost"]["total_amount"])
            for item in successful_result[
                "eligible_quotations"
            ]
        ]

        assert totals == sorted(totals)

        passed += 1

        print("Candidate sorting: PASSED")

        # TEST 12: Human approval enforcement

        print("\nTEST 12: HUMAN APPROVAL ENFORCEMENT")

        assert (
            successful_result[
                "human_approval_required"
            ] is True
        )

        assert (
            successful_result["purchase_authorized"]
            is False
        )

        for item in successful_result[
            "eligible_quotations"
        ]:

            assert (
                item["human_approval_required"]
                is True
            )

        passed += 1

        print("Human approval enforcement: PASSED")

    print("\n" + "=" * 65)
    print("QUOTATION EVALUATION SUMMARY")
    print("=" * 65)

    print("Total tests: 12")
    print("Passed:", passed)
    print("Failed:", 12 - passed)

    print(
        "\nALL QUOTATION EVALUATION TESTS PASSED"
    )


if __name__ == "__main__":
    main()
