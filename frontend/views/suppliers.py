
"""
ProcureAI - Enterprise Supplier Intelligence.

Version 1.1.0
Aligned with the verified FastAPI supplier response schema.
"""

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
    supplier_risk_chart,
    supplier_performance_chart,
    render_chart,
)

from frontend.components.status_badges import (
    risk_badge,
    verification_badge,
)

from frontend.utils.formatters import (
    format_count,
    format_score,
    format_days,
    format_percentage,
    calculate_percentage,
)


PAGE_VERSION = "1.1.0"

MAX_SUPPLIERS = 50

VALID_RISK_LEVELS = (
    "Low",
    "Medium",
    "High",
)


# =========================================================
# 01. SUPPLIER DATA VALIDATION
# =========================================================

def validate_supplier_record(
    supplier: dict,
) -> bool:

    if not isinstance(supplier, dict):
        return False

    for field in (
        "supplier_id",
        "supplier_name",
        "city",
    ):

        value = supplier.get(field)

        if not isinstance(value, str) or not value.strip():
            return False

    if type(supplier.get("verified")) is not bool:
        return False

    if supplier.get("risk_level") not in VALID_RISK_LEVELS:
        return False

    for field in (
        "quality_score",
        "delivery_score",
    ):

        value = supplier.get(field)

        if type(value) not in (int, float):
            return False

        if not 0 <= value <= 100:
            return False

    payment_terms = supplier.get("payment_terms_days")

    if type(payment_terms) is not int or payment_terms < 0:
        return False

    return True


def validate_supplier_response(
    response: dict,
) -> bool:

    if not isinstance(response, dict):
        return False

    if response.get("data_type") != "synthetic":
        return False

    records = response.get("records")

    if not isinstance(records, list):
        return False

    returned_count = response.get("returned_count")

    if type(returned_count) is not int:
        return False

    if returned_count != len(records):
        return False

    if len(records) > MAX_SUPPLIERS:
        return False

    if not all(
        validate_supplier_record(record)
        for record in records
    ):
        return False

    identifiers = [
        record["supplier_id"]
        for record in records
    ]

    return len(identifiers) == len(set(identifiers))


# =========================================================
# 02. BASELINE SUPPLIER ELIGIBILITY
# =========================================================

def is_baseline_eligible(
    supplier: dict,
) -> bool:

    return (
        supplier.get("verified") is True
        and supplier.get("risk_level") in (
            "Low",
            "Medium",
        )
    )


# =========================================================
# 03. SUPPLIER FILTERING
# =========================================================

def filter_suppliers(
    suppliers: list[dict],
    search: str = "",
    city: str = "All cities",
    verification: str = "All suppliers",
    risk: str = "All levels",
    minimum_quality: int = 0,
    minimum_delivery: int = 0,
    eligible_only: bool = False,
) -> list[dict]:

    filtered = []

    query = search.strip().casefold()

    for supplier in suppliers:

        if query:

            searchable = (
                supplier["supplier_id"]
                + " "
                + supplier["supplier_name"]
            ).casefold()

            if query not in searchable:
                continue

        if city != "All cities":

            if supplier["city"].casefold() != city.casefold():
                continue

        if verification == "Verified":

            if supplier["verified"] is not True:
                continue

        elif verification == "Unverified":

            if supplier["verified"] is not False:
                continue

        if risk != "All levels":

            if supplier["risk_level"] != risk:
                continue

        if supplier["quality_score"] < minimum_quality:
            continue

        if supplier["delivery_score"] < minimum_delivery:
            continue

        if eligible_only:

            if not is_baseline_eligible(supplier):
                continue

        filtered.append(supplier)

    return filtered


# =========================================================
# 04. SUPPLIER METRICS
# =========================================================

def calculate_supplier_metrics(
    suppliers: list[dict],
) -> dict:

    total = len(suppliers)

    verified = sum(
        supplier["verified"] is True
        for supplier in suppliers
    )

    eligible = sum(
        is_baseline_eligible(supplier)
        for supplier in suppliers
    )

    high_risk = sum(
        supplier["risk_level"] == "High"
        for supplier in suppliers
    )

    average_quality = (
        sum(
            supplier["quality_score"]
            for supplier in suppliers
        ) / total
        if total
        else None
    )

    average_delivery = (
        sum(
            supplier["delivery_score"]
            for supplier in suppliers
        ) / total
        if total
        else None
    )

    return {
        "total": total,
        "verified": verified,
        "eligible": eligible,
        "high_risk": high_risk,
        "unverified": total - verified,
        "verification_rate": calculate_percentage(
            verified,
            total,
        ),
        "eligibility_rate": calculate_percentage(
            eligible,
            total,
        ),
        "average_quality": average_quality,
        "average_delivery": average_delivery,
    }


# =========================================================
# 05. KPI CARDS
# =========================================================

def render_supplier_metrics(
    metrics: dict,
) -> None:

    columns = st.columns(4)

    with columns[0]:

        metric_card(
            label="Suppliers",
            value=format_count(metrics["total"]),
            description="Suppliers in current results",
            icon="users",
            variant="primary",
        )

    with columns[1]:

        metric_card(
            label="Verified Suppliers",
            value=format_count(metrics["verified"]),
            description=format_percentage(
                metrics["verification_rate"]
            ) + " verification rate",
            icon="check",
            variant="success",
        )

    with columns[2]:

        metric_card(
            label="Baseline Eligible",
            value=format_count(metrics["eligible"]),
            description="Verified and non-high-risk",
            icon="shield",
            variant="success",
        )

    with columns[3]:

        metric_card(
            label="High-Risk Suppliers",
            value=format_count(metrics["high_risk"]),
            description="Excluded by baseline rules",
            icon="alert",
            variant="danger",
        )


# =========================================================
# 06. FILTER CONTROLS
# =========================================================

def render_supplier_filters(
    suppliers: list[dict],
) -> dict:

    cities = sorted({
        supplier["city"]
        for supplier in suppliers
    })

    with st.container(border=True):

        panel_header(
            "Supplier Discovery",
            "Search and filter supplier records",
        )

        search = st.text_input(
            "Search supplier name or ID",
            placeholder="Example: SUP001 or Kale",
            key="supplier_search",
        )

        columns = st.columns(3)

        with columns[0]:

            city = st.selectbox(
                "City",
                options=["All cities"] + cities,
                key="supplier_city",
            )

        with columns[1]:

            verification = st.selectbox(
                "Verification",
                options=[
                    "All suppliers",
                    "Verified",
                    "Unverified",
                ],
                key="supplier_verification",
            )

        with columns[2]:

            risk = st.selectbox(
                "Risk level",
                options=[
                    "All levels",
                    *VALID_RISK_LEVELS,
                ],
                key="supplier_risk",
            )

        left, right = st.columns(2)

        with left:

            minimum_quality = st.slider(
                "Minimum quality score",
                min_value=0,
                max_value=100,
                value=0,
                key="supplier_quality",
            )

        with right:

            minimum_delivery = st.slider(
                "Minimum delivery score",
                min_value=0,
                max_value=100,
                value=0,
                key="supplier_delivery",
            )

        eligible_only = st.checkbox(
            "Show baseline-eligible suppliers only",
            key="supplier_eligible_only",
        )

    return {
        "search": search,
        "city": city,
        "verification": verification,
        "risk": risk,
        "minimum_quality": minimum_quality,
        "minimum_delivery": minimum_delivery,
        "eligible_only": eligible_only,
    }


# =========================================================
# 07. SUPPLIER TABLE
# =========================================================

def build_supplier_table(
    suppliers: list[dict],
) -> pd.DataFrame:

    columns = [
        "Supplier ID",
        "Supplier Name",
        "City",
        "Verified",
        "Risk Level",
        "Quality Score",
        "Delivery Score",
        "Payment Terms",
        "Baseline Eligible",
    ]

    rows = []

    for supplier in suppliers:

        rows.append({

            "Supplier ID": supplier["supplier_id"],

            "Supplier Name": supplier["supplier_name"],

            "City": supplier["city"],

            "Verified": supplier["verified"],

            "Risk Level": supplier["risk_level"],

            "Quality Score": supplier["quality_score"],

            "Delivery Score": supplier["delivery_score"],

            "Payment Terms": format_days(
                supplier.get("payment_terms_days")
            ),

            "Baseline Eligible": is_baseline_eligible(
                supplier
            ),
        })

    return pd.DataFrame(
        rows,
        columns=columns,
    )


def render_supplier_table(
    suppliers: list[dict],
) -> None:

    with st.container(border=True):

        panel_header(
            "Supplier Directory",
            f"{len(suppliers)} matching supplier records",
        )

        if not suppliers:

            st.info(
                "No suppliers match the current filters."
            )

            return

        dataframe = build_supplier_table(suppliers)

        st.dataframe(
            dataframe,
            width="stretch",
            hide_index=True,
            column_config={

                "Verified":
                    st.column_config.CheckboxColumn(
                        "Verified"
                    ),

                "Baseline Eligible":
                    st.column_config.CheckboxColumn(
                        "Eligible"
                    ),

                "Quality Score":
                    st.column_config.ProgressColumn(
                        "Quality Score",
                        min_value=0,
                        max_value=100,
                        format="%d",
                    ),

                "Delivery Score":
                    st.column_config.ProgressColumn(
                        "Delivery Score",
                        min_value=0,
                        max_value=100,
                        format="%d",
                    ),
            },
        )


# =========================================================
# 08. SUPPLIER ANALYTICS
# =========================================================

def render_supplier_analytics(
    suppliers: list[dict],
) -> None:

    # Provide the name alias for compatibility with
    # the previously developed chart component.
    chart_records = [
        {
            **supplier,
            "name": supplier["supplier_name"],
        }
        for supplier in suppliers
    ]

    left, right = st.columns(2)

    with left:

        with st.container(border=True):

            panel_header(
                "Supplier Risk Distribution",
                "Risk classification of filtered suppliers",
            )

            render_chart(
                supplier_risk_chart(chart_records),
                key="supplier_risk_distribution",
            )

    with right:

        with st.container(border=True):

            panel_header(
                "Supplier Performance",
                "Quality and delivery score comparison",
            )

            render_chart(
                supplier_performance_chart(
                    chart_records,
                    limit=10,
                ),
                key="supplier_performance_comparison",
            )

            st.caption(
                "Displays up to 10 suppliers "
                "from the current filtered results."
            )


# =========================================================
# 09. SUPPLIER PROFILE
# =========================================================

def render_supplier_profile(
    suppliers: list[dict],
) -> None:

    if not suppliers:
        return

    with st.container(border=True):

        panel_header(
            "Supplier Profile",
            "Inspect individual supplier eligibility",
        )

        supplier_map = {
            supplier["supplier_id"]: supplier
            for supplier in suppliers
        }

        selection_key = "supplier_profile_selection"

        if (
            selection_key in st.session_state
            and st.session_state[selection_key]
            not in supplier_map
        ):

            del st.session_state[selection_key]

        selected_id = st.selectbox(
            "Select supplier",
            options=list(supplier_map),
            format_func=lambda identifier: (
                identifier
                + " — "
                + supplier_map[identifier]["supplier_name"]
            ),
            key=selection_key,
        )

        if selected_id not in supplier_map:
            return

        supplier = supplier_map[selected_id]

        st.text(supplier["supplier_name"])

        st.caption(
            f"{supplier['supplier_id']} | "
            f"{supplier['city']}"
        )

        left, right = st.columns(2)

        with left:

            verification_badge(
                supplier["verified"]
            )

        with right:

            risk_badge(
                supplier["risk_level"]
            )

        columns = st.columns(3)

        columns[0].metric(
            "Quality",
            format_score(
                supplier["quality_score"]
            ),
        )

        columns[1].metric(
            "Delivery",
            format_score(
                supplier["delivery_score"]
            ),
        )

        columns[2].metric(
            "Payment Terms",
            format_days(
                supplier.get("payment_terms_days")
            ),
        )

        if is_baseline_eligible(supplier):

            st.success(
                "Supplier satisfies baseline eligibility. "
                "Quotation-specific and policy checks "
                "are still required."
            )

        else:

            reasons = []

            if not supplier["verified"]:

                reasons.append(
                    "Supplier verification is incomplete."
                )

            if supplier["risk_level"] == "High":

                reasons.append(
                    "Supplier has a high-risk classification."
                )

            st.warning(
                "Supplier does not satisfy baseline eligibility."
            )

            for reason in reasons:

                st.write(reason)


# =========================================================
# 10. MAIN SUPPLIER PAGE
# =========================================================

def render_suppliers(
    api_client: ProcureAIAPIClient,
) -> None:

    page_header(
        title="Supplier Intelligence",
        description=(
            "Discover suppliers, evaluate baseline "
            "eligibility and analyze supplier risk."
        ),
        breadcrumb="Workspace / Suppliers",
    )

    hero_banner(
        title="Supplier Management Center",
        description=(
            "Data-driven supplier discovery, verification "
            "and procurement risk visibility."
        ),
        eyebrow="SUPPLIER INTELLIGENCE",
    )

    left, right = st.columns([4, 1])

    with left:

        st.caption(
            "Synthetic supplier records • Live API data"
        )

    with right:

        st.button(
            "Refresh suppliers",
            key="supplier_refresh",
            width="stretch",
        )

    try:

        with st.spinner("Loading supplier records..."):

            response = api_client.get_suppliers(
                limit=MAX_SUPPLIERS
            )

    except APIClientError:

        st.error(
            "Supplier records are unavailable. "
            "Check connectivity and access permissions."
        )

        return

    if not validate_supplier_response(response):

        st.error(
            "Supplier data failed validation "
            "and cannot be displayed safely."
        )

        return

    suppliers = response["records"]

    st.caption(
        f"Loaded {len(suppliers)} supplier records. "
        f"API retrieval limit: {MAX_SUPPLIERS}."
    )

    if len(suppliers) == MAX_SUPPLIERS:

        st.warning(
            "The retrieval limit was reached. "
            "Additional supplier records may exist."
        )

    filters = render_supplier_filters(suppliers)

    filtered = filter_suppliers(
        suppliers,
        **filters,
    )

    metrics = calculate_supplier_metrics(
        filtered
    )

    st.subheader("Supplier Overview")

    render_supplier_metrics(metrics)

    render_supplier_table(filtered)

    if filtered:

        render_supplier_analytics(filtered)

        render_supplier_profile(filtered)

    security_panel(
        "Baseline supplier eligibility does not "
        "constitute purchase authorization. "
        "All procurement decisions require "
        "additional checks and human oversight."
    )

    app_footer()
