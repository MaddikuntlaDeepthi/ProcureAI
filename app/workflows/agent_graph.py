
import uuid

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import interrupt, Command

from app.workflows.agent_state import AgentState

from app.agents.supervisor_agent import SupervisorAgent
from app.agents.policy_agent import PolicyAgent
from app.agents.supplier_agent import SupplierAgent
from app.agents.procurement_agent import ProcurementAgent
from app.agents.invoice_agent import InvoiceAgent

from app.services.unified_assistant import (
    UnifiedProcurementAssistant
)

from app.guardrails.security_manager import SecurityManager
from app.guardrails.data_protection import DataProtection


class ProcurementAgentGraph:

    VERSION = "1.1.0"

    SAFETY_FLAGS = {
        "human_approval_required": True,
        "purchase_authorized": False,
        "payment_authorized": False,
        "payment_executed": False
    }

    def __init__(self, db, checkpointer=None):

        self.db = db

        self.assistant = UnifiedProcurementAssistant(db)

        self.security_manager = SecurityManager()

        self.data_protection = DataProtection()

        self.supervisor = SupervisorAgent()

        self.policy_agent = PolicyAgent(
            self.assistant
        )

        self.supplier_agent = SupplierAgent(
            self.assistant.tool_agent
        )

        self.procurement_agent = ProcurementAgent(
            self.assistant.tool_agent
        )

        self.invoice_agent = InvoiceAgent(
            self.assistant.tool_agent
        )

        self.checkpointer = (
            checkpointer
            if checkpointer is not None
            else InMemorySaver()
        )

        self.graph = self.build_graph()

    # ==================================================
    # PRE-CHECKPOINT SECURITY VALIDATION
    # ==================================================

    def preflight_security(
        self,
        user_request,
        user_id,
        role
    ):

        return self.security_manager.prepare_request(
            user_request=user_request,
            user_id=user_id,
            role=role,
            registered_tools=set(
                self.assistant.registry.list_tools()
            )
        )

    # ==================================================
    # GRAPH SECURITY NODE
    # ==================================================

    def security_node(self, state: AgentState):

        trace = list(
            state.get("execution_trace", [])
        )

        trace.append("security_node")

        # Only sanitized input reaches this node.
        # Revalidate as an additional security layer.

        decision = self.preflight_security(
            user_request=state.get("user_request"),
            user_id=state.get("user_id"),
            role=state.get("role")
        )

        if not decision.allowed:

            return {
                "user_request": "",
                "security_passed": False,
                "security_reason": decision.reason_code,
                "status": "SECURITY_BLOCKED",
                "answer": decision.message,
                "sources": [],
                "approval_required": False,
                "approval_status": "NOT_APPLICABLE",
                "execution_trace": trace,
                **self.SAFETY_FLAGS
            }

        return {
            "request_id": state.get("request_id"),
            "user_request": decision.sanitized_input,
            "security_passed": True,
            "security_reason": "VALIDATED",
            "execution_trace": trace,
            **self.SAFETY_FLAGS
        }

    def after_security(self, state: AgentState):

        if state.get("security_passed") is True:
            return "supervisor"

        return "final_response"

    # ==================================================
    # SUPERVISOR ROUTING
    # ==================================================

    def after_supervisor(self, state: AgentState):

        if state.get("status") == "SECURITY_BLOCKED":
            return "final_response"

        route = state.get("route")

        allowed_routes = {
            "policy",
            "supplier",
            "procurement",
            "invoice",
            "clarification",
            "unsupported"
        }

        if route not in allowed_routes:
            return "clarification"

        return route

    # ==================================================
    # CLARIFICATION NODE
    # ==================================================

    def clarification_node(self, state: AgentState):

        trace = list(
            state.get("execution_trace", [])
        )

        trace.append("clarification_node")

        return {
            "status": "CLARIFICATION_REQUIRED",
            "answer": (
                "Please clarify whether you need "
                "policy information, supplier details, "
                "procurement evaluation or invoice matching."
            ),
            "sources": [],
            "approval_required": False,
            "approval_status": "NOT_APPLICABLE",
            "execution_trace": trace,
            **self.SAFETY_FLAGS
        }

    # ==================================================
    # UNSUPPORTED REQUEST NODE
    # ==================================================

    def unsupported_node(self, state: AgentState):

        trace = list(
            state.get("execution_trace", [])
        )

        trace.append("unsupported_node")

        return {
            "status": "UNSUPPORTED_REQUEST",
            "answer": (
                "This request is outside the "
                "supported procurement capabilities."
            ),
            "sources": [],
            "approval_required": False,
            "approval_status": "NOT_APPLICABLE",
            "execution_trace": trace,
            **self.SAFETY_FLAGS
        }

    # ==================================================
    # AGENT ROUTING
    # ==================================================

    def after_agent(self, state: AgentState):

        if (
            state.get("approval_required") is True
            and state.get("status") == "COMPLETED"
        ):
            return "human_review"

        return "final_response"

    # ==================================================
    # HUMAN-IN-THE-LOOP
    # ==================================================

    def human_review_node(self, state: AgentState):

        decision = interrupt({
            "type": "HUMAN_REVIEW_REQUIRED",
            "request_id": state.get("request_id"),
            "selected_agent": state.get("selected_agent"),
            "answer": state.get("answer"),
            "allowed_decisions": [
                "acknowledge",
                "reject"
            ],
            "financial_authorization": False
        })

        trace = list(
            state.get("execution_trace", [])
        )

        trace.append("human_review_node")

        if (
            isinstance(decision, dict)
            and decision.get("decision") == "acknowledge"
        ):

            review_status = "REVIEW_ACKNOWLEDGED"

            status = "REVIEW_COMPLETED"

        elif (
            isinstance(decision, dict)
            and decision.get("decision") == "reject"
        ):

            review_status = "REJECTED"

            status = "REVIEW_REJECTED"

        else:

            review_status = "INVALID_DECISION"

            status = "REVIEW_REJECTED"

        return {
            "approval_status": review_status,
            "status": status,
            "execution_trace": trace,
            **self.SAFETY_FLAGS
        }

    # ==================================================
    # FINAL RESPONSE
    # ==================================================

    def final_response_node(self, state: AgentState):

        trace = list(
            state.get("execution_trace", [])
        )

        trace.append("final_response_node")

        answer = (
            state.get("answer")
            or "Unable to process the request."
        )

        answer = (
            self.data_protection
            .sanitize_text(answer)
            .sanitized_text
        )

        review_status = state.get(
            "approval_status",
            "NOT_APPLICABLE"
        )

        if review_status == "REVIEW_ACKNOWLEDGED":

            answer += (
                "\n\nHuman review acknowledged. "
                "No purchase or payment was authorized."
            )

        elif review_status in {
            "REJECTED",
            "INVALID_DECISION"
        }:

            answer += (
                "\n\nReview rejected. "
                "No financial action was taken."
            )

        metadata = dict(
            state.get("metadata", {})
        )

        metadata["graph_version"] = self.VERSION

        return {
            "answer": answer,
            "metadata": metadata,
            "execution_trace": trace,
            **self.SAFETY_FLAGS
        }

    # ==================================================
    # BUILD LANGGRAPH WORKFLOW
    # ==================================================

    def build_graph(self):

        builder = StateGraph(AgentState)

        builder.add_node(
            "security",
            self.security_node
        )

        builder.add_node(
            "supervisor",
            self.supervisor.route_request
        )

        builder.add_node(
            "policy",
            self.policy_agent.execute
        )

        builder.add_node(
            "supplier",
            self.supplier_agent.execute
        )

        builder.add_node(
            "procurement",
            self.procurement_agent.execute
        )

        builder.add_node(
            "invoice",
            self.invoice_agent.execute
        )

        builder.add_node(
            "clarification",
            self.clarification_node
        )

        builder.add_node(
            "unsupported",
            self.unsupported_node
        )

        builder.add_node(
            "human_review",
            self.human_review_node
        )

        builder.add_node(
            "final_response",
            self.final_response_node
        )

        builder.add_edge(START, "security")

        builder.add_conditional_edges(
            "security",
            self.after_security,
            {
                "supervisor": "supervisor",
                "final_response": "final_response"
            }
        )

        builder.add_conditional_edges(
            "supervisor",
            self.after_supervisor,
            {
                "policy": "policy",
                "supplier": "supplier",
                "procurement": "procurement",
                "invoice": "invoice",
                "clarification": "clarification",
                "unsupported": "unsupported",
                "final_response": "final_response"
            }
        )

        for agent in [
            "policy",
            "supplier",
            "procurement",
            "invoice"
        ]:

            builder.add_conditional_edges(
                agent,
                self.after_agent,
                {
                    "human_review": "human_review",
                    "final_response": "final_response"
                }
            )

        builder.add_edge(
            "clarification",
            "final_response"
        )

        builder.add_edge(
            "unsupported",
            "final_response"
        )

        builder.add_edge(
            "human_review",
            "final_response"
        )

        builder.add_edge(
            "final_response",
            END
        )

        return builder.compile(
            checkpointer=self.checkpointer
        )

    # ==================================================
    # SECURE REQUEST PROCESSING
    # ==================================================

    def process_request(
        self,
        user_request,
        user_id,
        role
    ):

        # IMPORTANT:
        # Security validation occurs BEFORE graph.invoke().
        # Raw input is never passed into the graph.

        try:

            decision = self.preflight_security(
                user_request=user_request,
                user_id=user_id,
                role=role
            )

        except Exception:

            return self.format_result(
                {
                    "request_id": str(uuid.uuid4()),
                    "status": "FAILED",
                    "answer": (
                        "Unable to validate the request safely."
                    ),
                    "approval_status": "NOT_APPLICABLE",
                    "execution_trace": ["security_node"],
                    "metadata": {
                        "graph_version": self.VERSION,
                        "checkpoint_created": False
                    }
                },
                None
            )

        if not decision.allowed:

            return self.format_result(
                {
                    "request_id": (
                        decision.context.request_id
                        if decision.context is not None
                        else str(uuid.uuid4())
                    ),
                    "status": "SECURITY_BLOCKED",
                    "answer": (
                        self.data_protection
                        .sanitize_text(decision.message)
                        .sanitized_text
                    ),
                    "sources": [],
                    "approval_status": "NOT_APPLICABLE",
                    "execution_trace": ["security_node"],
                    "metadata": {
                        "graph_version": self.VERSION,
                        "security_reason": decision.reason_code,
                        "checkpoint_created": False
                    }
                },
                None
            )

        # Create a workflow only after security validation.

        thread_id = str(uuid.uuid4())

        config = {
            "configurable": {
                "thread_id": thread_id
            },
            "recursion_limit": 20
        }

        initial_state = {
            "request_id": decision.context.request_id,

            # Store sanitized input instead of raw input.
            "user_request": decision.sanitized_input,

            "user_id": user_id,
            "role": role,
            "security_passed": True,
            "security_reason": "VALIDATED",
            "execution_trace": [],
            "metadata": {
                "preflight_security_passed": True
            },
            "errors": [],
            **self.SAFETY_FLAGS
        }

        result = self.graph.invoke(
            initial_state,
            config=config
        )

        return self.format_result(
            result,
            thread_id
        )

    # ==================================================
    # RESUME PERSISTENT HUMAN REVIEW
    # ==================================================

    def resume_review(
        self,
        thread_id,
        decision,
        user_id,
        role
    ):

        config = {
            "configurable": {
                "thread_id": thread_id
            },
            "recursion_limit": 20
        }

        snapshot = self.graph.get_state(config)

        # Only the original workflow owner can
        # acknowledge or reject the review.

        if (
            not snapshot.values
            or snapshot.values.get("user_id") != user_id
            or snapshot.values.get("role") != role
        ):

            return {
                "status": "SECURITY_BLOCKED",
                "answer": "Workflow access denied.",
                **self.SAFETY_FLAGS
            }

        if (
            "human_review" not in snapshot.next
        ):

            return {
                "status": "NO_PENDING_REVIEW",
                "answer": "No pending review was found.",
                **self.SAFETY_FLAGS
            }

        if decision not in (
            "acknowledge",
            "reject"
        ):

            return {
                "status": "INVALID_DECISION",
                "answer": "Invalid review decision.",
                **self.SAFETY_FLAGS
            }

        result = self.graph.invoke(
            Command(
                resume={
                    "decision": decision
                }
            ),
            config=config
        )

        return self.format_result(
            result,
            thread_id
        )

    # ==================================================
    # RESPONSE FORMATTING
    # ==================================================

    def format_result(self, result, thread_id):

        pending = bool(
            result.get("__interrupt__")
        )

        return {
            "thread_id": thread_id,
            "request_id": result.get("request_id"),
            "status": (
                "AWAITING_HUMAN_REVIEW"
                if pending
                else result.get("status", "FAILED")
            ),
            "route": result.get("route"),
            "selected_agent": result.get(
                "selected_agent"
            ),
            "answer": result.get("answer") or "",
            "sources": result.get("sources", []),
            "approval_status": (
                "PENDING"
                if pending
                else result.get(
                    "approval_status",
                    "NOT_APPLICABLE"
                )
            ),
            "execution_trace": result.get(
                "execution_trace", []
            ),
            "metadata": result.get("metadata", {}),
            **self.SAFETY_FLAGS
        }

    # ==================================================
    # RESOURCE MANAGEMENT
    # ==================================================

    def close(self):

        try:
            self.supervisor.close()
        finally:
            self.assistant.close()

    def __enter__(self):

        return self

    def __exit__(
        self,
        exc_type,
        exc_value,
        traceback
    ):

        self.close()
