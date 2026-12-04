
from sqlalchemy.orm import Session

from app.tools.base_tool import BaseTool
from app.schemas.procurement_request import ProcurementRequest
from app.services.quotation_evaluation import QuotationEvaluationService


class QuotationEvaluationTool(BaseTool):

    name = "evaluate_quotations"

    description = (
        "Evaluate supplier quotations using product name, "
        "quantity, budget, currency, delivery deadline, "
        "delivery location and warranty requirements. "
        "Return clarification requirements when information "
        "is missing. Apply deterministic procurement rules. "
        "Candidates require further compliance review "
        "and human approval. This tool does not authorize purchases."
    )

    args_schema = ProcurementRequest
    version = "1.0.0"
    read_only = True

    def __init__(self, db: Session):
        self.service = QuotationEvaluationService(db)

    def run(self, **kwargs) -> dict:

        request = ProcurementRequest.model_validate(kwargs)

        evaluation = self.service.evaluate_request(request)

        return {
            **evaluation,
            "source": "postgresql",
            "evaluation_type": "PRELIMINARY_QUOTATION_SCREENING",
            "tax_is_estimated": True,
            "human_approval_required": True,
            "purchase_authorized": False
        }
