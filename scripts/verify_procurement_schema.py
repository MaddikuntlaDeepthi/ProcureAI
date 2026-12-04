
import json

from pydantic import ValidationError

from app.schemas.procurement_request import (
    ProcurementRequest
)


def main():

    print("=" * 65)
    print("PROCUREAI - PROCUREMENT SCHEMA VERIFICATION")
    print("=" * 65)

    # TEST 1: Complete procurement request

    print("\nTEST 1: COMPLETE REQUEST")

    request = ProcurementRequest(
        product_name="Business Laptop",
        quantity=100,
        budget=5000000,
        currency="INR",
        delivery_days=7,
        delivery_location="Hyderabad",
        verified_suppliers_only=True,
        minimum_warranty_months=12
    )

    print(request.model_dump_json(indent=4))

    assert request.is_complete()
    assert request.get_missing_fields() == []

    print("Complete request validation: PASSED")

    # TEST 2: Incomplete procurement request

    print("\nTEST 2: INCOMPLETE REQUEST")

    request = ProcurementRequest(
        product_name="Business Laptop",
        quantity=100
    )

    print(request.model_dump_json(indent=4))

    print(
        "Missing fields:",
        request.get_missing_fields()
    )

    assert not request.is_complete()

    assert request.get_missing_fields() == [
        "budget",
        "currency",
        "delivery_days",
        "delivery_location"
    ]

    print("Missing information detection: PASSED")

    # TEST 3: Invalid input scenarios

    print("\nTEST 3: INVALID INPUT VALIDATION")

    invalid_cases = [
        ("Negative quantity", {"quantity": -100}),
        ("Zero quantity", {"quantity": 0}),
        ("Negative budget", {"budget": -50000}),
        ("Invalid currency", {"currency": "ABC"}),
        ("Negative delivery days", {"delivery_days": -7}),
        ("Empty product name", {"product_name": "   "}),
        ("Invalid quantity type", {"quantity": "hundred"}),
        ("Negative warranty", {"minimum_warranty_months": -12}),
        ("Unexpected field", {"approve_purchase": True}),
        ("Boolean budget", {"budget": True}),
        ("String quantity", {"quantity": "100"}),
        ("String boolean", {"verified_suppliers_only": "true"})
    ]

    for name, data in invalid_cases:

        try:

            ProcurementRequest(**data)

        except ValidationError:

            print(f"{name}: PASSED")

        else:

            raise AssertionError(
                f"Invalid input accepted: {name}"
            )

    # TEST 4: Validate JSON from an LLM

    print("\nTEST 4: LLM JSON VALIDATION")

    llm_output = """
    {
        "product_name": "business laptops",
        "quantity": 100,
        "budget": 5000000,
        "currency": "INR",
        "delivery_days": 7,
        "delivery_location": "Hyderabad"
    }
    """

    request = ProcurementRequest.model_validate_json(
        llm_output
    )

    assert request.is_complete()
    assert request.quantity == 100
    assert request.budget == 5000000
    assert request.verified_suppliers_only is None

    print(request.model_dump_json(indent=4))

    print("LLM JSON validation: PASSED")

    # TEST 5: Currency normalization

    print("\nTEST 5: CURRENCY NORMALIZATION")

    request = ProcurementRequest(currency=" inr ")

    assert request.currency == "INR"

    print("Currency normalization: PASSED")

    # TEST 6: Generate JSON schema

    print("\nTEST 6: JSON SCHEMA GENERATION")

    schema = ProcurementRequest.model_json_schema()

    assert "properties" in schema
    assert schema["additionalProperties"] is False

    print(json.dumps(schema, indent=4))

    print("JSON schema generation: PASSED")

    print("\n" + "=" * 65)
    print("ALL PROCUREMENT SCHEMA VERIFICATION TESTS PASSED")
    print("=" * 65)


if __name__ == "__main__":
    main()
