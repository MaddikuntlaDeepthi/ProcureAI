
from decimal import Decimal, ROUND_HALF_UP

from app.tools.base_tool import BaseTool

from app.schemas.tool_arguments import (
    CostCalculatorArguments
)


class CalculatorTool(BaseTool):

    name = "calculate_procurement_cost"

    description = (
        "Calculate estimated procurement costs in INR "
        "using unit price, quantity and a simulated "
        "18 percent tax rate. "
        "This tool does not authorize purchases."
    )

    args_schema = CostCalculatorArguments

    version = "1.0.0"

    read_only = True


    def run(
        self,
        unit_price: Decimal,
        quantity: int
    ) -> dict:

        tax_rate = Decimal("0.18")

        subtotal = (
            unit_price * quantity
        ).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP
        )

        tax_amount = (
            subtotal * tax_rate
        ).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP
        )

        total_amount = subtotal + tax_amount

        return {
            "unit_price": str(unit_price),
            "quantity": quantity,
            "subtotal": str(subtotal),
            "tax_rate": str(tax_rate),
            "tax_amount": str(tax_amount),
            "total_amount": str(total_amount),
            "currency": "INR",
            "tax_is_estimated": True,
            "human_approval_required": True,
            "purchase_authorized": False
        }
