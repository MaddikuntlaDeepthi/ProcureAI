
import json
from decimal import Decimal

from app.database.connection import SessionLocal

from app.database.repositories.product_repository import (
    ProductRepository,
)

from app.database.repositories.quotation_repository import (
    QuotationRepository,
)


def display(title, records, repository):

    print("\n" + "=" * 65)
    print(title)
    print("=" * 65)

    print("Total results:", len(records))

    for record in records:

        print(
            json.dumps(
                repository.to_dict(record),
                indent=2
            )
        )


def main():

    with SessionLocal() as db:

        products = ProductRepository(db)

        quotations = QuotationRepository(db)

        print("=" * 65)
        print("PRODUCT AND QUOTATION REPOSITORY VERIFICATION")
        print("=" * 65)

        print("Total products:", products.count())

        print("Total quotations:", quotations.count())

        print("\nPRODUCT CATEGORIES")

        print(products.get_categories())

        display(
            "PRODUCT SEARCH: LAPTOP",
            products.search(name="laptop"),
            products
        )

        display(
            "IT PRODUCTS BELOW OR EQUAL TO INR 50000",
            products.search(
                category="IT",
                max_price=Decimal("50000")
            ),
            products
        )

        laptop_quotations = quotations.get_by_product(
            "PRD001"
        )

        display(
            "BUSINESS LAPTOP QUOTATIONS",
            laptop_quotations,
            quotations
        )

        display(
            "QUOTATIONS WITH AT LEAST 100 LAPTOPS",
            quotations.search(
                product_id="PRD001",
                min_quantity=100
            ),
            quotations
        )

        display(
            "ELIGIBLE LAPTOP QUOTATIONS",
            quotations.get_eligible_quotations(
                product_id="PRD001",
                quantity=100,
                max_delivery_days=7
            ),
            quotations
        )

        print("\n" + "=" * 65)
        print("COST CALCULATION FOR 100 LAPTOPS")
        print("=" * 65)

        for quotation in laptop_quotations:

            if quotation.available_quantity >= 100:

                cost = quotations.calculate_cost(
                    quotation,
                    quantity=100
                )

                print(
                    json.dumps(cost, indent=2)
                )

        # Assertions

        assert products.count() == 20

        assert quotations.count() == 60

        assert len(products.search(name="laptop")) == 1

        assert len(laptop_quotations) == 3

        assert len(
            quotations.get_eligible_quotations(
                product_id="PRD001",
                quantity=100,
                max_delivery_days=7
            )
        ) == 0

        print("\nALL FIVE ASSERTIONS PASSED")

        print("REPOSITORY VERIFICATION COMPLETED")


if __name__ == "__main__":

    main()
