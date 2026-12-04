
import time

from app.workflows.agent_state import AgentState
from app.llm.secure_agent import SecureMultiToolAgent


class ProcurementAgent:

    VERSION = "1.1.0"

    NAME = "ProcurementAgent"

    ALLOWED_TOOLS = frozenset({
        "search_suppliers",
        "search_products",
        "calculate_procurement_cost",
        "evaluate_quotations"
    })

    def __init__(
        self,
        secure_agent: SecureMultiToolAgent
    ):

        self.secure_agent = secure_agent

    # =================================================
    # EXECUTE PROCUREMENT AGENT
    # =================================================

    def execute(self, state: AgentState):

        start = time.perf_counter()

        trace = list(
            state.get("execution_trace", [])
        )

        trace.append("procurement_agent")

        metadata = dict(
            state.get("metadata", {})
        )

        safety_flags = {
            "human_approval_required": True,
            "purchase_authorized": False,
            "payment_authorized": False,
            "payment_executed": False
        }

        # STEP 1: Validate workflow security.

        if (
            state.get("security_passed") is not True
            or state.get("route") != "procurement"
        ):

            return {
                "selected_agent": self.NAME,
                "status": "SECURITY_BLOCKED",
                "answer": (
                    "Procurement agent execution "
                    "was blocked."
                ),
                "sources": [],
                "approval_required": False,
                "approval_status": "NOT_APPLICABLE",
                "execution_trace": trace,
                **safety_flags
            }

        try:

            # STEP 2: Execute secured procurement tools.

            result = self.secure_agent.process_request(
                user_request=state["user_request"],
                user_id=state["user_id"],
                role=state["role"],
                allowed_tools=set(self.ALLOWED_TOOLS),
                deterministic_procurement=True
            )

            tool_metadata = result.get(
                "metadata", {}
            )

            # STEP 3: Extract trusted business metadata.

            business_status = tool_metadata.get(
                "procurement_business_status"
            )

            response_mode = tool_metadata.get(
                "response_mode"
            )

            # STEP 4: Determine human review requirement.

            review_required = (
                result["status"] == "COMPLETED"
                and response_mode
                == "DETERMINISTIC_PROCUREMENT"
                and business_status
                == "CANDIDATES_FOUND"
                and tool_metadata.get(
                    "procurement_review_required"
                ) is True
            )

            # STEP 5: Record execution metadata.

            metadata["procurement_agent"] = {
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
                "response_mode": response_mode,
                "business_status": business_status,
                "review_required": review_required,
                "tool_metadata": tool_metadata
            }

            # STEP 6: Return protected workflow state.

            return {
                "selected_agent": self.NAME,
                "agent_result": result,
                "status": result["status"],
                "answer": result["response"],
                "sources": [],
                "metadata": metadata,
                "approval_required": review_required,
                "approval_status": (
                    "PENDING"
                    if review_required
                    else "NOT_APPLICABLE"
                ),
                "execution_trace": trace,
                **safety_flags
            }

        except Exception:

            errors = list(
                state.get("errors", [])
            )

            errors.append(
                "PROCUREMENT_AGENT_EXECUTION_FAILED"
            )

            return {
                "selected_agent": self.NAME,
                "status": "FAILED",
                "answer": (
                    "Unable to evaluate the "
                    "procurement request safely."
                ),
                "sources": [],
                "metadata": metadata,
                "errors": errors,
                "approval_required": False,
                "approval_status": "NOT_APPLICABLE",
                "execution_trace": trace,
                **safety_flags
            }
