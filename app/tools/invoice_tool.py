
from sqlalchemy.orm import Session

from app.tools.base_tool import BaseTool

from app.schemas.tool_arguments import (
    InvoiceMatchingArguments
)

from app.services.database_invoice_matching import (
    DatabaseInvoiceMatchingService
)


class InvoiceMatchingTool(BaseTool):

    name = "match_invoice"

    description = (
        "Validate an invoice using three-way matching "
        "between the invoice, purchase order and goods "
        "receipts stored in the procurement database. "
        "Identify quantity, price, tax, supplier, product "
        "and quality discrepancies. Return MATCHED, "
        "ON_HOLD or MISMATCH business outcomes. "
        "Requires an existing invoice ID. "
        "This tool does not authorize or execute payments."
    )

    args_schema = InvoiceMatchingArguments

    version = "1.0.0"

    read_only = True

    def __init__(self, db: Session):

        self.service = DatabaseInvoiceMatchingService(db)

    def run(self, invoice_id: str) -> dict:

        try:

            matching_result = (
                self.service.match_single_invoice(
                    invoice_id
                )
            )

        except LookupError:

            return {
                "source": "postgresql",
                "invoice_id": invoice_id,
                "status": "NOT_FOUND",
                "message": "Invoice not found",
                "payment_recommendation": "DO_NOT_PAY",
                "human_approval_required": True,
                "payment_authorized": False,
                "payment_executed": False
            }

        return {
            **matching_result,

            "source": "postgresql",

            "matching_type": "THREE_WAY_MATCHING",

            "human_approval_required": True,

            "payment_authorized": False,

            "payment_executed": False
        }
