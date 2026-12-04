
"""
ProcureAI - Enterprise Agentic AI Copilot.
"""

from copy import deepcopy
from datetime import datetime, timezone
from uuid import uuid4

import streamlit as st

from frontend.api_client import (
    ProcureAIAPIClient,
    APIClientError,
)

from frontend.components.cards import (
    page_header,
    copilot_banner,
    security_panel,
    app_footer,
)

from frontend.components.status_badges import (
    status_badge,
    financial_safety_badges,
)

from frontend.utils.formatters import (
    format_agent_name,
    format_latency,
    format_tokens,
    format_status,
)
from frontend.components.response_renderer import render_ai_response

PAGE_VERSION = "1.0.0"

CHAT_KEY = "procureai_chat_history"
MONITORING_KEY = "procureai_monitoring_history"
REVIEW_KEY = "procureai_pending_reviews"

MAX_CHAT_MESSAGES = 60
MAX_MONITORING_RECORDS = 100
MAX_PENDING_REVIEWS = 100


# =========================================================
# 01. SUGGESTED PROCUREMENT QUESTIONS
# =========================================================

SUGGESTED_PROMPTS = {

    "Supplier Intelligence": (
        "Find verified suppliers in Hyderabad."
    ),

    "Procurement Analysis": (
        "Evaluate quotations for 10 desktop computers "
        "with a budget of INR 500000, delivery within "
        "25 days to Hyderabad, using verified suppliers."
    ),

    "Policy Assistant": (
        "What are the supplier eligibility requirements "
        "under procurement policy POL001?"
    ),

    "Invoice Intelligence": (
        "Perform three-way invoice matching for INV0002."
    ),
}


# =========================================================
# 02. SESSION STATE INITIALIZATION
# =========================================================

def initialize_copilot_state() -> None:

    defaults = {
        CHAT_KEY: [],
        MONITORING_KEY: [],
        REVIEW_KEY: {},
    }

    for key, value in defaults.items():

        if key not in st.session_state:

            st.session_state[key] = deepcopy(value)


def utc_timestamp() -> str:

    return datetime.now(
        timezone.utc
    ).isoformat()


# =========================================================
# 03. RESPONSE SAFETY VALIDATION
# =========================================================

def validate_assistant_result(
    result: dict,
) -> bool:

    if not isinstance(result, dict):
        return False

    if not isinstance(
        result.get("status"), str
    ):
        return False

    if not isinstance(
        result.get("answer"), str
    ):
        return False

    if not isinstance(
        result.get("metadata", {}), dict
    ):
        return False

    if not isinstance(
        result.get("sources", []), list
    ):
        return False

    if not isinstance(
        result.get("execution_trace", []), list
    ):
        return False

    if result.get("human_approval_required") is not True:
        return False

    for field in (
        "purchase_authorized",
        "payment_authorized",
        "payment_executed",
    ):

        if result.get(field) is not False:
            return False

    if result["status"] == "AWAITING_HUMAN_REVIEW":

        thread_id = result.get("thread_id")

        if not isinstance(thread_id, str) or not thread_id:
            return False

    return True


# =========================================================
# 04. CONVERSATION HISTORY
# =========================================================

def add_chat_message(
    role: str,
    content: str,
    result: dict | None = None,
) -> None:

    message = {
        "message_id": str(uuid4()),
        "role": role,
        "content": content,
        "timestamp": utc_timestamp(),
    }

    if result is not None:

        message["result"] = deepcopy(result)

    history = st.session_state[CHAT_KEY]

    history.append(message)

    st.session_state[CHAT_KEY] = (
        history[-MAX_CHAT_MESSAGES:]
    )


# =========================================================
# 05. AI MONITORING RECORDS
# =========================================================

def build_monitoring_record(
    result: dict,
) -> dict:

    return {
        "timestamp": utc_timestamp(),
        "request_id": result.get("request_id"),
        "thread_id": result.get("thread_id"),
        "status": result.get("status"),
        "route": result.get("route"),
        "selected_agent": result.get("selected_agent"),
        "metadata": deepcopy(
            result.get("metadata", {})
        ),
        "execution_trace": deepcopy(
            result.get("execution_trace", [])
        ),
        "source_count": len(
            result.get("sources", [])
        ),
        "human_review_pending": (
            result.get("status")
            == "AWAITING_HUMAN_REVIEW"
        ),
    }


def store_monitoring_record(
    result: dict,
) -> None:

    records = st.session_state[MONITORING_KEY]

    records.append(
        build_monitoring_record(result)
    )

    st.session_state[MONITORING_KEY] = (
        records[-MAX_MONITORING_RECORDS:]
    )


# =========================================================
# 06. HUMAN REVIEW QUEUE
# =========================================================

def build_review_record(
    result: dict,
) -> dict | None:

    if result.get("status") != "AWAITING_HUMAN_REVIEW":
        return None

    thread_id = result.get("thread_id")

    if not isinstance(thread_id, str) or not thread_id:
        return None

    return {
        "thread_id": thread_id,
        "request_id": result.get("request_id"),
        "selected_agent": result.get("selected_agent"),
        "answer": result.get("answer", ""),
        "approval_status": "PENDING",
        "created_at": utc_timestamp(),
        "financial_authorization": False,
    }


def store_pending_review(
    result: dict,
) -> None:

    record = build_review_record(result)

    if record is None:
        return

    reviews = st.session_state[REVIEW_KEY]

    reviews[record["thread_id"]] = record


# =========================================================
# 07. DOCUMENT CITATIONS
# =========================================================

def render_sources(
    sources: list,
) -> None:

    if not sources:
        return

    with st.expander(
        f"Document citations ({len(sources)})"
    ):

        for index, source in enumerate(
            sources, start=1
        ):

            if not isinstance(source, dict):
                continue

            document = (
                source.get("document_id")
                or source.get("filename")
                or source.get("file_name")
                or "Document reference"
            )

            page = (
                source.get("page_number")
                or source.get("page")
            )

            category = source.get("category")

            st.text(
                f"[{index}] {document}"
            )

            if page is not None:

                st.caption(f"Page: {page}")

            if category:

                st.caption(
                    f"Category: {format_status(category)}"
                )


# =========================================================
# 08. AGENT EXECUTION TRACE
# =========================================================

def render_execution_trace(
    trace: list,
) -> None:

    if not trace:
        return

    with st.expander(
        "Agent execution trace"
    ):

        for index, stage in enumerate(
            trace, start=1
        ):

            if not isinstance(stage, str):
                continue

            st.text(
                f"{index}. {format_agent_name(stage)}"
            )

        st.caption(
            "Recorded workflow stages. "
            "A recorded stage does not independently "
            "prove successful execution."
        )


# =========================================================
# 09. EXECUTION METADATA
# =========================================================

def collect_usage_metrics(
    metadata: dict,
) -> dict:

    usage = {}

    fields = (
        "input_tokens",
        "output_tokens",
        "total_tokens",
        "latency_seconds",
        "tool_calls",
    )

    for field in fields:

        value = metadata.get(field)

        if type(value) in (int, float):

            usage[field] = value

    return usage


def render_execution_metadata(
    result: dict,
) -> None:

    metadata = result.get("metadata", {})

    with st.expander("AI execution details"):

        st.caption(
            "Selected agent: "
            + format_agent_name(
                result.get("selected_agent")
            )
        )

        st.caption(
            "Route: "
            + format_status(
                result.get("route")
            )
        )

        usage = collect_usage_metrics(metadata)

        if usage:

            columns = st.columns(3)

            columns[0].metric(
                "Input tokens",
                format_tokens(
                    usage.get("input_tokens")
                ),
            )

            columns[1].metric(
                "Output tokens",
                format_tokens(
                    usage.get("output_tokens")
                ),
            )

            columns[2].metric(
                "Latency",
                format_latency(
                    usage.get("latency_seconds")
                ),
            )

        else:

            st.caption(
                "Execution metrics are available "
                "in the detailed metadata below "
                "when reported by the backend."
            )

        st.json(
            metadata,
            expanded=False,
        )

        if result.get("request_id"):

            st.caption(
                "Request ID: "
                + str(result["request_id"])
            )


# =========================================================
# 10. ASSISTANT RESPONSE RENDERING
# =========================================================

def render_assistant_result(
    result: dict,
) -> None:

    status_badge(
        result.get("status", "UNKNOWN")
    )

    render_sources(
        result.get("sources", [])
    )

    render_execution_trace(
        result.get("execution_trace", [])
    )

    render_execution_metadata(result)

    if result.get("status") == "AWAITING_HUMAN_REVIEW":

        thread_id = result.get("thread_id")

        review = st.session_state[REVIEW_KEY].get(
            thread_id
        )

        if (
            review
            and review.get("approval_status") == "PENDING"
        ):

            st.warning(
                "Human review is required. "
                "Open the Review Center to acknowledge "
                "or reject this recommendation."
            )

            st.caption(
                f"Review thread: {thread_id}"
            )

        else:

            st.caption(
                "This response previously requested "
                "human review. Check the Review Center "
                "for its current status."
            )

    with st.expander("Financial safety controls"):

        financial_safety_badges(result)


# =========================================================
# 11. CONVERSATION RENDERING
# =========================================================

def render_chat_history() -> None:

    for message in st.session_state[CHAT_KEY]:

        role = message.get("role", "assistant")

        if role not in ("user", "assistant"):
            continue

        with st.chat_message(role):

            content = message.get("content", "")

            if role == "assistant":

                render_ai_response(content)

            else:

                st.text(content)

            result = message.get("result")

            if isinstance(result, dict):

                render_assistant_result(result)


# =========================================================
# 12. SUGGESTED QUESTION CARDS
# =========================================================

def render_suggested_prompts() -> str | None:

    st.caption(
        "Explore procurement intelligence"
    )

    columns = st.columns(2)

    selected_prompt = None

    for index, (label, prompt) in enumerate(
        SUGGESTED_PROMPTS.items()
    ):

        with columns[index % 2]:

            if st.button(
                label,
                key=f"copilot_suggestion_{index}",
                help=prompt,
                width="stretch",
            ):

                selected_prompt = prompt

    return selected_prompt


# =========================================================
# 13. ASSISTANT REQUEST PROCESSING
# =========================================================

def process_assistant_request(
    api_client: ProcureAIAPIClient,
    prompt: str,
) -> None:

    prompt = prompt.strip()

    if not prompt:
        return

    if len(prompt) > 10000:

        st.error(
            "Your request exceeds the maximum "
            "supported length."
        )

        return

    pending_count = sum(
        review.get("approval_status") == "PENDING"
        for review in st.session_state[REVIEW_KEY].values()
    )

    if pending_count >= MAX_PENDING_REVIEWS:

        st.warning(
            "The session review queue is full. "
            "Resolve pending reviews before submitting "
            "another request."
        )

        return

    add_chat_message(
        role="user",
        content=prompt,
    )

    with st.spinner(
        "ProcureAI is processing your request..."
    ):

        try:

            result = api_client.ask_assistant(prompt)

        except APIClientError:

            add_chat_message(
                role="assistant",
                content=(
                    "The assistant request could not "
                    "be confirmed. Check backend "
                    "connectivity before retrying. "
                    "A timed-out request may already "
                    "have been processed."
                ),
            )

            return

    if not validate_assistant_result(result):

        add_chat_message(
            role="assistant",
            content=(
                "The backend response failed "
                "safety validation and was not displayed."
            ),
        )

        return

    store_monitoring_record(result)

    store_pending_review(result)

    add_chat_message(
        role="assistant",
        content=(
            result.get("answer")
            or "No response text was returned."
        ),
        result=result,
    )


# =========================================================
# 14. MAIN COPILOT PAGE
# =========================================================

def render_ai_copilot(
    api_client: ProcureAIAPIClient,
) -> None:

    initialize_copilot_state()

    page_header(
        title="AI Copilot",
        description=(
            "Interact with specialized procurement "
            "agents through natural language."
        ),
        breadcrumb="Workspace / AI Copilot",
    )

    copilot_banner(
        title="ProcureAI Copilot",
        description=(
            "Agentic AI for supplier intelligence, "
            "procurement analysis, policy retrieval "
            "and invoice reconciliation."
        ),
    )

    left, right = st.columns([4, 1])

    with left:

        st.caption(
            "Synthetic enterprise data | "
            "Independent requests | Human oversight"
        )

    with right:

        if st.button(
            "Clear chat",
            key="copilot_clear_chat",
            width="stretch",
        ):

            st.session_state[CHAT_KEY] = []

            st.rerun()

    suggested_prompt = render_suggested_prompts()

    render_chat_history()

    prompt = st.chat_input(
        "Ask ProcureAI about procurement...",
        key="procureai_chat_input",
        max_chars=10000,
    )

    selected_prompt = prompt or suggested_prompt

    if selected_prompt:

        process_assistant_request(
            api_client,
            selected_prompt,
        )

        st.rerun()

    security_panel(
        "AI recommendations are advisory. "
        "Purchase authorization and payment "
        "execution are not supported."
    )

    app_footer()
