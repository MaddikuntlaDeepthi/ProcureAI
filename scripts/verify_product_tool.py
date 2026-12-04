
import json

from decimal import Decimal

from sqlalchemy import text

from app.database.connection import SessionLocal

from app.tools.product_tool import ProductSearchTool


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
    print("PROCUREAI - PRODUCT SEARCH TOOL VERIFICATION")
    print("=" * 65)

    with SessionLocal() as db:

        db.execute(
            text("SET TRANSACTION READ ONLY")
        )

        tool = ProductSearchTool(db)

        # TEST 1

        print("\nTEST 1: TOOL METADATA")

        metadata = tool.get_metadata()

        display(metadata)

        assert metadata["name"] == "search_products"

        assert metadata["read_only"] is True

        print("PASSED")

        # TEST 2

        print("\nTEST 2: TOOL JSON SCHEMA")

        definition = tool.get_definition()

        parameters = definition["function"]["parameters"]

        assert "name" in parameters["properties"]

        assert "category" in parameters["properties"]

        assert "min_price" in parameters["properties"]

        assert "max_price" in parameters["properties"]

        assert "min_stock" in parameters["properties"]

        assert parameters["additionalProperties"] is False

        print("PASSED")

        # TEST 3

        print("\nTEST 3: ALL PRODUCTS")

        result = tool.execute({"limit": 50})

        assert result["status"] == "SUCCESS"

        assert result["data"]["returned_count"] == 20

        all_products = result["data"]["products"]

        print("Total products:", len(all_products))

        print("PASSED")

        # TEST 4

        print("\nTEST 4: PRODUCT NAME SEARCH")

        result = tool.execute({
            "name": "Laptop"
        })

        assert result["status"] == "SUCCESS"

        assert result["data"]["returned_count"] == 1

        product = result["data"]["products"][0]

        assert product["product_id"] == "PRD001"

        assert product["product_name"] == "Business Laptop"

        display(product)

        print("PASSED")

        # TEST 5

        print("\nTEST 5: CASE INSENSITIVE SEARCH")

        result = tool.execute({
            "name": "LAPTOP"
        })

        assert result["status"] == "SUCCESS"

        assert result["data"]["returned_count"] == 1

        print("PASSED")

        # TEST 6

        print("\nTEST 6: CATEGORY FILTER")

        result = tool.execute({
            "category": "IT",
            "limit": 50
        })

        assert result["status"] == "SUCCESS"

        products = result["data"]["products"]

        assert len(products) == 10

        assert all(
            product["category"] == "IT"
            for product in products
        )

        print("IT products:", len(products))

        print("PASSED")

        # TEST 7

        print("\nTEST 7: MAXIMUM PRICE FILTER")

        result = tool.execute({
            "max_price": "10000",
            "limit": 50
        })

        assert result["status"] == "SUCCESS"

        products = result["data"]["products"]

        assert len(products) > 0

        assert all(
            Decimal(product["reference_price"]) <= 10000
            for product in products
        )

        display(products)

        print("PASSED")

        # TEST 8

        print("\nTEST 8: PRICE RANGE FILTER")

        result = tool.execute({
            "min_price": "10000",
            "max_price": "50000",
            "limit": 50
        })

        assert result["status"] == "SUCCESS"

        products = result["data"]["products"]

        assert len(products) > 0

        assert all(
            Decimal("10000")
            <= Decimal(product["reference_price"])
            <= Decimal("50000")
            for product in products
        )

        print("Matching products:", len(products))

        print("PASSED")

        # TEST 9

        print("\nTEST 9: MINIMUM STOCK FILTER")

        result = tool.execute({
            "min_stock": 100,
            "limit": 50
        })

        assert result["status"] == "SUCCESS"

        products = result["data"]["products"]

        assert len(products) > 0

        assert all(
            product["stock_quantity"] >= 100
            for product in products
        )

        print("Matching products:", len(products))

        print("PASSED")

        # TEST 10

        print("\nTEST 10: MULTIPLE FILTERS")

        result = tool.execute({
            "category": "IT",
            "max_price": "50000",
            "limit": 50
        })

        assert result["status"] == "SUCCESS"

        products = result["data"]["products"]

        assert len(products) == 9

        assert all(
            product["category"] == "IT"
            and Decimal(product["reference_price"]) <= 50000
            for product in products
        )

        display(result)

        print("PASSED")

        # TEST 11

        print("\nTEST 11: RESULT LIMIT")

        result = tool.execute({
            "limit": 3
        })

        assert result["status"] == "SUCCESS"

        assert result["data"]["returned_count"] == 3

        assert result["data"]["limit_reached"] is True

        print("PASSED")

        # TEST 12

        print("\nTEST 12: NO MATCHING PRODUCTS")

        result = tool.execute({
            "name": "Gaming Console"
        })

        assert result["status"] == "SUCCESS"

        assert result["data"]["returned_count"] == 0

        assert result["data"]["search_status"] == (
            "NO_RESULTS_FOUND"
        )

        print("PASSED")

        # TEST 13

        print("\nTEST 13: NEGATIVE PRICE")

        result = tool.execute({
            "max_price": -100
        })

        assert result["status"] == "VALIDATION_ERROR"

        print("PASSED")

        # TEST 14

        print("\nTEST 14: INVALID PRICE RANGE")

        result = tool.execute({
            "min_price": 50000,
            "max_price": 10000
        })

        assert result["status"] == "VALIDATION_ERROR"

        display(result)

        print("PASSED")

        # TEST 15

        print("\nTEST 15: NEGATIVE STOCK")

        result = tool.execute({
            "min_stock": -10
        })

        assert result["status"] == "VALIDATION_ERROR"

        print("PASSED")

        # TEST 16

        print("\nTEST 16: INVALID LIMIT")

        result = tool.execute({
            "limit": 1000
        })

        assert result["status"] == "VALIDATION_ERROR"

        print("PASSED")

        # TEST 17

        print("\nTEST 17: UNKNOWN ARGUMENT")

        result = tool.execute({
            "delete_products": True
        })

        assert result["status"] == "VALIDATION_ERROR"

        print("PASSED")

        # TEST 18

        print("\nTEST 18: SQL INJECTION-LIKE INPUT")

        result = tool.execute({
            "name": "' OR 1=1 --"
        })

        assert result["status"] == "SUCCESS"

        assert result["data"]["returned_count"] == 0

        print("PASSED")

        # TEST 19

        print("\nTEST 19: JSON ARGUMENT EXECUTION")

        result = tool.execute(
            '{"category":"IT","limit":2}'
        )

        assert result["status"] == "SUCCESS"

        assert result["data"]["returned_count"] == 2

        print("PASSED")

        # TEST 20

        print("\nTEST 20: FINANCIAL SERIALIZATION")

        result = tool.execute({
            "name": "Laptop"
        })

        assert result["status"] == "SUCCESS"

        product = result["data"]["products"][0]

        assert isinstance(
            product["reference_price"],
            str
        )

        assert Decimal(
            product["reference_price"]
        ) == Decimal("45000")

        print("PASSED")

        # TEST 21

        print("\nTEST 21: BUSINESS SAFETY FLAGS")

        assert result["data"]["price_type"] == (
            "REFERENCE_PRICE"
        )

        assert result["data"][
            "supplier_availability_confirmed"
        ] is False

        assert result["data"][
            "human_approval_required"
        ] is True

        assert result["data"][
            "purchase_authorized"
        ] is False

        print("PASSED")

        # TEST 22

        print("\nTEST 22: DATABASE INTEGRITY")

        result = tool.execute({"limit": 50})

        assert result["status"] == "SUCCESS"

        assert result["data"]["products"] == all_products

        print("PASSED")

    print("\n" + "=" * 65)
    print("PRODUCT SEARCH TOOL VERIFICATION SUMMARY")
    print("=" * 65)

    print("Total tests: 22")
    print("Passed: 22")
    print("Failed: 0")

    print("\nALL PRODUCT SEARCH TOOL TESTS PASSED")


if __name__ == "__main__":

    main()
