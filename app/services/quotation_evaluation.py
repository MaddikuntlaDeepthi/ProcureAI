
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy.orm import Session

from app.schemas.procurement_request import (
    ProcurementRequest
)

from app.database.repositories.quotation_repository import (
    QuotationRepository
)

from app.services.product_resolution import (
    ProductResolutionService
)

from app.services.clarification_service import (
    ClarificationService
)


TAX_RATE = Decimal("0.18")
RULE_VERSION = "1.0.0"


def money(value):

    return Decimal(str(value)).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )


class QuotationEvaluationService:

    def __init__(self, db: Session):

        self.repository = QuotationRepository(db)

        self.product_resolver = (
            ProductResolutionService(db)
        )

        self.clarification_service = (
            ClarificationService()
        )

    @staticmethod
    def calculate_cost(
        unit_price,
        quantity
    ) -> dict:

        unit_price = money(unit_price)

        subtotal = money(
            unit_price * quantity
        )

        tax_amount = money(
            subtotal * TAX_RATE
        )

        total_amount = money(
            subtotal + tax_amount
        )

        return {
            "unit_price": str(unit_price),
            "quantity": quantity,
            "subtotal": str(subtotal),
            "tax_rate": str(TAX_RATE),
            "tax_amount": str(tax_amount),
            "total_amount": str(total_amount)
        }

    def evaluate_quotation(
        self,
        quotation,
        request: ProcurementRequest
    ) -> dict:

        if not request.is_complete():

            raise ValueError(
                "Procurement request is incomplete"
            )

        supplier = quotation.supplier

        reasons = []

        cost = self.calculate_cost(
            quotation.unit_price,
            request.quantity
        )

        total_amount = Decimal(
            cost["total_amount"]
        )

        # RULE 1: Supplier verification

        if not supplier.verified:

            reasons.append({
                "code": "UNVERIFIED_SUPPLIER",
                "message": (
                    "Supplier is not verified"
                )
            })

        # RULE 2: Supplier risk

        if supplier.risk_level == "High":

            reasons.append({
                "code": "HIGH_RISK_SUPPLIER",
                "message": (
                    "Supplier requires manual risk review"
                )
            })

        # RULE 3: Available quantity

        if (
            quotation.available_quantity
            < request.quantity
        ):

            reasons.append({
                "code": "INSUFFICIENT_QUANTITY",
                "message": (
                    f"Required {request.quantity} units, "
                    f"but only "
                    f"{quotation.available_quantity} "
                    "units are available"
                )
            })

        # RULE 4: Currency and budget

        if quotation.currency != request.currency:

            reasons.append({
                "code": "CURRENCY_MISMATCH",
                "message": (
                    "Quotation currency does not "
                    "match request currency"
                )
            })

        elif total_amount > request.budget:

            excess = money(
                total_amount - request.budget
            )

            reasons.append({
                "code": "BUDGET_EXCEEDED",
                "message": (
                    f"Estimated total exceeds budget "
                    f"by INR {excess}"
                )
            })

        # RULE 5: Delivery deadline

        if (
            quotation.delivery_days
            > request.delivery_days
        ):

            reasons.append({
                "code": "DELIVERY_DEADLINE_EXCEEDED",
                "message": (
                    f"Required delivery within "
                    f"{request.delivery_days} days, "
                    f"but supplier quotes "
                    f"{quotation.delivery_days} days"
                )
            })

        # RULE 6: Warranty

        if (
            request.minimum_warranty_months
            is not None
        ):

            if (
                quotation.warranty_months
                < request.minimum_warranty_months
            ):

                reasons.append({
                    "code": "INSUFFICIENT_WARRANTY",
                    "message": (
                        f"Required warranty: "
                        f"{request.minimum_warranty_months} "
                        "months; "
                        f"offered warranty: "
                        f"{quotation.warranty_months} "
                        "months"
                    )
                })

        return {
            "quotation_id": quotation.quotation_id,
            "supplier_id": supplier.supplier_id,
            "supplier_name": supplier.supplier_name,
            "product_id": quotation.product_id,
            "currency": quotation.currency,

            "status": (
                "REJECTED"
                if reasons
                else "SCREENING_PASSED"
            ),

            "cost": cost,

            "supplier_details": {
                "verified": supplier.verified,
                "risk_level": supplier.risk_level,
                "quality_score": supplier.quality_score,
                "delivery_score": supplier.delivery_score
            },

            "quotation_details": {
                "available_quantity": (
                    quotation.available_quantity
                ),
                "delivery_days": quotation.delivery_days,
                "warranty_months": quotation.warranty_months,
                "payment_terms_days": (
                    quotation.payment_terms_days
                ),
                "validity_days": quotation.validity_days
            },

            "rejection_reasons": reasons,

            "rejection_count": len(reasons),

            "human_approval_required": True
        }

    def evaluate_request(
        self,
        request: ProcurementRequest
    ) -> dict:

        clarification = (
            self.clarification_service.analyze(
                request
            )
        )

        if not clarification["can_proceed"]:

            return {
                "status": "CLARIFICATION_REQUIRED",
                "clarification": clarification,
                "quotation_results": [],
                "human_approval_required": True
            }

        resolution = self.product_resolver.resolve(
            request.product_name
        )

        if resolution.status != "RESOLVED":

            return {
                "status": resolution.status,
                "product_resolution": (
                    resolution.to_dict()
                ),
                "quotation_results": [],
                "human_approval_required": True
            }

        product = resolution.product

        quotations = self.repository.get_by_product(
            product["product_id"]
        )

        results = [
            self.evaluate_quotation(
                quotation,
                request
            )
            for quotation in quotations
        ]

        eligible = [
            result for result in results
            if result["status"] == "SCREENING_PASSED"
        ]

        rejected = [
            result for result in results
            if result["status"] == "REJECTED"
        ]

        # Sort candidates by estimated total cost.
        # This is not the final supplier ranking.

        eligible.sort(
            key=lambda item: (
                Decimal(
                    item["cost"]["total_amount"]
                ),
                item["quotation_details"][
                    "delivery_days"
                ],
                item["quotation_id"]
            )
        )

        if not results:

            status = "NO_QUOTATIONS_FOUND"

        elif not eligible:

            status = "NO_ELIGIBLE_QUOTATIONS"

        else:

            status = "CANDIDATES_FOUND"

        return {
            "status": status,
            "rule_version": RULE_VERSION,

            "procurement_request": (
                request.model_dump(mode="json")
            ),

            "product": product,

            "summary": {
                "total_quotations": len(results),
                "eligible_quotations": len(eligible),
                "rejected_quotations": len(rejected)
            },

            "eligible_quotations": eligible,
            "rejected_quotations": rejected,
            "quotation_results": results,

            "pending_checks": [
                "Delivery location serviceability",
                "Quotation expiry verification",
                "Actual tax and shipping charges",
                "Additional requirements validation",
                "Supplier performance and policy review",
                "Human approval"
            ],

            "additional_requirements": (
                request.additional_requirements
            ),

            "human_approval_required": True,
            "purchase_authorized": False
        }
