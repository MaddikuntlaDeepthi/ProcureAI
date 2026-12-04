
"""
ProcureAI - Enterprise Human Review Center.

Session-level review management, LangGraph workflow
resumption, decision confirmation and financial safety.
"""

from copy import deepcopy
from datetime import datetime, timezone
from uuid import UUID

import pandas as pd
import streamlit as st

from frontend.api_client import (
    ProcureAIAPIClient,
    APIClientError,
)

from frontend.components.cards import (
    page_header,
    hero_banner,
    metric_card,
    panel_header,
    security_panel,
    app_footer,
)

from frontend.components.status_badges import (
    status_badge,
    financial_safety_badges,
)

from frontend.components.response_renderer import render_ai_response

from frontend.utils.formatters import (
    format_count,
    format_datetime,
    format_agent_name,
    format_status,
)

from frontend.views.ai_copilot import (
    initialize_copilot_state,
    validate_assistant_result,
    store_monitoring_record,
    REVIEW_KEY,
)


PAGE_VERSION = "1.0.0"

HISTORY_KEY = "procureai_review_history"

SUBMISSION_KEY = "procureai_review_submission"

NOTICE_KEY = "procureai_review_notice"

MAX_REVIEW_HISTORY = 200

VALID_DECISIONS = {
    "acknowledge",
    "reject",
}

EXPECTED_RESULTS = {
    "acknowledge": {
        "status": "REVIEW_COMPLETED",
        "approval_status": "REVIEW_ACKNOWLEDGED",
    },
    "reject": {
        "status": "REVIEW_REJECTED",
        "approval_status": "REJECTED",
    },
}

SAFETY_FLAGS = {
    "human_approval_required": True,
    "purchase_authorized": False,
    "payment_authorized": False,
    "payment_executed": False,
}


# =========================================================
# 01. REVIEW STATE INITIALIZATION
# =========================================================

def initialize_review_state() -> None:

    initialize_copilot_state()

    if HISTORY_KEY not in st.session_state:

        st.session_state[HISTORY_KEY] = []

    if SUBMISSION_KEY not in st.session_state:

        st.session_state[SUBMISSION_KEY] = False

    if NOTICE_KEY not in st.session_state:

        st.session_state[NOTICE_KEY] = None


def utc_timestamp() -> str:

    return datetime.now(
        timezone.utc
    ).isoformat()


# =========================================================
# 02. REVIEW RECORD VALIDATION
# =========================================================

def validate_review_record(record: dict) -> bool:

    if not isinstance(record, dict):
        return False

    thread_id = record.get("thread_id")

    if not isinstance(thread_id, str):
        return False

    try:

        if str(UUID(thread_id)) != thread_id:
            return False

    except (ValueError, TypeError, AttributeError):

        return False

    if record.get("approval_status") != "PENDING":
        return False

    if record.get("financial_authorization") is not False:
        return False

    for field in (
        "request_id",
        "selected_agent",
        "answer",
        "created_at",
    ):

        value = record.get(field)

        if not isinstance(value, str):
            return False

        if not value.strip():
            return False

    try:

        created_at = datetime.fromisoformat(
            record["created_at"]
        )

        if created_at.tzinfo is None:
            return False

    except ValueError:

        return False

    return True


# =========================================================
# 03. BACKEND REVIEW RESPONSE VALIDATION
# =========================================================

def validate_review_response(
    result: dict,
    thread_id: str,
    decision: str,
) -> bool:

    if decision not in VALID_DECISIONS:
        return False

    if not validate_assistant_result(result):
        return False

    if result.get("thread_id") != thread_id:
        return False

    for flag, expected in SAFETY_FLAGS.items():

        if result.get(flag) is not expected:
            return False

    expected_result = EXPECTED_RESULTS[decision]

    if (
        result.get("status")
        != expected_result["status"]
    ):

        return False

    if (
        result.get("approval_status")
        != expected_result["approval_status"]
    ):

        return False

    return True


# =========================================================
# 04. PENDING REVIEW RETRIEVAL
# =========================================================

def get_pending_reviews(
    review_store: dict,
) -> list[dict]:

    if not isinstance(review_store, dict):
        return []

    records = []

    for thread_id, record in review_store.items():

        if not validate_review_record(record):
            continue

        if record["thread_id"] != thread_id:
            continue

        records.append(deepcopy(record))

    return sorted(
        records,
        key=lambda record: datetime.fromisoformat(
            record["created_at"]
        ),
        reverse=True,
    )


# =========================================================
# 05. REVIEW METRICS
# =========================================================

def calculate_review_metrics(
    pending_reviews: list[dict],
    review_history: list[dict],
) -> dict:

    acknowledged = sum(
        record.get("decision") == "acknowledge"
        for record in review_history
    )

    rejected = sum(
        record.get("decision") == "reject"
        for record in review_history
    )

    return {
        "pending": len(pending_reviews),

        "acknowledged": acknowledged,

        "rejected": rejected,

        "completed": acknowledged + rejected,

        "total": (
            len(pending_reviews)
            + acknowledged
            + rejected
        ),
    }


# =========================================================
# 06. REVIEW FILTERING
# =========================================================

def filter_reviews(
    reviews: list[dict],
    search: str = "",
    agent: str = "All agents",
) -> list[dict]:

    query = search.strip().casefold()

    filtered = []

    for review in reviews:

        searchable = " ".join([
            review.get("thread_id", ""),
            review.get("request_id", ""),
            review.get("selected_agent", ""),
        ]).casefold()

        if query and query not in searchable:
            continue

        if agent != "All agents":

            if review.get("selected_agent") != agent:
                continue

        filtered.append(review)

    return filtered


# =========================================================
# 07. COMPLETED REVIEW RECORD
# =========================================================

def build_completed_review_record(
    pending_review: dict,
    result: dict,
    decision: str,
) -> dict:

    if not validate_review_record(pending_review):

        raise ValueError(
            "Invalid pending review record."
        )

    if not validate_review_response(
        result,
        pending_review["thread_id"],
        decision,
    ):

        raise ValueError(
            "Backend review confirmation is invalid."
        )

    return {
        "thread_id": pending_review["thread_id"],

        "request_id": pending_review["request_id"],

        "selected_agent": pending_review[
            "selected_agent"
        ],

        "decision": decision,

        "status": result["status"],

        "approval_status": result[
            "approval_status"
        ],

        "created_at": pending_review[
            "created_at"
        ],

        "reviewed_at": utc_timestamp(),

        "financial_authorization": False,

        "answer": result.get("answer", ""),
    }


# =========================================================
# 08. REVIEW HISTORY STORAGE
# =========================================================

def store_completed_review(
    record: dict,
) -> None:

    history = st.session_state[HISTORY_KEY]

    # Prevent duplicate local history entries.

    if any(
        existing.get("thread_id")
        == record["thread_id"]
        for existing in history
    ):

        return

    history.append(deepcopy(record))

    st.session_state[HISTORY_KEY] = history[
        -MAX_REVIEW_HISTORY:
    ]


# =========================================================
# 09. REVIEW HISTORY TABLE
# =========================================================

def build_review_history_table(
    history: list[dict],
) -> pd.DataFrame:

    columns = [
        "Request ID",
        "Thread ID",
        "Agent",
        "Decision",
        "Workflow Status",
        "Reviewed At",
        "Financial Authorization",
    ]

    rows = []

    for record in history:

        rows.append({
            "Request ID": record.get(
                "request_id", ""
            ),

            "Thread ID": record.get(
                "thread_id", ""
            ),

            "Agent": format_agent_name(
                record.get("selected_agent")
            ),

            "Decision": format_status(
                record.get("decision")
            ),

            "Workflow Status": format_status(
                record.get("status")
            ),

            "Reviewed At": format_datetime(
                record.get("reviewed_at")
            ),

            "Financial Authorization": "Disabled",
        })

    return pd.DataFrame(
        rows,
        columns=columns,
    )


# =========================================================
# 10. REVIEW SUBMISSION
# =========================================================

def submit_human_review(
    api_client: ProcureAIAPIClient,
    thread_id: str,
    decision: str,
) -> bool:

    if st.session_state[SUBMISSION_KEY]:

        st.warning(
            "A review submission is already in progress."
        )

        return False

    if decision not in VALID_DECISIONS:

        st.error("Invalid review decision.")

        return False

    review_store = st.session_state[REVIEW_KEY]

    record = review_store.get(thread_id)

    if not validate_review_record(record):

        st.error(
            "The pending review record is unavailable "
            "or invalid."
        )

        return False

    if record["thread_id"] != thread_id:

        st.error("Workflow identifier mismatch.")

        return False

    st.session_state[SUBMISSION_KEY] = True

    try:

        with st.spinner(
            "Submitting decision and resuming workflow..."
        ):

            result = api_client.submit_review(
                thread_id=thread_id,
                decision=decision,
            )

        if not isinstance(result, dict):

            st.error("Invalid backend response.")

            return False

        status = result.get("status")

        if status == "NO_PENDING_REVIEW":

            st.warning(
                "The backend reports that this workflow "
                "no longer has a pending review. "
                "The previous decision cannot be confirmed "
                "from this response."
            )

            return False

        if status == "SECURITY_BLOCKED":

            st.error(
                "Access to this workflow was denied."
            )

            return False

        if not validate_review_response(
            result,
            thread_id,
            decision,
        ):

            st.error(
                "The backend did not return the expected "
                "review confirmation. The local record "
                "has been retained."
            )

            return False

        completed = build_completed_review_record(
            record,
            result,
            decision,
        )

        store_completed_review(completed)

        review_store.pop(thread_id, None)

        store_monitoring_record(result)

        st.session_state[NOTICE_KEY] = (
            "Review acknowledged successfully."
            if decision == "acknowledge"
            else "Recommendation rejected successfully."
        )

        return True

    except APIClientError:

        st.error(
            "Review completion could not be confirmed. "
            "The backend may already have processed "
            "the decision. Do not automatically retry."
        )

        return False

    finally:

        st.session_state[SUBMISSION_KEY] = False


# =========================================================
# 11. REVIEW KPI CARDS
# =========================================================

def render_review_metrics(
    metrics: dict,
) -> None:

    columns = st.columns(4)

    with columns[0]:

        metric_card(
            label="Pending Reviews",
            value=format_count(metrics["pending"]),
            description="Awaiting human oversight",
            icon="clock",
            variant="warning",
        )

    with columns[1]:

        metric_card(
            label="Acknowledged",
            value=format_count(
                metrics["acknowledged"]
            ),
            description="Confirmed human reviews",
            icon="check",
            variant="success",
        )

    with columns[2]:

        metric_card(
            label="Rejected",
            value=format_count(metrics["rejected"]),
            description="Rejected recommendations",
            icon="alert",
            variant="danger",
        )

    with columns[3]:

        metric_card(
            label="Total Reviews",
            value=format_count(metrics["total"]),
            description="Retained session records",
            icon="shield",
            variant="primary",
        )


# =========================================================
# 12. INDIVIDUAL REVIEW CARD
# =========================================================

def render_review_card(
    api_client: ProcureAIAPIClient,
    review: dict,
) -> None:

    thread_id = review["thread_id"]

    with st.container(border=True):

        panel_header(
            "AI Recommendation",
            format_agent_name(
                review["selected_agent"]
            ),
        )

        status_badge("PENDING")

        left, right = st.columns(2)

        with left:

            st.caption("Request ID")

            st.text(review["request_id"])

        with right:

            st.caption("Created At")

            st.text(
                format_datetime(
                    review["created_at"]
                )
            )

        with st.expander("Workflow identifier"):

            st.code(
                thread_id,
                language=None,
            )

        st.divider()

        st.subheader("Recommendation details")

        # Apply restricted Markdown formatting.
        render_ai_response(review["answer"])

        security_panel(
            "Acknowledging this review does not "
            "approve a purchase, authorize payment "
            "or execute a financial transaction."
        )

        with st.form(
            key=f"review_form_{thread_id}"
        ):

            decision = st.radio(
                "Review decision",
                options=[
                    "acknowledge",
                    "reject",
                ],
                format_func=lambda value: (
                    "Acknowledge recommendation"
                    if value == "acknowledge"
                    else "Reject recommendation"
                ),
                index=None,
            )

            confirmed = st.checkbox(
                "I have reviewed the recommendation "
                "and understand that this decision "
                "does not authorize financial execution."
            )

            submitted = st.form_submit_button(
                "Submit Review Decision",
                type="primary",
                width="stretch",
                disabled=st.session_state[
                    SUBMISSION_KEY
                ],
            )

        if submitted:

            if decision not in VALID_DECISIONS:

                st.warning(
                    "Select a review decision."
                )

            elif not confirmed:

                st.warning(
                    "Confirm that you have reviewed "
                    "the recommendation."
                )

            else:

                success = submit_human_review(
                    api_client,
                    thread_id,
                    decision,
                )

                if success:

                    st.rerun()


# =========================================================
# 13. PENDING REVIEW WORKSPACE
# =========================================================

def render_pending_reviews(
    api_client: ProcureAIAPIClient,
    pending_reviews: list[dict],
) -> None:

    panel_header(
        "Pending Review Queue",
        "Inspect and resolve interrupted AI workflows",
    )

    if not pending_reviews:

        st.info(
            "No pending reviews are available "
            "in this browser session."
        )

        st.caption(
            "Submit a procurement or invoice request "
            "through the AI Copilot or corresponding "
            "workspace to generate a review."
        )

        return

    agents = sorted({
        review["selected_agent"]
        for review in pending_reviews
    })

    left, right = st.columns(2)

    with left:

        search = st.text_input(
            "Search reviews",
            placeholder="Request ID or thread ID",
            key="human_review_search",
        )

    with right:

        agent = st.selectbox(
            "Filter by agent",
            options=[
                "All agents",
                *agents,
            ],
            key="human_review_agent_filter",
        )

    filtered = filter_reviews(
        pending_reviews,
        search=search,
        agent=agent,
    )

    st.caption(
        f"{len(filtered)} matching pending reviews"
    )

    if not filtered:

        st.info(
            "No reviews match the current filters."
        )

        return

    review_map = {
        review["thread_id"]: review
        for review in filtered
    }

    selected_id = st.selectbox(
        "Select review",
        options=list(review_map),
        format_func=lambda identifier: (
            format_agent_name(
                review_map[identifier][
                    "selected_agent"
                ]
            )
            + " | "
            + identifier[:8]
        ),
        key="human_review_selection",
    )

    if selected_id in review_map:

        render_review_card(
            api_client,
            review_map[selected_id],
        )


# =========================================================
# 14. COMPLETED REVIEW HISTORY
# =========================================================

def render_review_history(
    history: list[dict],
) -> None:

    panel_header(
        "Review History",
        "Backend-confirmed decisions in this session",
    )

    if not history:

        st.info(
            "No completed review records "
            "are available in this session."
        )

        return

    ordered = list(reversed(history))

    decision_filter = st.selectbox(
        "Filter decision",
        options=[
            "All decisions",
            "acknowledge",
            "reject",
        ],
        format_func=format_status,
        key="review_history_filter",
    )

    if decision_filter != "All decisions":

        ordered = [
            record
            for record in ordered
            if record.get("decision")
            == decision_filter
        ]

    st.dataframe(
        build_review_history_table(ordered),
        hide_index=True,
        width="stretch",
    )

    if not ordered:
        return

    with st.expander(
        "Latest matching review details"
    ):

        record = ordered[0]

        status_badge(
            record.get("status")
        )

        st.caption("Reviewed At")

        st.text(
            format_datetime(
                record.get("reviewed_at")
            )
        )

        render_ai_response(
            record.get("answer", "")
        )

        financial_safety_badges(
            SAFETY_FLAGS
        )

    st.caption(
        "History is limited to the most recent "
        f"{MAX_REVIEW_HISTORY} confirmed session reviews. "
        "It is not a complete enterprise audit log."
    )


# =========================================================
# 15. GOVERNANCE INFORMATION
# =========================================================

def render_governance_information() -> None:

    with st.container(border=True):

        panel_header(
            "Governance & Responsible AI",
            "Human oversight and financial safety",
        )

        st.markdown(
            """
            **Review controls**

            - Human decisions are explicitly confirmed.
            - Workflow access is checked by the backend.
            - LangGraph resumes interrupted workflows.
            - PostgreSQL stores workflow checkpoints.
            - Completed decisions require backend confirmation.

            **Financial restrictions**

            - No automatic purchase authorization.
            - No automatic payment authorization.
            - No automatic payment execution.
            - Acknowledgement is not financial approval.

            **Session limitations**

            - Review discovery is currently session-based.
            - Browser reloads or restarts may lose the local queue.
            - Backend checkpoints can persist independently.
            - Centralized review discovery requires a backend endpoint.
            """
        )


# =========================================================
# 16. MAIN HUMAN REVIEW PAGE
# =========================================================

def render_human_review(
    api_client: ProcureAIAPIClient,
) -> None:

    initialize_review_state()

    page_header(
        title="Human Review Center",
        description=(
            "Review AI recommendations and "
            "manage interrupted workflows."
        ),
        breadcrumb="Workspace / Review Center",
    )

    hero_banner(
        title="Human Review & Governance",
        description=(
            "Responsible AI, human oversight "
            "and controlled workflow resumption."
        ),
        eyebrow="GOVERNANCE & OVERSIGHT",
    )

    notice = st.session_state.get(NOTICE_KEY)

    if notice:

        st.success(notice)

        st.session_state[NOTICE_KEY] = None

    review_store = st.session_state[REVIEW_KEY]

    pending_reviews = get_pending_reviews(
        review_store
    )

    if len(pending_reviews) != len(review_store):

        st.warning(
            "Some local review records failed validation "
            "and cannot be displayed."
        )

    history = st.session_state[HISTORY_KEY]

    metrics = calculate_review_metrics(
        pending_reviews,
        history,
    )

    render_review_metrics(metrics)

    st.caption(
        "Session-level review statistics. "
        "Not a centralized enterprise review queue."
    )

    pending_tab, history_tab, governance_tab = (
        st.tabs([
            "Pending Reviews",
            "Review History",
            "Governance",
        ])
    )

    with pending_tab:

        render_pending_reviews(
            api_client,
            pending_reviews,
        )

    with history_tab:

        render_review_history(history)

    with governance_tab:

        render_governance_information()

    security_panel(
        "Human review is mandatory. "
        "Financial authorization and execution "
        "remain disabled."
    )

    app_footer()
