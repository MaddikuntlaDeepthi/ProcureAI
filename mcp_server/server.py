
import json
import os
import logging

from typing import Literal, Optional
from decimal import Decimal

from mcp.server.fastmcp import FastMCP

from app.database.connection import SessionLocal
from app.tools.factory import create_tool_registry
from app.tools.secured_registry import SecuredToolRegistry
from app.guardrails.security_manager import SecurityManager


# MCP uses stdout for protocol messages.
# Application logs must go to stderr.

logging.basicConfig(
    level=logging.WARNING
)


SERVER_VERSION = "1.0.0"

# Local demonstration identity.
# Never accept the caller's role as a tool argument.

MCP_USER_ID = os.getenv(
    "MCP_USER_ID",
    "mcp_local_user"
)

MCP_USER_ROLE = os.getenv(
    "MCP_USER_ROLE",
    "procurement_analyst"
)


mcp = FastMCP(
    "ProcureAI",
    instructions=(
        "ProcureAI provides read-only procurement "
        "intelligence tools. Financial actions require "
        "human approval. No tool authorizes purchases "
        "or executes payments."
    )
)


def execute_secured_tool(
    tool_name: str,
    arguments: dict
) -> dict:

    db = SessionLocal()

    try:

        registry = create_tool_registry(db)

        security_manager = SecurityManager()

        request_text = json.dumps(
            {
                "tool": tool_name,
                "arguments": arguments
            },
            ensure_ascii=False,
            default=str
        )

        decision = security_manager.prepare_request(
            user_request=request_text,
            user_id=MCP_USER_ID,
            role=MCP_USER_ROLE,
            registered_tools=set(
                registry.list_tools()
            )
        )

        if not decision.allowed:

            return {
                "tool_name": tool_name,
                "status": "SECURITY_BLOCKED",
                "data": None,
                "error": {
                    "code": decision.reason_code,
                    "message": decision.message
                }
            }

        secured_registry = SecuredToolRegistry(
            registry=registry,
            security_manager=security_manager,
            context=decision.context
        )

        return secured_registry.execute(
            name=tool_name,
            arguments=arguments
        )

    except Exception:

        return {
            "tool_name": tool_name,
            "status": "EXECUTION_ERROR",
            "data": None,
            "error": {
                "code": "MCP_EXECUTION_FAILED",
                "message": (
                    "Unable to execute the requested tool."
                )
            }
        }

    finally:

        try:
            db.rollback()
        finally:
            db.close()


@mcp.tool()
def search_suppliers(
    name: Optional[str] = None,
    city: Optional[str] = None,
    verified: Optional[bool] = None,
    risk_level: Optional[
        Literal["Low", "Medium", "High"]
    ] = None,
    min_quality_score: Optional[int] = None,
    min_delivery_score: Optional[int] = None,
    limit: int = 10
) -> dict:

    """Search suppliers using verified enterprise records."""

    arguments = {
        "name": name,
        "city": city,
        "verified": verified,
        "risk_level": risk_level,
        "min_quality_score": min_quality_score,
        "min_delivery_score": min_delivery_score,
        "limit": limit
    }

    return execute_secured_tool(
        "search_suppliers",
        arguments
    )


@mcp.tool()
def search_products(
    name: Optional[str] = None,
    category: Optional[str] = None,
    min_price: Optional[str] = None,
    max_price: Optional[str] = None,
    min_stock: Optional[int] = None,
    limit: int = 10
) -> dict:

    """
    Search the product catalog.
    Catalog prices are reference prices,
    not supplier quotations.
    """

    arguments = {
        "name": name,
        "category": category,
        "min_price": min_price,
        "max_price": max_price,
        "min_stock": min_stock,
        "limit": limit
    }

    return execute_secured_tool(
        "search_products",
        arguments
    )


@mcp.tool()
def calculate_procurement_cost(
    unit_price: str,
    quantity: int
) -> dict:

    """
    Calculate estimated procurement cost
    using the existing financial calculation tool.
    Tax is estimated at 18 percent.
    """

    return execute_secured_tool(
        "calculate_procurement_cost",
        {
            "unit_price": unit_price,
            "quantity": quantity
        }
    )


@mcp.tool()
def evaluate_quotations(
    product_name: str,
    quantity: int,
    budget: str,
    currency: Literal["INR"],
    delivery_days: int,
    delivery_location: str,
    verified_suppliers_only: Optional[bool] = None,
    minimum_warranty_months: Optional[int] = None,
    additional_requirements: Optional[list[str]] = None
) -> dict:

    """
    Evaluate supplier quotations against procurement
    requirements. Screening does not authorize purchases.
    """

    arguments = {
        "product_name": product_name,
        "quantity": quantity,
        "budget": budget,
        "currency": currency,
        "delivery_days": delivery_days,
        "delivery_location": delivery_location,
        "verified_suppliers_only": verified_suppliers_only,
        "minimum_warranty_months": minimum_warranty_months,
        "additional_requirements": (
            additional_requirements or []
        )
    }

    return execute_secured_tool(
        "evaluate_quotations",
        arguments
    )


@mcp.tool()
def match_invoice(
    invoice_id: str
) -> dict:

    """
    Perform three-way invoice matching using
    invoice, purchase order and goods receipt records.
    Does not authorize or execute payment.
    """

    return execute_secured_tool(
        "match_invoice",
        {
            "invoice_id": invoice_id
        }
    )


if __name__ == "__main__":

    mcp.run(
        transport="stdio"
    )
