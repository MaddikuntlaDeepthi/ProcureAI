
import json

from sqlalchemy import text

from app.database.connection import SessionLocal

from app.tools.supplier_tool import SupplierSearchTool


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
    print("PROCUREAI - SUPPLIER SEARCH TOOL VERIFICATION")
    print("=" * 65)

    with SessionLocal() as db:

        # Enforce a read-only PostgreSQL transaction.

        db.execute(
            text("SET TRANSACTION READ ONLY")
        )

        tool = SupplierSearchTool(db)

        # TEST 1

        print("\nTEST 1: TOOL METADATA")

        metadata = tool.get_metadata()

        display(metadata)

        assert metadata["name"] == "search_suppliers"

        assert metadata["read_only"] is True

        print("PASSED")

        # TEST 2

        print("\nTEST 2: TOOL JSON SCHEMA")

        definition = tool.get_definition()

        parameters = definition["function"]["parameters"]

        assert "city" in parameters["properties"]

        assert "verified" in parameters["properties"]

        assert "min_quality_score" in parameters["properties"]

        assert parameters["additionalProperties"] is False

        print("PASSED")

        # TEST 3

        print("\nTEST 3: ALL SUPPLIERS")

        result = tool.execute({"limit": 50})

        assert result["status"] == "SUCCESS"

        assert result["data"]["returned_count"] == 10

        print(
            "Total suppliers:",
            result["data"]["returned_count"]
        )

        print("PASSED")

        # TEST 4

        print("\nTEST 4: VERIFIED SUPPLIERS")

        result = tool.execute({
            "verified": True,
            "limit": 50
        })

        assert result["status"] == "SUCCESS"

        suppliers = result["data"]["suppliers"]

        assert len(suppliers) == 8

        assert all(
            supplier["verified"] is True
            for supplier in suppliers
        )

        print("Verified suppliers:", len(suppliers))

        print("PASSED")

        # TEST 5

        print("\nTEST 5: HYDERABAD SUPPLIERS")

        result = tool.execute({
            "city": "Hyderabad"
        })

        assert result["status"] == "SUCCESS"

        suppliers = result["data"]["suppliers"]

        assert len(suppliers) == 2

        assert all(
            supplier["city"].lower() == "hyderabad"
            for supplier in suppliers
        )

        display(suppliers)

        print("PASSED")

        # TEST 6

        print("\nTEST 6: HIGH QUALITY SUPPLIERS")

        result = tool.execute({
            "min_quality_score": 90
        })

        assert result["status"] == "SUCCESS"

        suppliers = result["data"]["suppliers"]

        assert len(suppliers) == 4

        assert all(
            supplier["quality_score"] >= 90
            for supplier in suppliers
        )

        display(suppliers)

        print("PASSED")

        # TEST 7

        print("\nTEST 7: HIGH RISK SUPPLIERS")

        result = tool.execute({
            "risk_level": "High"
        })

        assert result["status"] == "SUCCESS"

        suppliers = result["data"]["suppliers"]

        assert len(suppliers) == 3

        assert all(
            supplier["risk_level"] == "High"
            for supplier in suppliers
        )

        print("High risk suppliers:", len(suppliers))

        print("PASSED")

        # TEST 8

        print("\nTEST 8: MULTIPLE FILTERS")

        result = tool.execute({
            "verified": True,
            "risk_level": "Low",
            "min_quality_score": 90
        })

        assert result["status"] == "SUCCESS"

        suppliers = result["data"]["suppliers"]

        assert len(suppliers) == 2

        assert all(
            supplier["verified"] is True
            and supplier["risk_level"] == "Low"
            and supplier["quality_score"] >= 90
            for supplier in suppliers
        )

        display(result)

        print("PASSED")

        # TEST 9

        print("\nTEST 9: RESULT LIMIT")

        result = tool.execute({
            "limit": 2
        })

        assert result["status"] == "SUCCESS"

        assert result["data"]["returned_count"] == 2

        assert result["data"]["limit_reached"] is True

        print("PASSED")

        # TEST 10

        print("\nTEST 10: NO MATCHING SUPPLIERS")

        result = tool.execute({
            "city": "Nonexistent City"
        })

        assert result["status"] == "SUCCESS"

        assert result["data"]["returned_count"] == 0

        assert result["data"]["search_status"] == (
            "NO_RESULTS_FOUND"
        )

        print("PASSED")

        # TEST 11

        print("\nTEST 11: INVALID QUALITY SCORE")

        result = tool.execute({
            "min_quality_score": 150
        })

        assert result["status"] == "VALIDATION_ERROR"

        assert result["data"] is None

        print("PASSED")

        # TEST 12

        print("\nTEST 12: INVALID RESULT LIMIT")

        result = tool.execute({
            "limit": 1000
        })

        assert result["status"] == "VALIDATION_ERROR"

        print("PASSED")

        # TEST 13

        print("\nTEST 13: UNKNOWN ARGUMENT REJECTION")

        result = tool.execute({
            "delete_suppliers": True
        })

        assert result["status"] == "VALIDATION_ERROR"

        print("PASSED")

        # TEST 14

        print("\nTEST 14: SQL INJECTION-LIKE INPUT")

        result = tool.execute({
            "name": "' OR 1=1 --"
        })

        assert result["status"] == "SUCCESS"

        assert result["data"]["returned_count"] == 0

        print("PASSED")

        # TEST 15

        print("\nTEST 15: DATA MINIMIZATION")

        result = tool.execute({
            "limit": 50
        })

        assert result["status"] == "SUCCESS"

        permitted_fields = {
            "supplier_id",
            "supplier_name",
            "city",
            "verified",
            "risk_level",
            "quality_score",
            "delivery_score",
            "payment_terms_days"
        }

        for supplier in result["data"]["suppliers"]:

            assert set(supplier.keys()) == permitted_fields

            assert "email" not in supplier

        print("PASSED")

        # TEST 16

        print("\nTEST 16: HUMAN APPROVAL REQUIREMENT")

        assert result["data"]["purchase_authorized"] is False

        assert result["data"]["human_approval_required"] is True

        print("PASSED")

        # TEST 17

        print("\nTEST 17: JSON ARGUMENT EXECUTION")

        result = tool.execute(
            '{"verified": true, "limit": 3}'
        )

        assert result["status"] == "SUCCESS"

        assert result["data"]["returned_count"] == 3

        print("PASSED")

        # TEST 18

        print("\nTEST 18: DATABASE INTEGRITY")

        result = tool.execute({"limit": 50})

        assert result["status"] == "SUCCESS"

        assert result["data"]["returned_count"] == 10

        print("PASSED")

    print("\n" + "=" * 65)
    print("SUPPLIER SEARCH TOOL VERIFICATION SUMMARY")
    print("=" * 65)

    print("Total tests: 18")
    print("Passed: 18")
    print("Failed: 0")

    print("\nALL SUPPLIER SEARCH TOOL TESTS PASSED")


if __name__ == "__main__":

    main()
