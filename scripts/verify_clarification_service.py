
import json

from decimal import Decimal

from app.schemas.procurement_request import (
    ProcurementRequest
)

from app.services.clarification_service import (
    ClarificationService
)


def display(data):

    print(json.dumps(data, indent=4))


def main():

    print("=" * 65)
    print("PROCUREAI - CLARIFICATION SERVICE VERIFICATION")
    print("=" * 65)

    service = ClarificationService()

    # TEST 1: Incomplete request

    print("\nTEST 1: INCOMPLETE REQUEST")

    existing = ProcurementRequest(
        product_name="office chairs",
        quantity=25
    )

    result = service.analyze(existing)

    display(result)

    assert result["status"] == (
        "CLARIFICATION_REQUIRED"
    )

    assert result["question_count"] == 3
    assert result["can_proceed"] is False

    print("Incomplete request: PASSED")

    # TEST 2: Merge follow-up information

    print("\nTEST 2: FOLLOW-UP INFORMATION MERGING")

    follow_up = ProcurementRequest(
        budget=200000,
        currency="INR",
        delivery_days=10,
        delivery_location="Hyderabad"
    )

    merged = service.merge_requests(
        existing,
        follow_up
    )

    print(merged.model_dump_json(indent=4))

    assert merged.product_name == "office chairs"
    assert merged.quantity == 25
    assert merged.budget == Decimal("200000")
    assert merged.is_complete()

    print("Follow-up merging: PASSED")

    # TEST 3: Complete request

    print("\nTEST 3: COMPLETE REQUEST")

    result = service.analyze(merged)

    display(result)

    assert result["can_proceed"] is True
    assert result["question_count"] == 0

    assert result["status"] == (
        "READY_FOR_EVALUATION"
    )

    print("Complete request: PASSED")

    # TEST 4: Conflicting information

    print("\nTEST 4: CONFLICT DETECTION")

    try:

        service.merge_requests(
            existing,
            ProcurementRequest(quantity=50)
        )

    except ValueError as exc:

        print("Conflict detected:", exc)

    else:

        raise AssertionError(
            "Conflicting quantity was accepted"
        )

    print("Conflict detection: PASSED")

    # TEST 5: Missing currency only

    print("\nTEST 5: CURRENCY CLARIFICATION")

    request = ProcurementRequest(
        product_name="laptops",
        quantity=10,
        budget=500000,
        delivery_days=7,
        delivery_location="Hyderabad"
    )

    result = service.analyze(request)

    display(result)

    assert result["missing_fields"] == ["currency"]
    assert result["question_count"] == 1

    print("Currency clarification: PASSED")

    # TEST 6: Preserve boolean and zero values

    print("\nTEST 6: BOOLEAN AND ZERO VALUES")

    merged = service.merge_requests(
        ProcurementRequest(),
        ProcurementRequest(
            verified_suppliers_only=False,
            minimum_warranty_months=0
        )
    )

    assert merged.verified_suppliers_only is False
    assert merged.minimum_warranty_months == 0

    print("Boolean and zero values: PASSED")

    # TEST 7: Additional requirements

    print("\nTEST 7: ADDITIONAL REQUIREMENTS")

    merged = service.merge_requests(
        ProcurementRequest(
            additional_requirements=[
                "Installation required"
            ]
        ),
        ProcurementRequest(
            additional_requirements=[
                "Installation required",
                "Budget includes tax"
            ]
        )
    )

    assert merged.additional_requirements == [
        "Installation required",
        "Budget includes tax"
    ]

    print("Additional requirements: PASSED")

    # TEST 8: All fields missing

    print("\nTEST 8: EMPTY PROCUREMENT STATE")

    result = service.analyze(
        ProcurementRequest()
    )

    assert len(result["missing_fields"]) == 6
    assert result["question_count"] == 5
    assert result["can_proceed"] is False

    display(result)

    print("Empty procurement state: PASSED")

    # TEST 9: Preserve original request

    print("\nTEST 9: ORIGINAL STATE PRESERVATION")

    assert existing.budget is None
    assert existing.currency is None
    assert existing.quantity == 25

    print("Original state preservation: PASSED")

    print("\n" + "=" * 65)
    print("ALL CLARIFICATION SERVICE TESTS PASSED")
    print("=" * 65)


if __name__ == "__main__":
    main()
