
import json

from sqlalchemy import text

from app.database.connection import SessionLocal

from app.tools.registry import ToolRegistry

from app.tools.factory import create_tool_registry

from app.tools.calculator_tool import CalculatorTool


def main():

    print("=" * 65)
    print("PROCUREAI - CENTRAL TOOL REGISTRY VERIFICATION")
    print("=" * 65)

    passed = 0

    def check(name, condition):

        nonlocal passed

        print(f"\nTEST {passed + 1}: {name}")

        assert condition, f"FAILED: {name}"

        passed += 1

        print("PASSED")

    def raises(expected_error, operation):

        try:
            operation()

        except expected_error:
            return True

        return False

    # TEST 1

    empty_registry = ToolRegistry()

    check(
        "EMPTY REGISTRY",
        empty_registry.count() == 0
        and empty_registry.list_tools() == []
    )

    # TEST 2

    empty_registry.register(CalculatorTool())

    check(
        "SINGLE TOOL REGISTRATION",
        empty_registry.count() == 1
        and empty_registry.has_tool(
            "calculate_procurement_cost"
        )
    )

    # TEST 3

    check(
        "DUPLICATE REGISTRATION REJECTION",
        raises(
            ValueError,
            lambda: empty_registry.register(
                CalculatorTool()
            )
        )
    )

    # TEST 4

    check(
        "INVALID TOOL TYPE REJECTION",
        raises(
            TypeError,
            lambda: empty_registry.register("invalid")
        )
    )

    # TEST 5

    invalid_tool = CalculatorTool()
    invalid_tool.name = "invalid tool name"

    check(
        "INVALID TOOL NAME REJECTION",
        raises(
            ValueError,
            lambda: empty_registry.register(invalid_tool)
        )
    )

    # TEST 6

    write_tool = CalculatorTool()
    write_tool.name = "write_tool"
    write_tool.read_only = False

    check(
        "NON READ-ONLY TOOL REJECTION",
        raises(
            ValueError,
            lambda: empty_registry.register(write_tool)
        )
    )

    with SessionLocal() as db:

        db.execute(text("SET TRANSACTION READ ONLY"))

        registry = create_tool_registry(db)

        expected_tools = {
            "calculate_procurement_cost",
            "search_suppliers",
            "search_products",
            "evaluate_quotations",
            "match_invoice"
        }

        # TEST 7

        check(
            "FACTORY REGISTRATION",
            registry.count() == 5
        )

        # TEST 8

        check(
            "REGISTERED TOOL NAMES",
            set(registry.list_tools()) == expected_tools
        )

        print(json.dumps(
            registry.list_tools(),
            indent=4
        ))

        # TEST 9

        check(
            "TOOL RETRIEVAL",
            registry.get_tool(
                "search_products"
            ).name == "search_products"
        )

        # TEST 10

        check(
            "UNKNOWN TOOL LOOKUP",
            raises(
                LookupError,
                lambda: registry.get_tool("unknown_tool")
            )
        )

        # TEST 11

        definitions = registry.get_definitions()

        check(
            "AUTOMATIC TOOL DEFINITIONS",
            len(definitions) == 5
            and {
                item["function"]["name"]
                for item in definitions
            } == expected_tools
            and all(
                item["type"] == "function"
                for item in definitions
            )
        )

        # TEST 12

        metadata = registry.get_metadata()

        check(
            "TOOL METADATA COLLECTION",
            len(metadata) == 5
            and all(
                item["read_only"] is True
                for item in metadata
            )
        )

        print(json.dumps(metadata, indent=4))

        # TEST 13

        allowed = {
            "search_products",
            "search_suppliers"
        }

        restricted_definitions = (
            registry.get_definitions(
                allowed_tools=allowed
            )
        )

        check(
            "FILTERED TOOL DISCOVERY",
            {
                item["function"]["name"]
                for item in restricted_definitions
            } == allowed
        )

        # TEST 14

        cost = registry.execute(
            "calculate_procurement_cost",
            {
                "unit_price": "43247.44",
                "quantity": 100
            }
        )

        check(
            "CALCULATOR TOOL DISPATCH",
            cost["status"] == "SUCCESS"
            and cost["data"]["total_amount"]
            == "5103197.92"
        )

        # TEST 15

        suppliers = registry.execute(
            "search_suppliers",
            {
                "verified": True,
                "risk_level": "Low"
            }
        )

        check(
            "SUPPLIER TOOL DISPATCH",
            suppliers["status"] == "SUCCESS"
            and suppliers["data"]["returned_count"] == 2
        )

        # TEST 16

        products = registry.execute(
            "search_products",
            {
                "name": "laptop"
            }
        )

        check(
            "PRODUCT TOOL DISPATCH",
            products["status"] == "SUCCESS"
            and products["data"]["returned_count"] == 1
            and products["data"]["products"][0][
                "product_id"
            ] == "PRD001"
        )

        # TEST 17

        quotation = registry.execute(
            "evaluate_quotations",
            {
                "product_name": "desktop computers",
                "quantity": 10,
                "budget": "500000",
                "currency": "INR",
                "delivery_days": 30,
                "delivery_location": "Hyderabad",
                "verified_suppliers_only": True
            }
        )

        check(
            "QUOTATION TOOL DISPATCH",
            quotation["status"] == "SUCCESS"
            and quotation["data"]["status"]
            == "CANDIDATES_FOUND"
            and quotation["data"]["summary"][
                "eligible_quotations"
            ] == 2
        )

        # TEST 18

        invoice = registry.execute(
            "match_invoice",
            {
                "invoice_id": "INV0002"
            }
        )

        check(
            "INVOICE TOOL DISPATCH",
            invoice["status"] == "SUCCESS"
            and invoice["data"]["status"] == "MATCHED"
        )

        # TEST 19

        unknown = registry.execute(
            "delete_database",
            {}
        )

        check(
            "UNREGISTERED TOOL REJECTION",
            unknown["status"] == "REGISTRY_ERROR"
            and unknown["error"]["code"]
            == "TOOL_NOT_FOUND"
        )

        print(json.dumps(unknown, indent=4))

        # TEST 20

        invalid_name = registry.execute(
            123,
            {}
        )

        check(
            "INVALID EXECUTION NAME",
            invalid_name["status"] == "REGISTRY_ERROR"
            and invalid_name["error"]["code"]
            == "INVALID_TOOL_NAME"
        )

        # TEST 21

        restricted = registry.execute(
            "match_invoice",
            {"invoice_id": "INV0002"},
            allowed_tools=allowed
        )

        check(
            "DISALLOWED TOOL EXECUTION",
            restricted["status"] == "REGISTRY_ERROR"
            and restricted["error"]["code"]
            == "TOOL_NOT_ALLOWED"
        )

        print(json.dumps(restricted, indent=4))

        # TEST 22

        permitted = registry.execute(
            "search_products",
            {"name": "laptop"},
            allowed_tools=allowed
        )

        check(
            "ALLOWED TOOL EXECUTION",
            permitted["status"] == "SUCCESS"
        )

        # TEST 23

        invalid_arguments = registry.execute(
            "calculate_procurement_cost",
            {
                "unit_price": 1000,
                "quantity": -5
            }
        )

        check(
            "ARGUMENT VALIDATION PROPAGATION",
            invalid_arguments["status"]
            == "VALIDATION_ERROR"
        )

        # TEST 24

        json_result = registry.execute(
            "match_invoice",
            '{"invoice_id":"INV0002"}'
        )

        check(
            "JSON ARGUMENT EXECUTION",
            json_result["status"] == "SUCCESS"
            and json_result["data"]["status"] == "MATCHED"
        )

        # TEST 25

        check(
            "FINANCIAL AUTHORIZATION SAFEGUARDS",
            all(
                result["data"]["purchase_authorized"]
                is False
                for result in [
                    cost,
                    suppliers,
                    products,
                    quotation
                ]
            )
            and invoice["data"]["payment_authorized"]
            is False
            and invoice["data"]["payment_executed"]
            is False
        )

        # TEST 26

        second_registry = create_tool_registry(db)

        check(
            "INDEPENDENT REGISTRY INSTANCES",
            second_registry is not registry
            and second_registry.count() == 5
            and second_registry.get_tool("search_products")
            is not registry.get_tool("search_products")
        )

        # TEST 27

        check(
            "JSON SERIALIZABLE TOOL DEFINITIONS",
            len(json.dumps(
                definitions,
                allow_nan=False
            )) > 0
        )

        # TEST 28

        blocked = registry.execute(
            "search_products",
            {},
            allowed_tools=set()
        )

        check(
            "EMPTY ALLOWLIST DENIES ALL TOOLS",
            registry.get_definitions(
                allowed_tools=set()
            ) == []
            and blocked["status"] == "REGISTRY_ERROR"
            and blocked["error"]["code"]
            == "TOOL_NOT_ALLOWED"
        )

    print("\n" + "=" * 65)
    print("CENTRAL TOOL REGISTRY VERIFICATION SUMMARY")
    print("=" * 65)

    print("Registered tools: 5")
    print("Total tests: 28")
    print(f"Passed: {passed}")
    print(f"Failed: {28 - passed}")

    print("\nALL TOOL REGISTRY TESTS PASSED")


if __name__ == "__main__":
    main()
