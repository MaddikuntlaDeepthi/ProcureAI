
from decimal import Decimal

from sqlalchemy.orm import Session

from app.tools.base_tool import BaseTool

from app.schemas.tool_arguments import ProductSearchArguments

from app.database.repositories import ProductRepository

from app.services.product_resolution import ProductResolutionService


class ProductSearchTool(BaseTool):

    name = "search_products"

    description = (
        "Search the enterprise product catalog by product "
        "name, category, reference price range and minimum "
        "catalog stock. Supports recognized product aliases "
        "and singular or plural product names. Reference "
        "prices are not supplier quotations. Catalog stock "
        "does not guarantee supplier availability or delivery."
    )

    args_schema = ProductSearchArguments

    version = "1.1.0"

    read_only = True

    def __init__(self, db: Session):

        self.repository = ProductRepository(db)

        self.product_resolver = ProductResolutionService(db)

    def run(
        self,
        name: str | None = None,
        category: str | None = None,
        min_price: Decimal | None = None,
        max_price: Decimal | None = None,
        min_stock: int | None = None,
        limit: int = 10
    ) -> dict:

        original_name = name

        # Resolve recognized product aliases and plural names.

        if name is not None:

            resolution = self.product_resolver.resolve(name)

            if resolution.status == "RESOLVED":

                name = resolution.product["product_name"]

        # Search PostgreSQL using validated filters.

        products = self.repository.search(
            name=name,
            category=category,
            min_price=min_price,
            max_price=max_price,
            min_stock=min_stock,
            limit=limit
        )

        product_records = []

        for product in products:

            product_records.append({
                "product_id": product.product_id,
                "product_name": product.product_name,
                "category": product.category,
                "reference_price": str(
                    product.reference_price
                ),
                "currency": product.currency,
                "stock_quantity": product.stock_quantity
            })

        # Include only filters supplied by the caller.

        applied_filters = {}

        if original_name is not None:
            applied_filters["name"] = original_name

        if category is not None:
            applied_filters["category"] = category

        if min_price is not None:
            applied_filters["min_price"] = str(min_price)

        if max_price is not None:
            applied_filters["max_price"] = str(max_price)

        if min_stock is not None:
            applied_filters["min_stock"] = min_stock

        return {
            "source": "postgresql",
            "entity": "products",

            "search_status": (
                "RESULTS_FOUND"
                if product_records
                else "NO_RESULTS_FOUND"
            ),

            "returned_count": len(product_records),

            "limit": limit,

            "limit_reached": len(product_records) == limit,

            "applied_filters": applied_filters,

            "products": product_records,

            "price_type": "REFERENCE_PRICE",

            "supplier_availability_confirmed": False,

            "human_approval_required": True,

            "purchase_authorized": False
        }
