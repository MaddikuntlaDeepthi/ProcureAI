
from typing import TypedDict, Literal, Any


AgentRoute = Literal[
    "policy",
    "supplier",
    "procurement",
    "invoice",
    "clarification",
    "unsupported"
]


class AgentState(TypedDict, total=False):

    # Request information
    request_id: str
    user_id: str
    role: str
    user_request: str

    # Security information
    security_passed: bool
    security_reason: str

    # Supervisor routing
    route: AgentRoute
    routing_reason: str

    # Agent execution
    selected_agent: str
    agent_result: dict[str, Any]

    # Procurement information
    procurement_request: dict[str, Any]
    eligible_quotations: list[dict[str, Any]]

    # Response information
    status: str
    answer: str
    sources: list[dict[str, Any]]

    # Human-in-the-loop
    approval_required: bool
    approval_status: str
    approval_feedback: str

    # Financial safety
    human_approval_required: bool
    purchase_authorized: bool
    payment_authorized: bool
    payment_executed: bool

    # Monitoring
    metadata: dict[str, Any]
    execution_trace: list[str]
    errors: list[str]
