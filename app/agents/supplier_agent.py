
import time

from app.workflows.agent_state import AgentState
from app.llm.secure_agent import SecureMultiToolAgent


class SupplierAgent:

    VERSION = "1.0.0"

    NAME = "SupplierAgent"

    ALLOWED_TOOLS = frozenset({
        "search_suppliers",
        "search_products"
    })

    def __init__(
        self,
        secure_agent: SecureMultiToolAgent
    ):

        self.secure_agent = secure_agent

    def execute(self, state: AgentState):

        start = time.perf_counter()

        trace = list(
            state.get("execution_trace", [])
        )

        trace.append("supplier_agent")

        metadata = dict(
            state.get("metadata", {})
        )

        safety_flags = {
            "human_approval_required": True,
            "purchase_authorized": False,
            "payment_authorized": False,
            "payment_executed": False
        }

        # Validate security and routing.

        if (
            state.get("security_passed") is not True
            or state.get("route") != "supplier"
        ):

            return {
                "selected_agent": self.NAME,
                "status": "SECURITY_BLOCKED",
                "answer": (
                    "Supplier agent execution was blocked."
                ),
                "sources": [],
                "approval_required": False,
                "approval_status": "NOT_APPLICABLE",
                "execution_trace": trace,
                **safety_flags
            }

        try:

            # Execute only permitted supplier
            # and product search tools.

            result = self.secure_agent.process_request(
                user_request=state["user_request"],
                user_id=state["user_id"],
                role=state["role"],
                allowed_tools=set(self.ALLOWED_TOOLS)
            )

            metadata["supplier_agent"] = {
                "version": self.VERSION,
                "allowed_tools": sorted(
                    self.ALLOWED_TOOLS
                ),
                "latency_seconds": round(
                    time.perf_counter() - start,
                    4
                ),
                "request_id": result.get(
                    "request_id"
                ),
                "tool_metadata": result.get(
                    "metadata", {}
                )
            }

            return {
                "selected_agent": self.NAME,
                "agent_result": result,
                "status": result["status"],
                "answer": result["response"],
                "sources": [],
                "metadata": metadata,
                "approval_required": False,
                "approval_status": "NOT_APPLICABLE",
                "execution_trace": trace,
                **safety_flags
            }

        except Exception:

            errors = list(
                state.get("errors", [])
            )

            errors.append(
                "SUPPLIER_AGENT_EXECUTION_FAILED"
            )

            return {
                "selected_agent": self.NAME,
                "status": "FAILED",
                "answer": (
                    "Unable to retrieve supplier "
                    "information safely."
                ),
                "sources": [],
                "metadata": metadata,
                "errors": errors,
                "approval_required": False,
                "approval_status": "NOT_APPLICABLE",
                "execution_trace": trace,
                **safety_flags
            }
