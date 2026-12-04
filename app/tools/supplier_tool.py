
from sqlalchemy.orm import Session

from app.tools.base_tool import BaseTool

from app.schemas.tool_arguments import (
    SupplierSearchArguments
)

from app.database.repositories import (
    SupplierRepository
)


class SupplierSearchTool(BaseTool):

    name = "search_suppliers"

    description = (
        "Search the procurement supplier database "
        "using supplier name, city, verification status, "
        "risk level, minimum quality score and minimum "
        "delivery score. Returns supplier records for "
        "procurement analysis. Search results do not "
        "constitute supplier approval."
    )

    args_schema = SupplierSearchArguments

    version = "1.0.0"

    read_only = True


    def __init__(self, db: Session):

        self.repository = SupplierRepository(db)


    def run(
        self,
        name: str | None = None,
        city: str | None = None,
        verified: bool | None = None,
        risk_level: str | None = None,
        min_quality_score: int | None = None,
        min_delivery_score: int | None = None,
        limit: int = 10
    ) -> dict:

        # Retrieve actual supplier records.

        suppliers = self.repository.search(
            name=name,
            city=city,
            verified=verified,
            risk_level=risk_level,
            min_quality_score=min_quality_score,
            min_delivery_score=min_delivery_score,
            limit=limit
        )

        results = []

        # Return only permitted supplier fields.

        for supplier in suppliers:

            supplier_data = {
                "supplier_id": supplier.supplier_id,
                "supplier_name": supplier.supplier_name,
                "city": supplier.city,
                "verified": supplier.verified,
                "risk_level": supplier.risk_level,
                "quality_score": supplier.quality_score,
                "delivery_score": supplier.delivery_score,
                "payment_terms_days":
                    supplier.payment_terms_days
            }

            results.append(supplier_data)

        filters = {
            "name": name,
            "city": city,
            "verified": verified,
            "risk_level": risk_level,
            "min_quality_score": min_quality_score,
            "min_delivery_score": min_delivery_score
        }

        # Remove unused filters.

        applied_filters = {
            key: value
            for key, value in filters.items()
            if value is not None
        }

        return {
            "source": "postgresql",
            "entity": "suppliers",

            "search_status": (
                "RESULTS_FOUND"
                if results
                else "NO_RESULTS_FOUND"
            ),

            "returned_count": len(results),

            "limit": limit,

            "limit_reached": len(results) == limit,

            "applied_filters": applied_filters,

            "suppliers": results,

            "human_approval_required": True,

            "purchase_authorized": False
        }

