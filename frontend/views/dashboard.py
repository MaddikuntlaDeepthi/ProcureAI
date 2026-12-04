
"""
ProcureAI - Enterprise Executive Dashboard.

Displays live procurement statistics, supplier eligibility,
invoice reconciliation and operational insights.
"""

from typing import Any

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

from frontend.components.charts import (
    invoice_matching_chart,
    supplier_eligibility_chart,
    procurement_operations_chart,
    render_chart,
)

from frontend.utils.formatters import (
    format_count,
    format_percentage,
    calculate_percentage,
)


PAGE_VERSION = "1.0.0"


# =========================================================
# 01. DASHBOARD DATA VALIDATION
# =========================================================

COUNT_FIELDS = (
    "total_suppliers",
    "verified_suppliers",
    "eligible_suppliers",
    "total_products",
    "total_quotations",
    "total_purchase_orders",
    "total_goods_receipts",
    "total_invoices",
    "matched_invoices",
    "on_hold_invoices",
    "mismatched_invoices",
)


def validate_dashboard_statistics(
    statistics: dict,
) -> bool:

    if not isinstance(statistics, dict):
        return False

    for field in COUNT_FIELDS:

        value = statistics.get(field)

        if type(value) is not int or value < 0:
            return False

    if not (
        statistics["eligible_suppliers"]
        <= statistics["verified_suppliers"]
        <= statistics["total_suppliers"]
    ):
        return False

    invoice_total = (
        statistics["matched_invoices"]
        + statistics["on_hold_invoices"]
        + statistics["mismatched_invoices"]
    )

    if invoice_total != statistics["total_invoices"]:
        return False

    rate = statistics.get("invoice_match_rate")

    if (
        type(rate) not in (int, float)
        or not 0 <= rate <= 100
    ):
        return False

    expected_rate = calculate_percentage(
        statistics["matched_invoices"],
        statistics["total_invoices"],
    )

    if expected_rate is None:
        expected_rate = 0

    if abs(float(expected_rate) - rate) > 0.01:
        return False

    return statistics.get("data_type") == "synthetic"


# =========================================================
# 02. DERIVED BUSINESS METRICS
# =========================================================

def calculate_dashboard_metrics(
    statistics: dict,
) -> dict:

    total_suppliers = statistics["total_suppliers"]

    total_invoices = statistics["total_invoices"]

    exceptions = (
        statistics["on_hold_invoices"]
        + statistics["mismatched_invoices"]
    )

    return {

        "supplier_verification_rate":
            calculate_percentage(
                statistics["verified_suppliers"],
                total_suppliers,
            ),

        "supplier_eligibility_rate":
            calculate_percentage(
                statistics["eligible_suppliers"],
                total_suppliers,
            ),

        "invoice_exception_count": exceptions,

        "invoice_exception_rate":
            calculate_percentage(
                exceptions,
                total_invoices,
            ),

        "invoice_hold_rate":
            calculate_percentage(
                statistics["on_hold_invoices"],
                total_invoices,
            ),

        "invoice_mismatch_rate":
            calculate_percentage(
                statistics["mismatched_invoices"],
                total_invoices,
            ),
    }


# =========================================================
# 03. EXECUTIVE KPI CARDS
# =========================================================

def render_primary_metrics(
    statistics: dict,
) -> None:

    columns = st.columns(4)

    with columns[0]:

        metric_card(
            label="Total Suppliers",
            value=format_count(
                statistics["total_suppliers"]
            ),
            description=(
                f"{statistics['verified_suppliers']} "
                "verified suppliers"
            ),
            icon="users",
            variant="primary",
        )

    with columns[1]:

        metric_card(
            label="Product Catalogue",
            value=format_count(
                statistics["total_products"]
            ),
            description="Registered procurement items",
            icon="package",
            variant="primary",
        )

    with columns[2]:

        metric_card(
            label="Total Quotations",
            value=format_count(
                statistics["total_quotations"]
            ),
            description="Supplier quotation records",
            icon="quotation",
            variant="primary",
        )

    with columns[3]:

        metric_card(
            label="Purchase Orders",
            value=format_count(
                statistics["total_purchase_orders"]
            ),
            description="Recorded purchase orders",
            icon="cart",
            variant="primary",
        )


def render_financial_metrics(
    statistics: dict,
) -> None:

    columns = st.columns(4)

    with columns[0]:

        metric_card(
            label="Total Invoices",
            value=format_count(
                statistics["total_invoices"]
            ),
            description="Invoice records evaluated",
            icon="receipt",
            variant="primary",
        )

    with columns[1]:

        metric_card(
            label="Matched Invoices",
            value=format_count(
                statistics["matched_invoices"]
            ),
            description=(
                format_percentage(
                    statistics["invoice_match_rate"]
                )
                + " match rate"
            ),
            icon="check",
            variant="success",
        )

    with columns[2]:

        metric_card(
            label="Invoices On Hold",
            value=format_count(
                statistics["on_hold_invoices"]
            ),
            description="Pending reconciliation checks",
            icon="clock",
            variant="warning",
        )

    with columns[3]:

        metric_card(
            label="Invoice Mismatches",
            value=format_count(
                statistics["mismatched_invoices"]
            ),
            description="Discrepancies requiring review",
            icon="alert",
            variant="danger",
        )


# =========================================================
# 04. ANALYTICS VISUALIZATIONS
# =========================================================

def render_analytics(
    statistics: dict,
) -> None:

    left, right = st.columns(2)

    with left:

        with st.container(border=True):

            panel_header(
                "Invoice Reconciliation",
                "Three-way matching status distribution",
            )

            figure = invoice_matching_chart(
                statistics["matched_invoices"],
                statistics["on_hold_invoices"],
                statistics["mismatched_invoices"],
            )

            render_chart(
                figure,
                key="dashboard_invoice_matching",
            )

    with right:

        with st.container(border=True):

            panel_header(
                "Supplier Eligibility",
                "Registered, verified and eligible suppliers",
            )

            figure = supplier_eligibility_chart(
                statistics["total_suppliers"],
                statistics["verified_suppliers"],
                statistics["eligible_suppliers"],
            )

            render_chart(
                figure,
                key="dashboard_supplier_eligibility",
            )

    with st.container(border=True):

        panel_header(
            "Procurement Operations",
            "Current record volumes across procurement entities",
        )

        figure = procurement_operations_chart(
            statistics
        )

        render_chart(
            figure,
            key="dashboard_procurement_operations",
        )


# =========================================================
# 05. OPERATIONAL HEALTH INDICATORS
# =========================================================

def render_progress_indicator(
    label: str,
    value: Any,
) -> None:

    st.write(label)

    if value is None:

        st.caption("No data available")

        return

    percentage = float(value)

    if not 0 <= percentage <= 100:

        st.caption("Invalid percentage")

        return

    st.progress(
        percentage / 100,
        text=format_percentage(value),
    )


def render_operational_health(
    metrics: dict,
) -> None:

    with st.container(border=True):

        panel_header(
            "Operational Health",
            "Calculated from current backend statistics",
        )

        render_progress_indicator(
            "Supplier verification rate",
            metrics["supplier_verification_rate"],
        )

        render_progress_indicator(
            "Supplier eligibility rate",
            metrics["supplier_eligibility_rate"],
        )

        render_progress_indicator(
            "Invoice hold rate",
            metrics["invoice_hold_rate"],
        )

        render_progress_indicator(
            "Invoice mismatch rate",
            metrics["invoice_mismatch_rate"],
        )


# =========================================================
# 06. RULE-BASED OPERATIONAL INSIGHTS
# =========================================================

def generate_operational_insights(
    statistics: dict,
    metrics: dict,
) -> list[dict]:

    insights = []

    if statistics["mismatched_invoices"] > 0:

        insights.append({
            "severity": "error",
            "title": "Invoice discrepancies detected",
            "message": (
                f"{statistics['mismatched_invoices']} "
                "invoices contain reconciliation "
                "discrepancies and require investigation."
            ),
        })

    if statistics["on_hold_invoices"] > 0:

        insights.append({
            "severity": "warning",
            "title": "Invoice reconciliation pending",
            "message": (
                f"{statistics['on_hold_invoices']} "
                "invoices are currently on hold. "
                "Review receipt and matching requirements."
            ),
        })

    unverified = (
        statistics["total_suppliers"]
        - statistics["verified_suppliers"]
    )

    if unverified > 0:

        insights.append({
            "severity": "warning",
            "title": "Supplier verification required",
            "message": (
                f"{unverified} suppliers are not verified. "
                "Complete verification before considering "
                "them for procurement."
            ),
        })

    if statistics["eligible_suppliers"] > 0:

        insights.append({
            "severity": "info",
            "title": "Eligible supplier pool",
            "message": (
                f"{statistics['eligible_suppliers']} "
                "suppliers satisfy the current baseline "
                "eligibility rules. Additional procurement "
                "checks remain necessary."
            ),
        })

    if statistics["matched_invoices"] > 0:

        insights.append({
            "severity": "success",
            "title": "Successful invoice reconciliation",
            "message": (
                f"{statistics['matched_invoices']} "
                "invoices passed matching checks and "
                "can proceed to human review. "
                "No payment has been authorized."
            ),
        })

    if not insights:

        insights.append({
            "severity": "info",
            "title": "No current operational insights",
            "message": (
                "Available records do not trigger "
                "the configured insight rules."
            ),
        })

    return insights


def render_operational_insights(
    statistics: dict,
    metrics: dict,
) -> None:

    with st.container(border=True):

        panel_header(
            "Operational Insights",
            "Deterministic business-rule observations",
        )

        insights = generate_operational_insights(
            statistics,
            metrics,
        )

        for insight in insights:

            message = (
                f"**{insight['title']}**\n\n"
                f"{insight['message']}"
            )

            severity = insight["severity"]

            if severity == "error":
                st.error(message)

            elif severity == "warning":
                st.warning(message)

            elif severity == "success":
                st.success(message)

            else:
                st.info(message)


# =========================================================
# 07. EXECUTIVE SUMMARY
# =========================================================

def render_executive_summary(
    statistics: dict,
    metrics: dict,
) -> None:

    with st.container(border=True):

        panel_header(
            "Executive Summary",
            "Current procurement operational snapshot",
        )

        columns = st.columns(3)

        with columns[0]:

            st.metric(
                label="Eligible Supplier Rate",
                value=format_percentage(
                    metrics["supplier_eligibility_rate"]
                ),
            )

        with columns[1]:

            st.metric(
                label="Invoice Exceptions",
                value=format_count(
                    metrics["invoice_exception_count"]
                ),
            )

        with columns[2]:

            st.metric(
                label="Invoice Exception Rate",
                value=format_percentage(
                    metrics["invoice_exception_rate"]
                ),
            )


# =========================================================
# 08. MAIN DASHBOARD PAGE
# =========================================================

def render_dashboard(
    api_client: ProcureAIAPIClient,
) -> None:

    page_header(
        title="Executive Overview",
        description=(
            "Monitor procurement operations, supplier "
            "eligibility and invoice reconciliation."
        ),
        breadcrumb="Workspace / Overview",
    )

    hero_banner(
        title="Procurement Intelligence Center",
        description=(
            "A centralized view of procurement operations "
            "with deterministic analytics, financial "
            "safeguards and human oversight."
        ),
        eyebrow="PROCUREAI ENTERPRISE INTELLIGENCE",
    )

    left, right = st.columns([4, 1])

    with left:

        st.caption(
            "Synthetic demonstration data • "
            "Live backend statistics"
        )

    with right:

        st.button(
            "Refresh data",
            key="dashboard_refresh",
            width="stretch",
        )

    try:

        with st.spinner(
            "Loading procurement intelligence..."
        ):

            statistics = api_client.get_dashboard()

    except APIClientError:

        st.error(
            "Dashboard statistics are currently unavailable. "
            "Check backend connectivity and access permissions, "
            "then refresh the page."
        )

        return

    if not validate_dashboard_statistics(statistics):

        st.error(
            "Dashboard data validation failed. "
            "Statistics cannot be displayed safely."
        )

        return

    metrics = calculate_dashboard_metrics(
        statistics
    )

    st.subheader("Procurement Overview")

    render_primary_metrics(statistics)

    st.subheader("Invoice Intelligence")

    render_financial_metrics(statistics)

    st.subheader("Analytics")

    render_analytics(statistics)

    render_executive_summary(
        statistics,
        metrics,
    )

    left, right = st.columns(2)

    with left:

        render_operational_health(metrics)

    with right:

        render_operational_insights(
            statistics,
            metrics,
        )

    security_panel(
        "Financial execution is not supported by this "
        "dashboard. Procurement and invoice decisions "
        "require authorized human oversight."
    )

    app_footer()
