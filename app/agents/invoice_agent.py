
import time

from app.workflows.agent_state import AgentState
from app.llm.secure_agent import SecureMultiToolAgent


class InvoiceAgent:

    VERSION = "1.1.0"

    NAME = "InvoiceAgent"

    ALLOWED_TOOLS = frozenset({
        "match_invoice"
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

        trace.append("invoice_agent")

        metadata = dict(
            state.get("metadata", {})
        )

        safety_flags = {
            "human_approval_required": True,
            "purchase_authorized": False,
            "payment_authorized": False,
            "payment_executed": False
        }

        # Validate security and routing prerequisites.

        if (
            state.get("security_passed") is not True
            or state.get("route") != "invoice"
        ):

            return {
                "selected_agent": self.NAME,
                "status": "SECURITY_BLOCKED",
                "answer": (
                    "Invoice agent execution was blocked."
                ),
                "sources": [],
                "approval_required": False,
                "approval_status": "NOT_APPLICABLE",
                "execution_trace": trace,
                **safety_flags
            }

        try:

            # Enable deterministic invoice responses.
            # Existing role permissions remain enforced.

            result = self.secure_agent.process_request(
                user_request=state["user_request"],
                user_id=state["user_id"],
                role=state["role"],
                allowed_tools=set(self.ALLOWED_TOOLS),
                deterministic_invoice=True
            )

            tool_metadata = result.get(
                "metadata", {}
            )

            # Require verified deterministic response mode
            # for completed invoice matching requests.

            if (
                result["status"] == "COMPLETED"
                and tool_metadata.get("response_mode")
                != "DETERMINISTIC_INVOICE"
            ):

                raise ValueError(
                    "Deterministic invoice response required"
                )

            # Review is based on validated business outcomes,
            # rather than merely counting tool calls.

            review_required = (
                result["status"] == "COMPLETED"
                and tool_metadata.get("response_mode")
                == "DETERMINISTIC_INVOICE"
                and tool_metadata.get(
                    "invoice_review_required"
                ) is True
            )

            metadata["invoice_agent"] = {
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
                "tool_metadata": tool_metadata
            }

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
                "INVOICE_AGENT_EXECUTION_FAILED"
            )

            return {
                "selected_agent": self.NAME,
                "status": "FAILED",
                "answer": (
                    "Unable to validate the "
                    "invoice safely."
                ),
                "sources": [],
                "metadata": metadata,
                "errors": errors,
                "approval_required": False,
                "approval_status": "NOT_APPLICABLE",
                "execution_trace": trace,
                **safety_flags
            }
