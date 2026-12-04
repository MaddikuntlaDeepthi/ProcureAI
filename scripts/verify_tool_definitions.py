
import json

from pydantic import ValidationError

from app.tools.base_tool import BaseTool

from app.tools.calculator_tool import CalculatorTool

from app.schemas.tool_arguments import (
    SupplierSearchArguments,
    ProductSearchArguments,
    InvoiceMatchingArguments
)


def display(data):

    print(
        json.dumps(
            data,
            indent=4,
            ensure_ascii=False
        )
    )


def main():

    print("=" * 65)
    print("PROCUREAI - TOOL DEFINITIONS VERIFICATION")
    print("=" * 65)

    tool = CalculatorTool()

    # TEST 1

    print("\nTEST 1: TOOL METADATA")

    metadata = tool.get_metadata()

    display(metadata)

    assert metadata["name"] == (
        "calculate_procurement_cost"
    )

    assert metadata["read_only"] is True

    print("PASSED")

    # TEST 2

    print("\nTEST 2: AUTOMATIC JSON SCHEMA")

    definition = tool.get_definition()

    display(definition)

    assert definition["type"] == "function"

    parameters = definition["function"]["parameters"]

    assert "unit_price" in parameters["properties"]

    assert "quantity" in parameters["properties"]

    assert parameters["additionalProperties"] is False

    print("PASSED")

    # TEST 3

    print("\nTEST 3: VALID DICTIONARY ARGUMENTS")

    result = tool.execute({
        "unit_price": "43247.44",
        "quantity": 100
    })

    display(result)

    assert result["status"] == "SUCCESS"

    assert result["data"]["total_amount"] == (
        "5103197.92"
    )

    print("PASSED")

    # TEST 4

    print("\nTEST 4: VALID JSON ARGUMENTS")

    result = tool.execute(
        '{"unit_price": 43247.44, "quantity": 100}'
    )

    assert result["status"] == "SUCCESS"

    print("PASSED")

    # TEST 5

    print("\nTEST 5: NEGATIVE QUANTITY")

    result = tool.execute({
        "unit_price": 100,
        "quantity": -10
    })

    display(result)

    assert result["status"] == "VALIDATION_ERROR"

    assert result["data"] is None

    print("PASSED")

    # TEST 6

    print("\nTEST 6: UNKNOWN ARGUMENT")

    result = tool.execute({
        "unit_price": 100,
        "quantity": 10,
        "approve_purchase": True
    })

    assert result["status"] == "VALIDATION_ERROR"

    print("PASSED")

    # TEST 7

    print("\nTEST 7: MISSING ARGUMENT")

    result = tool.execute({
        "quantity": 100
    })

    assert result["status"] == "VALIDATION_ERROR"

    print("PASSED")

    # TEST 8

    print("\nTEST 8: MALFORMED JSON")

    result = tool.execute("invalid JSON")

    assert result["status"] == "VALIDATION_ERROR"

    print("PASSED")

    # TEST 9

    print("\nTEST 9: INVALID ARGUMENT TYPE")

    result = tool.execute(123)

    assert result["status"] == "EXECUTION_ERROR"

    print("PASSED")

    # TEST 10

    print("\nTEST 10: SUPPLIER ARGUMENT VALIDATION")

    supplier_args = SupplierSearchArguments(
        city="Hyderabad",
        verified=True,
        min_quality_score=90,
        limit=10
    )

    display(supplier_args.model_dump())

    try:

        SupplierSearchArguments(
            min_quality_score=150
        )

    except ValidationError:

        pass

    else:

        raise AssertionError(
            "Invalid quality score was accepted"
        )

    print("PASSED")

    # TEST 11

    print("\nTEST 11: PRODUCT ARGUMENT VALIDATION")

    product_args = ProductSearchArguments(
        category="IT",
        max_price="50000",
        min_stock=10
    )

    display(
        product_args.model_dump(mode="json")
    )

    try:

        ProductSearchArguments(limit=1000)

    except ValidationError:

        pass

    else:

        raise AssertionError(
            "Invalid limit was accepted"
        )

    print("PASSED")

    # TEST 12

    print("\nTEST 12: INVOICE ID VALIDATION")

    invoice_args = InvoiceMatchingArguments(
        invoice_id="INV0001"
    )

    assert invoice_args.invoice_id == "INV0001"

    try:

        InvoiceMatchingArguments(
            invoice_id="INVALID"
        )

    except ValidationError:

        pass

    else:

        raise AssertionError(
            "Invalid invoice ID was accepted"
        )

    print("PASSED")

    # TEST 13

    print("\nTEST 13: HUMAN APPROVAL REQUIREMENT")

    result = tool.execute({
        "unit_price": 100,
        "quantity": 10
    })

    assert result["data"]["purchase_authorized"] is False

    assert result["data"]["human_approval_required"] is True

    print("PASSED")

    # TEST 14

    print("\nTEST 14: EXECUTION METADATA")

    assert result["execution_time_seconds"] >= 0

    assert result["tool_version"] == "1.0.0"

    assert result["error"] is None

    print("PASSED")

    # TEST 15

    print("\nTEST 15: ABSTRACT CLASS ENFORCEMENT")

    try:

        BaseTool()

    except TypeError:

        pass

    else:

        raise AssertionError(
            "Abstract BaseTool was instantiated"
        )

    print("PASSED")

    print("\n" + "=" * 65)
    print("TOOL DEFINITIONS VERIFICATION SUMMARY")
    print("=" * 65)

    print("Total tests: 15")
    print("Passed: 15")
    print("Failed: 0")

    print("\nALL TOOL DEFINITION TESTS PASSED")


if __name__ == "__main__":

    main()
