
import time

from app.workflows.agent_state import AgentState
from app.services.unified_assistant import (
    UnifiedProcurementAssistant
)


class PolicyAgent:

    VERSION = "1.0.0"

    NAME = "PolicyAgent"

    def __init__(
        self,
        assistant: UnifiedProcurementAssistant
    ):

        self.assistant = assistant

    def execute(self, state: AgentState):

        start = time.perf_counter()

        trace = list(
            state.get("execution_trace", [])
        )

        trace.append("policy_agent")

        metadata = dict(
            state.get("metadata", {})
        )

        safety_flags = {
            "human_approval_required": True,
            "purchase_authorized": False,
            "payment_authorized": False,
            "payment_executed": False
        }

        # Verify security and routing prerequisites.

        if (
            state.get("security_passed") is not True
            or state.get("route") != "policy"
        ):

            return {
                "selected_agent": self.NAME,
                "status": "SECURITY_BLOCKED",
                "answer": (
                    "Policy agent execution was blocked."
                ),
                "sources": [],
                "approval_required": False,
                "approval_status": "NOT_APPLICABLE",
                "execution_trace": trace,
                **safety_flags
            }

        try:

            result = self.assistant.process_request(
                user_request=state["user_request"],
                user_id=state["user_id"],
                role=state["role"],
                mode="policy"
            )

            metadata["policy_agent"] = {
                "version": self.VERSION,
                "execution_route": "POLICY_RAG",
                "latency_seconds": round(
                    time.perf_counter() - start,
                    4
                ),
                "request_id": result.get(
                    "request_id"
                ),
                "rag_metadata": result.get(
                    "metadata", {}
                )
            }

            return {
                "selected_agent": self.NAME,
                "agent_result": result,
                "status": result["status"],
                "answer": result["answer"],
                "sources": result.get(
                    "sources", []
                ),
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
                "POLICY_AGENT_EXECUTION_FAILED"
            )

            return {
                "selected_agent": self.NAME,
                "status": "FAILED",
                "answer": (
                    "Unable to retrieve policy "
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
