
"""
ProcureAI - Enterprise Analytics Components.

Reusable interactive Plotly visualizations for
procurement intelligence, supplier risk, invoice
reconciliation and AI observability.
"""

import math
from collections import Counter
from typing import Any

import plotly.graph_objects as go
import streamlit as st


COMPONENT_VERSION = "1.0.0"


# =========================================================
# 01. ENTERPRISE COLOR PALETTE
# =========================================================

COLORS = {
    "primary": "#2563EB",
    "primary_light": "#60A5FA",
    "navy": "#0F172A",
    "indigo": "#4F46E5",
    "cyan": "#0EA5E9",
    "success": "#10B981",
    "warning": "#F59E0B",
    "danger": "#EF4444",
    "slate": "#64748B",
    "border": "#E2E8F0",
    "surface": "#FFFFFF",
    "background": "#F8FAFC",
    "purple": "#7C3AED",
}


CHART_CONFIG = {
    "displaylogo": False,
    "responsive": True,
    "scrollZoom": False,
    "modeBarButtonsToRemove": [
        "lasso2d",
        "select2d",
    ],
    "toImageButtonOptions": {
        "format": "png",
        "filename": "procureai_analytics",
        "scale": 2,
    },
}


# =========================================================
# 02. NUMERIC VALIDATION
# =========================================================

def safe_number(
    value: Any,
    default: float = 0.0,
) -> float:
    """Convert valid nonnegative numeric values."""

    if isinstance(value, bool):
        return default

    try:
        number = float(value)

        if not math.isfinite(number):
            return default

        if number < 0:
            return default

        return number

    except (ValueError, TypeError, OverflowError):
        return default


def safe_count(value: Any) -> int:
    """Convert a value into a nonnegative count."""

    return int(safe_number(value))


# =========================================================
# 03. GLOBAL CHART THEME
# =========================================================

def apply_chart_theme(
    fig: go.Figure,
    height: int = 320,
    show_legend: bool = False,
) -> go.Figure:
    """Apply the shared enterprise chart theme."""

    fig.update_layout(
        template="plotly_white",
        height=height,
        autosize=True,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",

        font={
            "family": "Inter, Segoe UI, Arial",
            "size": 12,
            "color": COLORS["slate"],
        },

        margin={
            "l": 15,
            "r": 25,
            "t": 25,
            "b": 20,
        },

        showlegend=show_legend,

        legend={
            "orientation": "h",
            "yanchor": "top",
            "y": -0.12,
            "xanchor": "center",
            "x": 0.5,
            "font": {
                "size": 11,
                "color": COLORS["slate"],
            },
        },

        hoverlabel={
            "bgcolor": COLORS["navy"],
            "bordercolor": COLORS["navy"],
            "font": {
                "color": "#FFFFFF",
                "size": 12,
            },
        },

        bargap=0.35,
    )

    fig.update_xaxes(
        showgrid=False,
        zeroline=False,
        showline=False,
        fixedrange=True,
    )

    fig.update_yaxes(
        gridcolor=COLORS["border"],
        zeroline=False,
        showline=False,
        fixedrange=True,
    )

    return fig


# =========================================================
# 04. EMPTY STATE
# =========================================================

def empty_chart(
    message: str = "No data available",
    height: int = 300,
) -> go.Figure:
    """Render an empty chart without fake data."""

    fig = go.Figure()

    fig.add_annotation(
        text=message,
        x=0.5,
        y=0.5,
        xref="paper",
        yref="paper",
        showarrow=False,
        font={
            "size": 14,
            "color": COLORS["slate"],
        },
    )

    apply_chart_theme(fig, height=height)

    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)

    return fig


# =========================================================
# 05. INVOICE RECONCILIATION DONUT
# =========================================================

def invoice_matching_chart(
    matched: int,
    on_hold: int,
    mismatched: int,
) -> go.Figure:
    """Visualize three-way invoice matching results."""

    values = [
        safe_count(matched),
        safe_count(on_hold),
        safe_count(mismatched),
    ]

    total = sum(values)

    if total == 0:
        return empty_chart(
            "No invoice matching data available"
        )

    fig = go.Figure(
        data=[
            go.Pie(
                labels=[
                    "Matched",
                    "On Hold",
                    "Mismatch",
                ],

                values=values,
                hole=0.72,
                sort=False,
                direction="clockwise",
                rotation=0,

                marker={
                    "colors": [
                        COLORS["success"],
                        COLORS["warning"],
                        COLORS["danger"],
                    ],
                    "line": {
                        "color": "#FFFFFF",
                        "width": 3,
                    },
                },

                textinfo="none",

                hovertemplate=(
                    "<b>%{label}</b><br>"
                    "Invoices: %{value}<br>"
                    "Share: %{percent}"
                    "<extra></extra>"
                ),
            )
        ]
    )

    fig.add_annotation(
        text=f"<b>{total:,}</b>",
        x=0.5,
        y=0.55,
        showarrow=False,
        font={
            "size": 34,
            "color": COLORS["navy"],
        },
    )

    fig.add_annotation(
        text="TOTAL INVOICES",
        x=0.5,
        y=0.42,
        showarrow=False,
        font={
            "size": 10,
            "color": COLORS["slate"],
        },
    )

    apply_chart_theme(
        fig,
        height=330,
        show_legend=True,
    )

    fig.update_layout(
        margin={
            "l": 20,
            "r": 20,
            "t": 15,
            "b": 60,
        }
    )

    return fig


# =========================================================
# 06. SUPPLIER ELIGIBILITY
# =========================================================

def supplier_eligibility_chart(
    total: int,
    verified: int,
    eligible: int,
) -> go.Figure:
    """Compare supplier eligibility counts."""

    labels = [
        "Total Suppliers",
        "Verified Suppliers",
        "Eligible Suppliers",
    ]

    values = [
        safe_count(total),
        safe_count(verified),
        safe_count(eligible),
    ]

    if sum(values) == 0:
        return empty_chart(
            "No supplier data available"
        )

    fig = go.Figure(
        go.Bar(
            x=values,
            y=labels,
            orientation="h",

            marker={
                "color": [
                    COLORS["primary"],
                    COLORS["cyan"],
                    COLORS["success"],
                ],
                "line": {"width": 0},
            },

            text=values,
            textposition="outside",
            cliponaxis=False,

            hovertemplate=(
                "<b>%{y}</b><br>"
                "Suppliers: %{x}"
                "<extra></extra>"
            ),
        )
    )

    apply_chart_theme(fig, height=330)

    fig.update_yaxes(
        autorange="reversed",
        showgrid=False,
    )

    fig.update_xaxes(
        range=[0, max(values) * 1.25],
        showgrid=True,
        gridcolor=COLORS["border"],
        dtick=1 if max(values) <= 10 else None,
    )

    fig.update_layout(
        margin={
            "l": 15,
            "r": 35,
            "t": 25,
            "b": 25,
        },
        bargap=0.55,
    )

    return fig


# =========================================================
# 07. PROCUREMENT OPERATIONS OVERVIEW
# =========================================================

def procurement_operations_chart(
    statistics: dict,
) -> go.Figure:
    """Compare actual procurement entity counts."""

    labels = [
        "Products",
        "Quotations",
        "Purchase Orders",
        "Goods Receipts",
        "Invoices",
    ]

    values = [
        safe_count(statistics.get("total_products")),
        safe_count(statistics.get("total_quotations")),
        safe_count(
            statistics.get("total_purchase_orders")
        ),
        safe_count(
            statistics.get("total_goods_receipts")
        ),
        safe_count(statistics.get("total_invoices")),
    ]

    if sum(values) == 0:
        return empty_chart(
            "No procurement operations data available"
        )

    fig = go.Figure(
        go.Bar(
            x=labels,
            y=values,

            marker={
                "color": [
                    COLORS["primary_light"],
                    COLORS["primary"],
                    COLORS["indigo"],
                    COLORS["cyan"],
                    COLORS["slate"],
                ],
                "line": {"width": 0},
            },

            text=values,
            textposition="outside",
            cliponaxis=False,

            hovertemplate=(
                "<b>%{x}</b><br>"
                "Records: %{y}"
                "<extra></extra>"
            ),
        )
    )

    apply_chart_theme(fig, height=340)

    fig.update_yaxes(
        range=[0, max(values) * 1.22],
        title_text="Records",
    )

    return fig


# =========================================================
# 08. SUPPLIER RISK DISTRIBUTION
# =========================================================

def supplier_risk_chart(
    suppliers: list[dict],
) -> go.Figure:
    """Visualize risk levels from returned suppliers."""

    if not suppliers:
        return empty_chart(
            "No supplier risk data available"
        )

    counts = Counter()

    for supplier in suppliers:

        risk = str(
            supplier.get("risk_level", "Unknown")
        ).strip().title()

        if risk not in {"Low", "Medium", "High"}:
            risk = "Unknown"

        counts[risk] += 1

    labels = [
        "Low",
        "Medium",
        "High",
        "Unknown",
    ]

    values = [
        counts.get(label, 0)
        for label in labels
    ]

    fig = go.Figure(
        go.Pie(
            labels=labels,
            values=values,
            hole=0.68,
            sort=False,

            marker={
                "colors": [
                    COLORS["success"],
                    COLORS["warning"],
                    COLORS["danger"],
                    COLORS["slate"],
                ],
                "line": {
                    "color": "#FFFFFF",
                    "width": 3,
                },
            },

            textinfo="none",

            hovertemplate=(
                "<b>%{label} Risk</b><br>"
                "Suppliers: %{value}<br>"
                "Share: %{percent}"
                "<extra></extra>"
            ),
        )
    )

    fig.add_annotation(
        text=f"<b>{len(suppliers)}</b>",
        x=0.5,
        y=0.55,
        showarrow=False,
        font={
            "size": 30,
            "color": COLORS["navy"],
        },
    )

    fig.add_annotation(
        text="SUPPLIERS",
        x=0.5,
        y=0.42,
        showarrow=False,
        font={
            "size": 10,
            "color": COLORS["slate"],
        },
    )

    apply_chart_theme(
        fig,
        height=320,
        show_legend=True,
    )

    fig.update_layout(
        margin={
            "l": 15,
            "r": 15,
            "t": 15,
            "b": 60,
        }
    )

    return fig


# =========================================================
# 09. SUPPLIER PERFORMANCE COMPARISON
# =========================================================

def supplier_performance_chart(
    suppliers: list[dict],
    limit: int = 10,
) -> go.Figure:
    """Compare quality and delivery scores."""

    if not suppliers:
        return empty_chart(
            "No supplier performance data available"
        )

    selected = suppliers[
        :max(1, min(int(limit), 20))
    ]

    labels = [
        str(s.get("supplier_id", "Unknown"))
        for s in selected
    ]

    quality_scores = [
        min(100, safe_number(s.get("quality_score")))
        for s in selected
    ]

    delivery_scores = [
        min(100, safe_number(s.get("delivery_score")))
        for s in selected
    ]

    fig = go.Figure()

    fig.add_trace(
        go.Bar(
            name="Quality Score",
            x=labels,
            y=quality_scores,
            marker_color=COLORS["primary"],
            hovertemplate=(
                "Supplier: %{x}<br>"
                "Quality: %{y:.1f}/100"
                "<extra></extra>"
            ),
        )
    )

    fig.add_trace(
        go.Bar(
            name="Delivery Score",
            x=labels,
            y=delivery_scores,
            marker_color=COLORS["cyan"],
            hovertemplate=(
                "Supplier: %{x}<br>"
                "Delivery: %{y:.1f}/100"
                "<extra></extra>"
            ),
        )
    )

    apply_chart_theme(
        fig,
        height=350,
        show_legend=True,
    )

    fig.update_layout(
        barmode="group",
        margin={
            "l": 15,
            "r": 15,
            "t": 20,
            "b": 65,
        },
    )

    fig.update_yaxes(
        range=[0, 100],
        title_text="Score",
    )

    return fig


# =========================================================
# 10. PRODUCT CATEGORY DISTRIBUTION
# =========================================================

def product_category_chart(
    products: list[dict],
) -> go.Figure:
    """Show catalogue product counts by category."""

    if not products:
        return empty_chart(
            "No product category data available"
        )

    counts = Counter(
        str(product.get("category") or "Unknown")
        for product in products
    )

    ordered = sorted(
        counts.items(),
        key=lambda item: (-item[1], item[0]),
    )

    labels = [
        item[0] for item in ordered
    ]

    values = [
        item[1] for item in ordered
    ]

    fig = go.Figure(
        go.Bar(
            x=values,
            y=labels,
            orientation="h",
            marker_color=COLORS["primary"],
            text=values,
            textposition="outside",
            cliponaxis=False,

            hovertemplate=(
                "<b>%{y}</b><br>"
                "Products: %{x}"
                "<extra></extra>"
            ),
        )
    )

    apply_chart_theme(
        fig,
        height=max(280, 50 * len(labels)),
    )

    fig.update_yaxes(
        autorange="reversed",
        showgrid=False,
    )

    fig.update_xaxes(
        range=[0, max(values) * 1.25],
        dtick=1 if max(values) <= 10 else None,
    )

    return fig


# =========================================================
# 11. AI TOKEN USAGE
# =========================================================

def token_usage_chart(
    input_tokens: int,
    output_tokens: int,
) -> go.Figure:
    """Visualize reported LLM token consumption."""

    values = [
        safe_count(input_tokens),
        safe_count(output_tokens),
    ]

    if sum(values) == 0:
        return empty_chart(
            "No token usage recorded",
            height=260,
        )

    fig = go.Figure(
        go.Pie(
            labels=[
                "Input Tokens",
                "Output Tokens",
            ],
            values=values,
            hole=0.68,
            sort=False,

            marker={
                "colors": [
                    COLORS["primary"],
                    COLORS["purple"],
                ],
                "line": {
                    "color": "#FFFFFF",
                    "width": 3,
                },
            },

            textinfo="none",

            hovertemplate=(
                "<b>%{label}</b><br>"
                "Tokens: %{value:,}<br>"
                "Share: %{percent}"
                "<extra></extra>"
            ),
        )
    )

    fig.add_annotation(
        text=f"<b>{sum(values):,}</b>",
        x=0.5,
        y=0.55,
        showarrow=False,
        font={
            "size": 27,
            "color": COLORS["navy"],
        },
    )

    fig.add_annotation(
        text="TOTAL TOKENS",
        x=0.5,
        y=0.42,
        showarrow=False,
        font={
            "size": 10,
            "color": COLORS["slate"],
        },
    )

    apply_chart_theme(
        fig,
        height=300,
        show_legend=True,
    )

    fig.update_layout(
        margin={
            "l": 15,
            "r": 15,
            "t": 10,
            "b": 55,
        }
    )

    return fig


# =========================================================
# 12. AGENT EXECUTION LATENCY
# =========================================================

def agent_latency_chart(
    stages: dict[str, float],
) -> go.Figure:
    """Visualize measured agent stage latency."""

    if not stages:
        return empty_chart(
            "No execution latency recorded"
        )

    labels = list(stages.keys())

    values = [
        safe_number(value)
        for value in stages.values()
    ]

    if sum(values) == 0:
        return empty_chart(
            "No execution latency recorded"
        )

    fig = go.Figure(
        go.Bar(
            x=values,
            y=labels,
            orientation="h",

            marker_color=COLORS["indigo"],

            text=[
                f"{value:.3f}s"
                for value in values
            ],

            textposition="outside",
            cliponaxis=False,

            hovertemplate=(
                "<b>%{y}</b><br>"
                "Latency: %{x:.3f} seconds"
                "<extra></extra>"
            ),
        )
    )

    apply_chart_theme(
        fig,
        height=max(260, len(labels) * 55),
    )

    fig.update_yaxes(
        autorange="reversed",
        showgrid=False,
    )

    fig.update_xaxes(
        range=[0, max(values) * 1.3],
        title_text="Seconds",
    )

    return fig


# =========================================================
# 13. STREAMLIT CHART RENDERER
# =========================================================

def render_chart(
    fig: go.Figure,
    key: str | None = None,
) -> None:
    """Render an interactive enterprise chart."""

    st.plotly_chart(
        fig,
        width="stretch",
        theme=None,
        config=CHART_CONFIG,
        key=key,
    )
