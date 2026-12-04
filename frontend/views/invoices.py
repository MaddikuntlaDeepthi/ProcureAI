
"""
ProcureAI - Enterprise Invoice Intelligence.

Invoice directory, reconciliation analytics,
financial inspection and AI-assisted three-way matching.
"""

import re

from datetime import date
from decimal import Decimal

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

from frontend.components.charts import (
    invoice_matching_chart,
    render_chart,
)

from frontend.components.status_badges import (
    status_badge,
    financial_safety_badges,
)

from frontend.utils.formatters import (
    format_currency,
    format_count,
    format_percentage,
    format_date,
    calculate_percentage,
)

from frontend.components.response_renderer import render_ai_response

from frontend.views.procurement import parse_money

from frontend.views.ai_copilot import (
    initialize_copilot_state,
    validate_assistant_result,
    store_monitoring_record,
    store_pending_review,
    REVIEW_KEY,
    MAX_PENDING_REVIEWS,
)


PAGE_VERSION = "1.0.0"

MAX_INVOICES = 50

RESULT_KEY = "procureai_invoice_result"

MONEY_FIELDS = (
    "unit_price",
    "subtotal",
    "tax_amount",
    "total_amount",
)

VALID_PAYMENT_STATUSES = (
    "Pending",
    "Paid",
    "On Hold",
    "Rejected",
    "Cancelled",
)


# =========================================================
# 01. INVOICE RECORD VALIDATION
# =========================================================

def validate_invoice_record(invoice: dict) -> bool:

    if not isinstance(invoice, dict):
        return False

    identifier_patterns = {
        "invoice_id": r"INV[0-9]{4,10}",
        "po_id": r"PO[0-9]{4,10}",
        "supplier_id": r"SUP[0-9]{3,10}",
        "product_id": r"PRD[0-9]{3,10}",
    }

    for field, pattern in identifier_patterns.items():

        value = invoice.get(field)

        if not isinstance(value, str):
            return False

        if not re.fullmatch(pattern, value):
            return False

    if invoice.get("currency") != "INR":
        return False

    invoice_date = invoice.get("invoice_date")

    if not isinstance(invoice_date, str):
        return False

    try:

        parsed_date = date.fromisoformat(invoice_date)

        if parsed_date.isoformat() != invoice_date:
            return False

    except ValueError:

        return False

    quantity = invoice.get("quantity")

    if type(quantity) is not int:
        return False

    if quantity <= 0:
        return False

    if (
        invoice.get("payment_status")
        not in VALID_PAYMENT_STATUSES
    ):

        return False

    try:

        for field in MONEY_FIELDS:

            parse_money(invoice.get(field))

        if parse_money(invoice["unit_price"]) <= 0:

            return False

    except ValueError:

        return False

    # Do not reject inconsistent invoice totals here.
    # Financial discrepancies must remain visible
    # for the matching engine to investigate.

    return True


def validate_invoice_response(response: dict) -> bool:

    if not isinstance(response, dict):
        return False

    if response.get("data_type") != "synthetic":
        return False

    records = response.get("records")

    if not isinstance(records, list):
        return False

    count = response.get("returned_count")

    if type(count) is not int:
        return False

    if count != len(records):
        return False

    if count > MAX_INVOICES:
        return False

    if not all(
        validate_invoice_record(record)
        for record in records
    ):

        return False

    identifiers = [
        record["invoice_id"]
        for record in records
    ]

    return len(identifiers) == len(set(identifiers))


# =========================================================
# 02. MATCHING STATISTICS VALIDATION
# =========================================================

def validate_matching_statistics(
    statistics: dict,
) -> bool:

    if not isinstance(statistics, dict):
        return False

    required_fields = (
        "total_invoices",
        "matched_invoices",
        "on_hold_invoices",
        "mismatched_invoices",
    )

    for field in required_fields:

        value = statistics.get(field)

        if type(value) is not int or value < 0:
            return False

    total = statistics["total_invoices"]

    matched = statistics["matched_invoices"]

    on_hold = statistics["on_hold_invoices"]

    mismatched = statistics["mismatched_invoices"]

    if matched + on_hold + mismatched != total:
        return False

    rate = statistics.get("invoice_match_rate")

    if type(rate) not in (int, float):
        return False

    if not 0 <= rate <= 100:
        return False

    expected_rate = (
        matched / total * 100
        if total
        else 0.0
    )

    if abs(rate - expected_rate) > 0.01:
        return False

    return True


# =========================================================
# 03. INVOICE FILTERING
# =========================================================

def filter_invoices(
    invoices: list[dict],
    search: str = "",
    payment_status: str = "All statuses",
    supplier_id: str = "All suppliers",
    minimum_amount=0,
) -> list[dict]:

    query = search.strip().casefold()

    minimum = parse_money(minimum_amount)

    filtered = []

    for invoice in invoices:

        searchable = " ".join([
            invoice["invoice_id"],
            invoice["po_id"],
            invoice["supplier_id"],
            invoice["product_id"],
        ]).casefold()

        if query and query not in searchable:
            continue

        if payment_status != "All statuses":

            if (
                invoice["payment_status"]
                != payment_status
            ):

                continue

        if supplier_id != "All suppliers":

            if invoice["supplier_id"] != supplier_id:
                continue

        if parse_money(
            invoice["total_amount"]
        ) < minimum:

            continue

        filtered.append(invoice)

    return filtered


# =========================================================
# 04. INVOICE FINANCIAL METRICS
# =========================================================

def calculate_invoice_metrics(
    invoices: list[dict],
) -> dict:

    total_amount = sum(
        (
            parse_money(invoice["total_amount"])
            for invoice in invoices
        ),
        Decimal("0.00"),
    )

    subtotal = sum(
        (
            parse_money(invoice["subtotal"])
            for invoice in invoices
        ),
        Decimal("0.00"),
    )

    total_tax = sum(
        (
            parse_money(invoice["tax_amount"])
            for invoice in invoices
        ),
        Decimal("0.00"),
    )

    pending = [
        invoice
        for invoice in invoices
        if invoice["payment_status"] == "Pending"
    ]

    pending_amount = sum(
        (
            parse_money(invoice["total_amount"])
            for invoice in pending
        ),
        Decimal("0.00"),
    )

    return {
        "total_invoices": len(invoices),

        "total_amount": total_amount,

        "subtotal": subtotal,

        "total_tax": total_tax,

        "pending_invoices": len(pending),

        "pending_amount": pending_amount,

        "average_invoice_amount": (
            total_amount / len(invoices)
            if invoices
            else None
        ),
    }


def calculate_matching_metrics(
    statistics: dict,
) -> dict:

    if not validate_matching_statistics(statistics):

        raise ValueError(
            "Invalid invoice matching statistics."
        )

    total = statistics["total_invoices"]

    matched = statistics["matched_invoices"]

    on_hold = statistics["on_hold_invoices"]

    mismatched = statistics["mismatched_invoices"]

    exceptions = on_hold + mismatched

    return {
        "total": total,

        "matched": matched,

        "on_hold": on_hold,

        "mismatched": mismatched,

        "exceptions": exceptions,

        "match_rate": calculate_percentage(
            matched,
            total,
        ),

        "hold_rate": calculate_percentage(
            on_hold,
            total,
        ),

        "mismatch_rate": calculate_percentage(
            mismatched,
            total,
        ),

        "exception_rate": calculate_percentage(
            exceptions,
            total,
        ),
    }


# =========================================================
# 05. INVOICE DIRECTORY TABLE
# =========================================================

def build_invoice_table(
    invoices: list[dict],
) -> pd.DataFrame:

    columns = [
        "Invoice ID",
        "Purchase Order",
        "Supplier ID",
        "Product ID",
        "Invoice Date",
        "Quantity",
        "Unit Price",
        "Subtotal",
        "Tax",
        "Total Amount",
        "Currency",
        "Payment Status",
    ]

    rows = []

    for invoice in invoices:

        rows.append({
            "Invoice ID": invoice["invoice_id"],

            "Purchase Order": invoice["po_id"],

            "Supplier ID": invoice["supplier_id"],

            "Product ID": invoice["product_id"],

            "Invoice Date": invoice["invoice_date"],

            "Quantity": invoice["quantity"],

            "Unit Price": format_currency(
                invoice["unit_price"]
            ),

            "Subtotal": format_currency(
                invoice["subtotal"]
            ),

            "Tax": format_currency(
                invoice["tax_amount"]
            ),

            "Total Amount": format_currency(
                invoice["total_amount"]
            ),

            "Currency": invoice["currency"],

            "Payment Status": invoice["payment_status"],
        })

    return pd.DataFrame(
        rows,
        columns=columns,
    )


# =========================================================
# 06. AI INVOICE MATCHING PROMPT
# =========================================================

def build_invoice_matching_prompt(
    invoice_id: str,
) -> str:

    if not isinstance(invoice_id, str):

        raise ValueError("Invalid invoice identifier.")

    identifier = invoice_id.strip().upper()

    if not re.fullmatch(
        r"INV[0-9]{4,10}",
        identifier,
    ):

        raise ValueError("Invalid invoice identifier.")

    return (
        f"Perform three-way invoice matching for "
        f"invoice {identifier} using the match_invoice "
        f"tool. Compare the invoice with its purchase "
        f"order and accepted goods receipts. "
        f"Report the matching status, ordered quantity, "
        f"received quantity, invoiced quantity, "
        f"agreed unit price, invoiced unit price, "
        f"financial discrepancies, hold reasons "
        f"and payment recommendation. "
        f"Use verified tool results only. "
        f"Explain missing information explicitly. "
        f"Do not authorize or execute any payment."
    )


# =========================================================
# 07. RECONCILIATION KPI CARDS
# =========================================================

def render_matching_overview(
    statistics: dict,
) -> None:

    metrics = calculate_matching_metrics(
        statistics
    )

    columns = st.columns(4)

    with columns[0]:

        metric_card(
            label="Total Invoices",
            value=format_count(metrics["total"]),
            description="All reconciliation records",
            icon="receipt",
            variant="primary",
        )

    with columns[1]:

        metric_card(
            label="Matched",
            value=format_count(metrics["matched"]),
            description=(
                format_percentage(metrics["match_rate"])
                + " match rate"
            ),
            icon="check",
            variant="success",
        )

    with columns[2]:

        metric_card(
            label="On Hold",
            value=format_count(metrics["on_hold"]),
            description="Receipt or review dependencies",
            icon="clock",
            variant="warning",
        )

    with columns[3]:

        metric_card(
            label="Mismatched",
            value=format_count(metrics["mismatched"]),
            description="Financial or business exceptions",
            icon="alert",
            variant="danger",
        )

    left, right = st.columns([3, 2])

    with left:

        with st.container(border=True):

            panel_header(
                "Invoice Reconciliation",
                "Database-wide matching distribution",
            )

            render_chart(
                invoice_matching_chart(
                    metrics["matched"],
                    metrics["on_hold"],
                    metrics["mismatched"],
                ),
                key="invoice_matching_distribution",
            )

    with right:

        with st.container(border=True):

            panel_header(
                "Financial Risk Overview",
                "Reconciliation exception indicators",
            )

            st.metric(
                "Exception Count",
                format_count(metrics["exceptions"]),
            )

            st.metric(
                "Exception Rate",
                format_percentage(
                    metrics["exception_rate"]
                ),
            )

            st.metric(
                "Mismatch Rate",
                format_percentage(
                    metrics["mismatch_rate"]
                ),
            )

            rate = metrics["exception_rate"]

            if rate is not None:

                st.progress(
                    float(rate) / 100
                )

            st.caption(
                "Exceptions include both held "
                "and mismatched invoices."
            )

    st.caption(
        "Matching statistics are calculated by "
        "the backend for the entire synthetic dataset. "
        "They are independent of directory filters."
    )


# =========================================================
# 08. FINANCIAL KPI CARDS
# =========================================================

def render_invoice_financial_metrics(
    metrics: dict,
) -> None:

    columns = st.columns(3)

    with columns[0]:

        metric_card(
            label="Invoice Value",
            value=format_currency(
                metrics["total_amount"]
            ),
            description="Billed value in current results",
            icon="receipt",
            variant="primary",
        )

    with columns[1]:

        metric_card(
            label="Pending Invoice Value",
            value=format_currency(
                metrics["pending_amount"]
            ),
            description="Not an authorized payable amount",
            icon="clock",
            variant="warning",
        )

    with columns[2]:

        metric_card(
            label="Recorded Tax",
            value=format_currency(
                metrics["total_tax"]
            ),
            description="Tax recorded on invoices",
            icon="chart",
            variant="primary",
        )


# =========================================================
# 09. INVOICE DIRECTORY INTERFACE
# =========================================================

def render_invoice_directory(
    invoices: list[dict],
) -> None:

    with st.container(border=True):

        panel_header(
            "Invoice Directory",
            "Search and inspect financial records",
        )

        search = st.text_input(
            "Search invoice, PO, supplier or product ID",
            placeholder="Example: INV0002",
            key="invoice_directory_search",
        )

        left, right = st.columns(2)

        statuses = sorted({
            invoice["payment_status"]
            for invoice in invoices
        })

        suppliers = sorted({
            invoice["supplier_id"]
            for invoice in invoices
        })

        with left:

            payment_status = st.selectbox(
                "Payment status",
                options=[
                    "All statuses",
                    *statuses,
                ],
                key="invoice_payment_filter",
            )

        with right:

            supplier_id = st.selectbox(
                "Supplier",
                options=[
                    "All suppliers",
                    *suppliers,
                ],
                key="invoice_supplier_filter",
            )

        minimum_amount = st.number_input(
            "Minimum invoice amount (INR)",
            min_value=0,
            max_value=1000000000,
            value=0,
            step=10000,
            key="invoice_minimum_amount",
        )

        filtered = filter_invoices(
            invoices,
            search=search,
            payment_status=payment_status,
            supplier_id=supplier_id,
            minimum_amount=minimum_amount,
        )

        metrics = calculate_invoice_metrics(
            filtered
        )

        render_invoice_financial_metrics(
            metrics
        )

        st.caption(
            f"{len(filtered)} matching invoice records"
        )

        if not filtered:

            st.info(
                "No invoices match the selected filters."
            )

            return

        st.dataframe(
            build_invoice_table(filtered),
            hide_index=True,
            width="stretch",
        )

        st.caption(
            "Payment status is not the same "
            "as three-way matching status."
        )


# =========================================================
# 10. INDIVIDUAL INVOICE INSPECTION
# =========================================================

def render_invoice_details(
    invoice: dict,
) -> None:

    with st.container(border=True):

        panel_header(
            "Invoice Details",
            invoice["invoice_id"],
        )

        status_badge(
            invoice["payment_status"]
        )

        left, right = st.columns(2)

        with left:

            st.caption("Purchase Order")

            st.text(invoice["po_id"])

            st.caption("Supplier ID")

            st.text(invoice["supplier_id"])

        with right:

            st.caption("Product ID")

            st.text(invoice["product_id"])

            st.caption("Invoice Date")

            st.text(
                format_date(invoice["invoice_date"])
            )

        columns = st.columns(2)

        columns[0].metric(
            "Invoiced Quantity",
            format_count(invoice["quantity"]),
        )

        columns[1].metric(
            "Invoiced Unit Price",
            format_currency(invoice["unit_price"]),
        )

        st.divider()

        columns = st.columns(3)

        columns[0].metric(
            "Subtotal",
            format_currency(invoice["subtotal"]),
        )

        columns[1].metric(
            "Recorded Tax",
            format_currency(invoice["tax_amount"]),
        )

        columns[2].metric(
            "Invoice Total",
            format_currency(invoice["total_amount"]),
        )

        st.caption(
            "These values are recorded invoice amounts, "
            "not independently validated payable amounts."
        )


# =========================================================
# 11. AI MATCHING EXECUTION
# =========================================================

def analyze_invoice(
    api_client: ProcureAIAPIClient,
    invoice_id: str,
) -> None:

    pending_count = sum(
        review.get("approval_status") == "PENDING"
        for review in st.session_state[
            REVIEW_KEY
        ].values()
    )

    if pending_count >= MAX_PENDING_REVIEWS:

        st.warning(
            "Resolve pending reviews before "
            "submitting another analysis."
        )

        return

    try:

        prompt = build_invoice_matching_prompt(
            invoice_id
        )

    except ValueError:

        st.error("Invalid invoice identifier.")

        return

    st.session_state.pop(
        RESULT_KEY,
        None,
    )

    try:

        with st.spinner(
            "Analyzing invoice and matching "
            "purchase order and goods receipts..."
        ):

            result = api_client.ask_assistant(
                prompt
            )

    except APIClientError:

        st.error(
            "Invoice analysis could not be confirmed. "
            "Check connectivity and review status "
            "before retrying. The request may already "
            "have been processed."
        )

        return

    if not validate_assistant_result(result):

        st.error(
            "Invoice analysis failed response "
            "safety validation."
        )

        return

    store_monitoring_record(result)

    store_pending_review(result)

    st.session_state[RESULT_KEY] = {
        "invoice_id": invoice_id,
        "result": result,
    }


# =========================================================
# 12. AI MATCHING RESULT INTERFACE
# =========================================================

def render_invoice_analysis_result(
    selected_invoice_id: str,
) -> None:

    stored = st.session_state.get(RESULT_KEY)

    if not isinstance(stored, dict):
        return

    if stored.get("invoice_id") != selected_invoice_id:

        st.info(
            "The latest analysis belongs to "
            "a different invoice. Analyze the selected "
            "invoice to view its results."
        )

        return

    result = stored.get("result")

    if not validate_assistant_result(result):
        return

    with st.container(border=True):

        panel_header(
            "Three-Way Matching Analysis",
            selected_invoice_id,
        )

        status_badge(
            result.get("status")
        )

        if result.get("route") != "invoice":

            st.warning(
                "The supervisor did not select "
                "the invoice matching route."
            )

        render_ai_response(
            result.get("answer")
            or "No analysis text was returned."
        )

        if (
            result.get("status")
            == "AWAITING_HUMAN_REVIEW"
        ):

            st.warning(
                "Human review is pending. "
                "Open the Review Center to "
                "acknowledge or reject this analysis."
            )

        with st.expander(
            "Agent execution details"
        ):

            st.caption("Selected agent")

            st.text(
                str(
                    result.get("selected_agent")
                    or "Unavailable"
                )
            )

            st.caption("Request ID")

            st.text(
                str(
                    result.get("request_id")
                    or "Unavailable"
                )
            )

            st.caption("Execution trace")

            for step in result.get(
                "execution_trace",
                [],
            ):

                if isinstance(step, str):

                    st.text(step[:200])

        financial_safety_badges(result)

        st.info(
            "The AI explanation is advisory. "
            "A completed analysis or acknowledged review "
            "does not authorize payment."
        )

        if st.button(
            "Clear displayed analysis",
            key="invoice_clear_analysis",
        ):

            st.session_state.pop(
                RESULT_KEY,
                None,
            )

            st.rerun()


# =========================================================
# 13. THREE-WAY MATCHING WORKSPACE
# =========================================================

def render_matching_workspace(
    api_client: ProcureAIAPIClient,
    invoices: list[dict],
) -> None:

    if not invoices:

        st.info(
            "No invoice records are available."
        )

        return

    with st.container(border=True):

        panel_header(
            "Three-Way Matching Workspace",
            "Compare invoice, purchase order "
            "and accepted goods receipts",
        )

        invoice_map = {
            invoice["invoice_id"]: invoice
            for invoice in invoices
        }

        selected_id = st.selectbox(
            "Select invoice",
            options=list(invoice_map),
            format_func=lambda identifier: (
                identifier
                + " | "
                + invoice_map[identifier]["po_id"]
            ),
            key="invoice_matching_selection",
        )

        if selected_id not in invoice_map:
            return

        invoice = invoice_map[selected_id]

        render_invoice_details(invoice)

        st.caption(
            "The backend matching engine performs "
            "financial checks. The AI agent explains "
            "the resulting findings."
        )

        if st.button(
            "Analyze Invoice with AI",
            type="primary",
            width="stretch",
            key="invoice_analyze_button",
        ):

            analyze_invoice(
                api_client,
                selected_id,
            )

    render_invoice_analysis_result(
        selected_id
    )


# =========================================================
# 14. MAIN INVOICE PAGE
# =========================================================

def render_invoices(
    api_client: ProcureAIAPIClient,
) -> None:

    initialize_copilot_state()

    page_header(
        title="Invoice Intelligence",
        description=(
            "Monitor invoice reconciliation, "
            "investigate financial exceptions "
            "and analyze payment readiness."
        ),
        breadcrumb="Workspace / Invoices",
    )

    hero_banner(
        title="Invoice Intelligence Center",
        description=(
            "Three-way matching, financial risk "
            "visibility and human-supervised analysis."
        ),
        eyebrow="FINANCIAL INTELLIGENCE",
    )

    st.caption(
        "Synthetic financial records | "
        "Live backend integration"
    )

    try:

        with st.spinner(
            "Loading invoice records..."
        ):

            response = api_client.get_invoices(
                limit=MAX_INVOICES
            )

    except APIClientError:

        st.error(
            "Invoice records are unavailable. "
            "Check connectivity and access permissions."
        )

        return

    if not validate_invoice_response(response):

        st.error(
            "Invoice records failed schema validation."
        )

        return

    invoices = response["records"]

    if len(invoices) == MAX_INVOICES:

        st.warning(
            "The retrieval limit was reached. "
            "Additional invoices may exist."
        )

    overview_tab, directory_tab, matching_tab = (
        st.tabs([
            "Reconciliation Overview",
            "Invoice Directory",
            "Three-Way Matching",
        ])
    )

    with overview_tab:

        try:

            statistics = api_client.get_dashboard()

        except APIClientError:

            st.warning(
                "Aggregate reconciliation statistics "
                "are unavailable or access is restricted."
            )

        else:

            if validate_matching_statistics(
                statistics
            ):

                render_matching_overview(
                    statistics
                )

            else:

                st.error(
                    "Reconciliation statistics "
                    "failed validation."
                )

    with directory_tab:

        render_invoice_directory(
            invoices
        )

    with matching_tab:

        render_matching_workspace(
            api_client,
            invoices,
        )

    security_panel(
        "ProcureAI provides financial reconciliation "
        "and advisory intelligence only. "
        "Human oversight is mandatory. "
        "Purchase authorization, payment authorization "
        "and payment execution are disabled."
    )

    app_footer()
