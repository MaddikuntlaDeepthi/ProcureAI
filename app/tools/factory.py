
from sqlalchemy.orm import Session

from app.tools.registry import ToolRegistry

from app.tools.calculator_tool import CalculatorTool

from app.tools.supplier_tool import SupplierSearchTool

from app.tools.product_tool import ProductSearchTool

from app.tools.quotation_tool import QuotationEvaluationTool

from app.tools.invoice_tool import InvoiceMatchingTool


def create_tool_registry(db: Session) -> ToolRegistry:

    registry = ToolRegistry()

    registry.register(
        CalculatorTool()
    )

    registry.register(
        SupplierSearchTool(db)
    )

    registry.register(
        ProductSearchTool(db)
    )

    registry.register(
        QuotationEvaluationTool(db)
    )

    registry.register(
        InvoiceMatchingTool(db)
    )

    return registry
