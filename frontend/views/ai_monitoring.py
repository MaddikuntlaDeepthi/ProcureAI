
"""
ProcureAI - AI Monitoring and Observability.

Session telemetry, workflow deduplication,
nested token aggregation, agent latency,
tool utilization and execution trace inspection.
"""

import math

from collections import Counter
from copy import deepcopy
from datetime import datetime
from statistics import mean

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from frontend.api_client import ProcureAIAPIClient

from frontend.components.cards import (
    page_header,
    hero_banner,
    metric_card,
    panel_header,
    security_panel,
    app_footer,
)

from frontend.components.charts import (
    token_usage_chart,
    agent_latency_chart,
    apply_chart_theme,
    render_chart,
)

from frontend.components.status_badges import (
    status_badge,
)

from frontend.utils.formatters import (
    format_count,
    format_tokens,
    format_latency,
    format_percentage,
    format_datetime,
    format_agent_name,
    format_status,
    calculate_percentage,
)

from frontend.views.ai_copilot import (
    initialize_copilot_state,
    MONITORING_KEY,
    MAX_MONITORING_RECORDS,
)


PAGE_VERSION = "1.0.0"

STAGE_NAMES = {
    "supervisor": "Supervisor Agent",
    "supplier_agent": "Supplier Agent",
    "procurement_agent": "Procurement Agent",
    "invoice_agent": "Invoice Agent",
    "policy_agent": "Policy Agent",
}

TOKEN_FIELDS = (
    "input_tokens",
    "output_tokens",
    "total_tokens",
)

COUNT_FIELDS = (
    *TOKEN_FIELDS,
    "tool_calls",
    "tool_rounds",
)

SUCCESS_STATUSES = {
    "COMPLETED",
    "REVIEW_COMPLETED",
}

BLOCKED_STATUSES = {
    "SECURITY_BLOCKED",
    "ACCESS_DENIED",
    "BLOCKED",
}

FAILURE_STATUSES = {
    "FAILED",
    "ERROR",
    "EXECUTION_ERROR",
}


# =========================================================
# 01. SAFE NUMERIC VALIDATION
# =========================================================

def safe_count(value):

    if type(value) is not int:
        return None

    if value < 0:
        return None

    return value


def safe_latency(value):

    if type(value) not in (int, float):
        return None

    if not math.isfinite(value):
        return None

    if value < 0:
        return None

    return float(value)


def optional_sum(values):

    available = [
        value
        for value in values
        if value is not None
    ]

    return sum(available) if available else None


def optional_mean(values):

    available = [
        value
        for value in values
        if value is not None
    ]

    return mean(available) if available else None


# =========================================================
# 02. MONITORING RECORD VALIDATION
# =========================================================

def validate_monitoring_record(record):

    if not isinstance(record, dict):
        return False

    for field in (
        "timestamp",
        "status",
    ):

        value = record.get(field)

        if not isinstance(value, str):
            return False

        if not value.strip():
            return False

    try:

        timestamp = datetime.fromisoformat(
            record["timestamp"]
        )

        if timestamp.tzinfo is None:
            return False

    except ValueError:

        return False

    for field in (
        "request_id",
        "thread_id",
        "route",
        "selected_agent",
    ):

        value = record.get(field)

        if value is not None:

            if not isinstance(value, str):
                return False

    if not isinstance(
        record.get("metadata"),
        dict,
    ):

        return False

    trace = record.get("execution_trace")

    if not isinstance(trace, list):
        return False

    if not all(
        isinstance(step, str)
        for step in trace
    ):

        return False

    if safe_count(
        record.get("source_count")
    ) is None:

        return False

    if type(
        record.get("human_review_pending")
    ) is not bool:

        return False

    return True


# =========================================================
# 03. WORKFLOW DEDUPLICATION
# =========================================================

def deduplicate_workflows(records):

    if not isinstance(records, list):
        return []

    latest = {}

    for index, record in enumerate(records):

        if not validate_monitoring_record(record):
            continue

        thread_id = record.get("thread_id")

        request_id = record.get("request_id")

        if thread_id:

            key = ("thread", thread_id)

        elif request_id:

            key = ("request", request_id)

        else:

            # Preserve anonymous events separately.
            key = ("event", index)

        timestamp = datetime.fromisoformat(
            record["timestamp"]
        )

        previous = latest.get(key)

        if previous is None:

            latest[key] = deepcopy(record)

            continue

        previous_timestamp = datetime.fromisoformat(
            previous["timestamp"]
        )

        if timestamp >= previous_timestamp:

            latest[key] = deepcopy(record)

    return sorted(
        latest.values(),
        key=lambda record: datetime.fromisoformat(
            record["timestamp"]
        ),
        reverse=True,
    )


# =========================================================
# 04. STAGE TOKEN EXTRACTION
# =========================================================

def extract_token_usage(metadata):

    if not isinstance(metadata, dict):
        return {}

    usage = {}

    for field in COUNT_FIELDS:

        value = safe_count(
            metadata.get(field)
        )

        if value is not None:

            usage[field] = value

    input_tokens = usage.get("input_tokens")

    output_tokens = usage.get("output_tokens")

    if (
        input_tokens is not None
        and output_tokens is not None
    ):

        calculated_total = (
            input_tokens + output_tokens
        )

        reported_total = usage.get("total_tokens")

        if reported_total is None:

            usage["total_tokens"] = calculated_total

        elif reported_total != calculated_total:

            # Do not silently replace inconsistent
            # backend token telemetry.

            usage.pop("total_tokens", None)

            usage["token_inconsistent"] = True

    return usage


# =========================================================
# 05. NESTED METADATA AGGREGATION
# =========================================================

def collect_nested_usage_metrics(metadata):

    if not isinstance(metadata, dict):

        metadata = {}

    stage_usage = {}

    stage_latencies = {}

    for stage_key, stage_name in STAGE_NAMES.items():

        stage = metadata.get(stage_key)

        if not isinstance(stage, dict):
            continue

        # Prefer nested tool metadata for specialized
        # agents. Do not count parent and child twice.

        nested = stage.get("tool_metadata")

        if isinstance(nested, dict):

            usage = extract_token_usage(nested)

            if not usage:

                usage = extract_token_usage(stage)

        else:

            usage = extract_token_usage(stage)

        if usage:

            stage_usage[stage_name] = usage

        # Prefer the outer stage latency.
        # Nested tool latency is part of that stage.

        latency = safe_latency(
            stage.get("latency_seconds")
        )

        if (
            latency is None
            and isinstance(nested, dict)
        ):

            latency = safe_latency(
                nested.get("latency_seconds")
            )

        if latency is not None:

            stage_latencies[stage_name] = latency

    top_level = extract_token_usage(metadata)

    totals = {}

    for field in COUNT_FIELDS:

        values = [
            usage.get(field)
            for usage in stage_usage.values()
        ]

        available = optional_sum(values)

        if available is not None:

            totals[field] = available

        elif field in top_level:

            totals[field] = top_level[field]

        else:

            totals[field] = None

    totals["stage_usage"] = stage_usage

    totals["stage_latencies"] = stage_latencies

    totals["measured_stage_latency"] = optional_sum(
        list(stage_latencies.values())
    )

    totals["reported_top_level_latency"] = safe_latency(
        metadata.get("latency_seconds")
    )

    totals["token_inconsistent"] = (
        top_level.get("token_inconsistent", False)
        or any(
            usage.get("token_inconsistent", False)
            for usage in stage_usage.values()
        )
    )

    return totals


# =========================================================
# 06. WORKFLOW STATUS CLASSIFICATION
# =========================================================

def classify_workflow_status(status):

    if status in SUCCESS_STATUSES:

        return "Completed"

    if status in BLOCKED_STATUSES:

        return "Security Blocked"

    if status in FAILURE_STATUSES:

        return "Failed"

    if status == "AWAITING_HUMAN_REVIEW":

        return "Pending Review"

    if status == "REVIEW_REJECTED":

        return "Review Rejected"

    if status == "CLARIFICATION_REQUIRED":

        return "Clarification Required"

    return "Other"


# =========================================================
# 07. WORKFLOW TELEMETRY NORMALIZATION
# =========================================================

def normalize_workflow(record):

    usage = collect_nested_usage_metrics(
        record["metadata"]
    )

    return {
        "timestamp": record["timestamp"],

        "request_id": record.get("request_id"),

        "thread_id": record.get("thread_id"),

        "status": record["status"],

        "status_category": classify_workflow_status(
            record["status"]
        ),

        "route": record.get("route"),

        "selected_agent": record.get(
            "selected_agent"
        ),

        "source_count": record["source_count"],

        "human_review_pending": record[
            "human_review_pending"
        ],

        "execution_trace": deepcopy(
            record["execution_trace"]
        ),

        **usage,
    }


# =========================================================
# 08. MONITORING METRICS
# =========================================================

def calculate_monitoring_metrics(records):

    unique_records = deduplicate_workflows(records)

    workflows = [
        normalize_workflow(record)
        for record in unique_records
    ]

    statuses = Counter(
        workflow["status_category"]
        for workflow in workflows
    )

    agent_counts = Counter(
        workflow["selected_agent"]
        for workflow in workflows
        if workflow["selected_agent"]
    )

    total = len(workflows)

    completed = statuses.get("Completed", 0)

    metrics = {
        "total_workflows": total,

        "completed_workflows": completed,

        "failed_workflows": statuses.get(
            "Failed", 0
        ),

        "blocked_workflows": statuses.get(
            "Security Blocked", 0
        ),

        "pending_reviews": statuses.get(
            "Pending Review", 0
        ),

        "rejected_reviews": statuses.get(
            "Review Rejected", 0
        ),

        "completion_rate": calculate_percentage(
            completed,
            total,
        ),

        "status_distribution": dict(statuses),

        "agent_distribution": dict(agent_counts),

        "input_tokens": optional_sum([
            workflow["input_tokens"]
            for workflow in workflows
        ]),

        "output_tokens": optional_sum([
            workflow["output_tokens"]
            for workflow in workflows
        ]),

        "total_tokens": optional_sum([
            workflow["total_tokens"]
            for workflow in workflows
        ]),

        "tool_calls": optional_sum([
            workflow["tool_calls"]
            for workflow in workflows
        ]),

        "average_stage_latency": optional_mean([
            workflow["measured_stage_latency"]
            for workflow in workflows
        ]),

        "token_coverage": sum(
            workflow["total_tokens"] is not None
            for workflow in workflows
        ),

        "latency_coverage": sum(
            workflow["measured_stage_latency"]
            is not None
            for workflow in workflows
        ),

        "inconsistent_token_records": sum(
            workflow["token_inconsistent"]
            for workflow in workflows
        ),

        "workflows": workflows,
    }

    return metrics


# =========================================================
# 09. AVERAGE LATENCY BY AGENT STAGE
# =========================================================

def calculate_average_stage_latencies(workflows):

    stage_values = {}

    for workflow in workflows:

        for stage, latency in workflow[
            "stage_latencies"
        ].items():

            stage_values.setdefault(
                stage,
                [],
            ).append(latency)

    return {
        stage: mean(values)
        for stage, values in stage_values.items()
        if values
    }


# =========================================================
# 10. WORKFLOW FILTERING
# =========================================================

def filter_workflows(
    workflows,
    search="",
    agent="All agents",
    status="All statuses",
):

    query = search.strip().casefold()

    filtered = []

    for workflow in workflows:

        searchable = " ".join(
            str(workflow.get(field) or "")
            for field in (
                "request_id",
                "thread_id",
                "selected_agent",
                "route",
            )
        ).casefold()

        if query and query not in searchable:
            continue

        if agent != "All agents":

            if workflow["selected_agent"] != agent:
                continue

        if status != "All statuses":

            if workflow["status_category"] != status:
                continue

        filtered.append(workflow)

    return filtered


# =========================================================
# 11. MONITORING HISTORY TABLE
# =========================================================

def build_monitoring_table(workflows):

    columns = [
        "Timestamp",
        "Request ID",
        "Agent",
        "Route",
        "Status",
        "Total Tokens",
        "Tool Calls",
        "Measured Stage Latency",
        "Sources",
    ]

    rows = []

    for workflow in workflows:

        rows.append({
            "Timestamp": format_datetime(
                workflow["timestamp"]
            ),

            "Request ID": (
                workflow.get("request_id") or "—"
            ),

            "Agent": format_agent_name(
                workflow["selected_agent"]
            ),

            "Route": format_status(
                workflow["route"]
            ),

            "Status": format_status(
                workflow["status"]
            ),

            "Total Tokens": format_tokens(
                workflow["total_tokens"]
            ),

            "Tool Calls": format_count(
                workflow["tool_calls"]
            ),

            "Measured Stage Latency": format_latency(
                workflow["measured_stage_latency"]
            ),

            "Sources": format_count(
                workflow["source_count"]
            ),
        })

    return pd.DataFrame(
        rows,
        columns=columns,
    )


# =========================================================
# 12. WORKFLOW STATUS CHART
# =========================================================

def build_status_chart(distribution):

    colors = {
        "Completed": "#10B981",
        "Pending Review": "#F59E0B",
        "Failed": "#EF4444",
        "Security Blocked": "#DC2626",
        "Review Rejected": "#F97316",
        "Clarification Required": "#0EA5E9",
        "Other": "#64748B",
    }

    labels = list(distribution)

    figure = go.Figure(
        go.Pie(
            labels=labels,
            values=[
                distribution[label]
                for label in labels
            ],
            hole=0.70,
            marker={
                "colors": [
                    colors.get(label, "#64748B")
                    for label in labels
                ]
            },
            textinfo="percent",
            sort=False,
        )
    )

    figure.add_annotation(
        text=str(sum(distribution.values())),
        x=0.5,
        y=0.5,
        showarrow=False,
        font={
            "size": 25,
            "color": "#0F172A",
        },
    )

    apply_chart_theme(
        figure,
        height=330,
        show_legend=True,
    )

    return figure


# =========================================================
# 13. AGENT DISTRIBUTION CHART
# =========================================================

def build_agent_distribution_chart(distribution):

    agents = list(distribution)

    figure = go.Figure(
        go.Bar(
            x=[
                distribution[agent]
                for agent in agents
            ],
            y=[
                format_agent_name(agent)
                for agent in agents
            ],
            orientation="h",
            marker_color="#2563EB",
            text=[
                distribution[agent]
                for agent in agents
            ],
            textposition="auto",
        )
    )

    apply_chart_theme(
        figure,
        height=320,
    )

    return figure


# =========================================================
# 14. EXECUTIVE MONITORING KPI CARDS
# =========================================================

def render_monitoring_metrics(metrics):

    columns = st.columns(4)

    with columns[0]:

        metric_card(
            label="Unique Workflows",
            value=format_count(
                metrics["total_workflows"]
            ),
            description="Deduplicated session executions",
            icon="activity",
            variant="primary",
        )

    with columns[1]:

        metric_card(
            label="Completed Workflows",
            value=format_count(
                metrics["completed_workflows"]
            ),
            description="Completed or acknowledged",
            icon="check",
            variant="success",
        )

    with columns[2]:

        metric_card(
            label="Pending Reviews",
            value=format_count(
                metrics["pending_reviews"]
            ),
            description="Awaiting human oversight",
            icon="clock",
            variant="warning",
        )

    with columns[3]:

        metric_card(
            label="Security Blocked",
            value=format_count(
                metrics["blocked_workflows"]
            ),
            description="Blocked workflow records",
            icon="shield",
            variant="danger",
        )

    columns = st.columns(4)

    with columns[0]:

        metric_card(
            label="Recorded Tokens",
            value=format_tokens(
                metrics["total_tokens"]
            ),
            description="Available LLM usage telemetry",
            icon="chart",
            variant="primary",
        )

    with columns[1]:

        metric_card(
            label="Recorded Tool Calls",
            value=format_count(
                metrics["tool_calls"]
            ),
            description="Reported tool utilization",
            icon="database",
            variant="primary",
        )

    with columns[2]:

        metric_card(
            label="Avg. Stage Latency",
            value=format_latency(
                metrics["average_stage_latency"]
            ),
            description="Mean measured stage sum",
            icon="clock",
            variant="primary",
        )

    with columns[3]:

        metric_card(
            label="Completion Rate",
            value=format_percentage(
                metrics["completion_rate"]
            ),
            description="Share of retained workflows",
            icon="activity",
            variant="success",
        )


# =========================================================
# 15. WORKFLOW ANALYTICS
# =========================================================

def render_workflow_analytics(metrics):

    left, right = st.columns(2)

    with left:

        with st.container(border=True):

            panel_header(
                "Workflow Distribution",
                "Latest status per retained workflow",
            )

            distribution = metrics[
                "status_distribution"
            ]

            if distribution:

                render_chart(
                    build_status_chart(distribution),
                    key="monitoring_status_chart",
                )

            else:

                st.info(
                    "No workflow telemetry available."
                )

    with right:

        with st.container(border=True):

            panel_header(
                "Agent Utilization",
                "Specialized agent distribution",
            )

            distribution = metrics[
                "agent_distribution"
            ]

            if distribution:

                render_chart(
                    build_agent_distribution_chart(
                        distribution
                    ),
                    key="monitoring_agent_chart",
                )

            else:

                st.info(
                    "No specialized agent data available."
                )


# =========================================================
# 16. TOKEN AND LATENCY ANALYTICS
# =========================================================

def render_usage_analytics(metrics):

    left, right = st.columns(2)

    with left:

        with st.container(border=True):

            panel_header(
                "LLM Token Utilization",
                "Recorded input and output tokens",
            )

            input_tokens = metrics["input_tokens"]

            output_tokens = metrics["output_tokens"]

            if (
                input_tokens is not None
                and output_tokens is not None
            ):

                render_chart(
                    token_usage_chart(
                        input_tokens,
                        output_tokens,
                    ),
                    key="monitoring_token_chart",
                )

            else:

                st.info(
                    "Token breakdown is unavailable."
                )

            st.caption(
                "Token usage coverage: "
                f"{metrics['token_coverage']} / "
                f"{metrics['total_workflows']} workflows."
            )

    with right:

        with st.container(border=True):

            panel_header(
                "Agent Stage Latency",
                "Average measured execution by stage",
            )

            stages = calculate_average_stage_latencies(
                metrics["workflows"]
            )

            if stages:

                render_chart(
                    agent_latency_chart(stages),
                    key="monitoring_latency_chart",
                )

            else:

                st.info(
                    "Stage latency is unavailable."
                )

            st.caption(
                "Stage latency is not complete "
                "end-to-end request latency."
            )

    if metrics["inconsistent_token_records"]:

        st.warning(
            "Some token telemetry is inconsistent. "
            "Review the backend instrumentation."
        )

    st.caption(
        "Recorded totals may be partial because "
        "not every workflow reports every metric."
    )


# =========================================================
# 17. INDIVIDUAL WORKFLOW INSPECTION
# =========================================================

def render_workflow_details(workflow):

    with st.container(border=True):

        panel_header(
            "Workflow Inspection",
            format_agent_name(
                workflow["selected_agent"]
            ),
        )

        status_badge(workflow["status"])

        st.caption("Request ID")

        st.text(
            workflow.get("request_id") or "Unavailable"
        )

        st.caption("Thread ID")

        st.text(
            workflow.get("thread_id") or "Unavailable"
        )

        columns = st.columns(3)

        columns[0].metric(
            "Total Tokens",
            format_tokens(
                workflow["total_tokens"]
            ),
        )

        columns[1].metric(
            "Tool Calls",
            format_count(
                workflow["tool_calls"]
            ),
        )

        columns[2].metric(
            "Measured Stage Sum",
            format_latency(
                workflow["measured_stage_latency"]
            ),
        )

        with st.expander(
            "Execution Trace",
            expanded=True,
        ):

            trace = workflow["execution_trace"]

            if not trace:

                st.info(
                    "No execution trace was reported."
                )

            for index, step in enumerate(
                trace,
                start=1,
            ):

                st.text(
                    f"{index:02d}. "
                    f"{format_agent_name(step[:200])}"
                )

        with st.expander(
            "Stage Token Breakdown"
        ):

            rows = []

            for stage, usage in workflow[
                "stage_usage"
            ].items():

                rows.append({
                    "Stage": stage,

                    "Input Tokens": format_tokens(
                        usage.get("input_tokens")
                    ),

                    "Output Tokens": format_tokens(
                        usage.get("output_tokens")
                    ),

                    "Total Tokens": format_tokens(
                        usage.get("total_tokens")
                    ),

                    "Tool Calls": format_count(
                        usage.get("tool_calls")
                    ),
                })

            if rows:

                st.dataframe(
                    pd.DataFrame(rows),
                    hide_index=True,
                    width="stretch",
                )

            else:

                st.info(
                    "Stage token data is unavailable."
                )

        with st.expander(
            "Stage Latency Breakdown"
        ):

            stages = workflow["stage_latencies"]

            if stages:

                for stage, latency in stages.items():

                    st.text(
                        f"{stage}: "
                        f"{format_latency(latency)}"
                    )

            else:

                st.info(
                    "Stage latency is unavailable."
                )


# =========================================================
# 18. MONITORING HISTORY WORKSPACE
# =========================================================

def render_monitoring_history(workflows):

    panel_header(
        "Workflow History",
        "Inspect retained agent execution records",
    )

    if not workflows:

        st.info(
            "No workflow history is available."
        )

        return

    agents = sorted({
        workflow["selected_agent"]
        for workflow in workflows
        if workflow["selected_agent"]
    })

    statuses = sorted({
        workflow["status_category"]
        for workflow in workflows
    })

    search = st.text_input(
        "Search workflow",
        placeholder="Request ID, thread ID or agent",
        key="monitoring_search",
    )

    left, right = st.columns(2)

    with left:

        agent = st.selectbox(
            "Agent",
            options=[
                "All agents",
                *agents,
            ],
            key="monitoring_agent_filter",
        )

    with right:

        status = st.selectbox(
            "Workflow status",
            options=[
                "All statuses",
                *statuses,
            ],
            key="monitoring_status_filter",
        )

    filtered = filter_workflows(
        workflows,
        search=search,
        agent=agent,
        status=status,
    )

    st.caption(
        f"{len(filtered)} matching workflows"
    )

    if not filtered:

        st.info(
            "No workflows match the current filters."
        )

        return

    st.dataframe(
        build_monitoring_table(filtered),
        hide_index=True,
        width="stretch",
    )

    selected = st.selectbox(
        "Inspect workflow",
        options=list(range(len(filtered))),
        format_func=lambda index: (
            format_agent_name(
                filtered[index]["selected_agent"]
            )
            + " | "
            + str(
                filtered[index].get("request_id")
                or "Anonymous event"
            )[:12]
        ),
        key="monitoring_selected_workflow",
    )

    if selected is not None:

        render_workflow_details(
            filtered[selected]
        )


# =========================================================
# 19. MONITORING GOVERNANCE
# =========================================================

def render_monitoring_governance(metrics):

    with st.container(border=True):

        panel_header(
            "Observability & Data Governance",
            "Telemetry coverage and monitoring boundaries",
        )

        st.metric(
            "Token Telemetry Coverage",
            (
                f"{metrics['token_coverage']} / "
                f"{metrics['total_workflows']}"
            ),
        )

        st.metric(
            "Latency Telemetry Coverage",
            (
                f"{metrics['latency_coverage']} / "
                f"{metrics['total_workflows']}"
            ),
        )

        st.markdown(
            """
            **Monitoring controls**

            - Workflow records are deduplicated.
            - Nested stage telemetry is aggregated.
            - Parent and child latency are not added twice.
            - Missing metrics remain unavailable.
            - Raw metadata is not rendered in this page.

            **Current limitations**

            - Monitoring is limited to the browser session.
            - Only retained workflow records are analyzed.
            - Recorded stage latency is not wall-clock latency.
            - Provider billing is not calculated.
            - Centralized monitoring requires additional
              backend instrumentation.
            """
        )


# =========================================================
# 20. MAIN AI MONITORING PAGE
# =========================================================

def render_ai_monitoring(
    api_client: ProcureAIAPIClient,
):

    initialize_copilot_state()

    page_header(
        title="AI Monitoring",
        description=(
            "Monitor agent performance, token usage, "
            "workflow outcomes and execution traces."
        ),
        breadcrumb="Workspace / AI Monitoring",
    )

    hero_banner(
        title="AI Monitoring & Observability",
        description=(
            "Transparent agent execution, "
            "resource utilization and workflow intelligence."
        ),
        eyebrow="AI OBSERVABILITY",
    )

    records = st.session_state[MONITORING_KEY]

    metrics = calculate_monitoring_metrics(records)

    valid_records = sum(
        validate_monitoring_record(record)
        for record in records
    )

    if valid_records != len(records):

        st.warning(
            "Some monitoring records failed validation."
        )

    st.caption(
        f"{len(records)} retained response events | "
        f"{metrics['total_workflows']} unique workflows | "
        f"Retention limit: {MAX_MONITORING_RECORDS}"
    )

    render_monitoring_metrics(metrics)

    if not metrics["total_workflows"]:

        st.info(
            "No monitoring telemetry is available yet. "
            "Submit an AI request through Copilot, "
            "Procurement or Invoice Intelligence."
        )

    overview_tab, usage_tab, history_tab, governance_tab = (
        st.tabs([
            "Workflow Overview",
            "Token & Latency Analytics",
            "Execution History",
            "Governance",
        ])
    )

    with overview_tab:

        render_workflow_analytics(metrics)

    with usage_tab:

        render_usage_analytics(metrics)

    with history_tab:

        render_monitoring_history(
            metrics["workflows"]
        )

    with governance_tab:

        render_monitoring_governance(metrics)

    security_panel(
        "Monitoring provides operational visibility "
        "only. It does not authorize purchases, "
        "payments or financial execution."
    )

    app_footer()
