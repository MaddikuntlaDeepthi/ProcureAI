
"""
ProcureAI - Enterprise Navigation Sidebar.
"""

import streamlit as st

from frontend.api_client import (
    ProcureAIAPIClient,
    APIClientError,
)

from frontend.components.cards import (
    get_icon,
    safe_text,
)


COMPONENT_VERSION = "1.0.0"


# =========================================================
# 01. APPLICATION NAVIGATION
# =========================================================

NAVIGATION = {
    "overview": {
        "label": "Overview",
        "icon": "chart",
        "description": "Executive procurement dashboard",
    },
    "ai_copilot": {
        "label": "AI Copilot",
        "icon": "sparkles",
        "description": "Agentic AI procurement assistant",
    },
    "suppliers": {
        "label": "Suppliers",
        "icon": "users",
        "description": "Supplier intelligence and risk analysis",
    },
    "procurement": {
        "label": "Procurement",
        "icon": "cart",
        "description": "Product catalogue and quotation screening",
    },
    "invoices": {
        "label": "Invoices",
        "icon": "receipt",
        "description": "Invoice intelligence and reconciliation",
    },
    "human_review": {
        "label": "Review Center",
        "icon": "shield",
        "description": "Human oversight and review decisions",
    },
    "ai_monitoring": {
        "label": "AI Monitoring",
        "icon": "activity",
        "description": "AI execution metrics and observability",
    },
}

DEFAULT_PAGE = "overview"
NAVIGATION_KEY = "procureai_navigation"


# =========================================================
# 02. NAVIGATION HELPERS
# =========================================================

def get_page_label(page: str) -> str:
    return NAVIGATION.get(
        page,
        NAVIGATION[DEFAULT_PAGE],
    )["label"]


def get_page_description(page: str) -> str:
    return NAVIGATION.get(
        page,
        NAVIGATION[DEFAULT_PAGE],
    )["description"]


def get_navigation_pages() -> list[str]:
    return list(NAVIGATION.keys())


def validate_page(page: str) -> str:
    if isinstance(page, str) and page in NAVIGATION:
        return page

    return DEFAULT_PAGE


# =========================================================
# 03. APPLICATION BRANDING
# =========================================================

def render_brand() -> None:

    icon = get_icon("package", size=27)

    st.html(f"""
    <div class="brand-container">

        <div class="brand-logo">
            {icon}
        </div>

        <div>
            <div class="brand-name">
                ProcureAI
            </div>

            <div class="brand-subtitle">
                Enterprise Intelligence
            </div>
        </div>

    </div>
    """)


def render_section_heading(heading: str) -> None:

    st.html(
        '<div class="sidebar-section">'
        f'{safe_text(heading)}'
        '</div>'
    )


# =========================================================
# 04. BACKEND HEALTH RETRIEVAL
# =========================================================

def fetch_backend_health(
    api_client: ProcureAIAPIClient,
) -> dict:

    try:

        result = api_client.get_health()

        status = result.get("status", "unknown")

        if status not in (
            "healthy",
            "degraded",
            "unhealthy",
        ):
            status = "unknown"

        database = result.get("database_connected")

        financial = result.get(
            "financial_execution_enabled"
        )

        return {
            "status": status,

            "database_connected": (
                database
                if isinstance(database, bool)
                else None
            ),

            "financial_execution_enabled": (
                financial
                if isinstance(financial, bool)
                else None
            ),

            "api_version": str(
                result.get("api_version", "Unknown")
            )[:30],
        }

    except APIClientError:

        return {
            "status": "unavailable",
            "database_connected": None,
            "financial_execution_enabled": None,
            "api_version": "Unknown",
        }


# =========================================================
# 05. HEALTH STATUS CONFIGURATION
# =========================================================

def get_health_config(status: str) -> dict:

    configurations = {

        "healthy": {
            "label": "Backend Operational",
            "color": "#34D399",
            "text": "#A7F3D0",
            "background": "rgba(16,185,129,0.10)",
            "border": "rgba(16,185,129,0.25)",
        },

        "degraded": {
            "label": "Backend Degraded",
            "color": "#FBBF24",
            "text": "#FDE68A",
            "background": "rgba(245,158,11,0.10)",
            "border": "rgba(245,158,11,0.25)",
        },

        "unhealthy": {
            "label": "Backend Unhealthy",
            "color": "#F87171",
            "text": "#FECACA",
            "background": "rgba(239,68,68,0.10)",
            "border": "rgba(239,68,68,0.25)",
        },

        "unavailable": {
            "label": "Backend Unavailable",
            "color": "#F87171",
            "text": "#FECACA",
            "background": "rgba(239,68,68,0.10)",
            "border": "rgba(239,68,68,0.25)",
        },

        "unknown": {
            "label": "Health Unknown",
            "color": "#94A3B8",
            "text": "#CBD5E1",
            "background": "rgba(148,163,184,0.10)",
            "border": "rgba(148,163,184,0.25)",
        },
    }

    return configurations.get(
        status,
        configurations["unknown"],
    )


# =========================================================
# 06. SYSTEM HEALTH PANEL
# =========================================================

def render_system_health(health: dict) -> None:

    config = get_health_config(
        health.get("status", "unknown")
    )

    st.html(f"""
    <div class="system-health"
        style="
            background:{config['background']};
            border-color:{config['border']};
            color:{config['text']};
        ">

        <span class="health-indicator"
            style="
                background:{config['color']};
                box-shadow:none;
            ">
        </span>

        {safe_text(config['label'])}

    </div>
    """)

    database = health.get("database_connected")

    if database is True:
        label = "Database Connected"
        color = "#6EE7B7"

    elif database is False:
        label = "Database Disconnected"
        color = "#FCA5A5"

    else:
        label = "Database Status Unknown"
        color = "#94A3B8"

    st.html(f"""
    <div style="
        color:{color};
        font-size:12px;
        padding:8px 4px;
    ">
        {safe_text(label)}
    </div>
    """)


# =========================================================
# 07. FINANCIAL SAFETY STATUS
# =========================================================

def render_financial_safety(health: dict) -> None:

    enabled = health.get(
        "financial_execution_enabled"
    )

    if enabled is False:
        label = "Financial Execution Disabled"
        color = "#6EE7B7"

    elif enabled is True:
        label = "Warning: Financial Execution Enabled"
        color = "#FCA5A5"

    else:
        label = "Financial Safety Status Unknown"
        color = "#FDE68A"

    icon = get_icon("shield", size=16)

    st.html(f"""
    <div style="
        display:flex;
        align-items:center;
        gap:8px;
        padding:10px 4px;
        font-size:11px;
        color:{color};
    ">
        {icon}
        <span>{safe_text(label)}</span>
    </div>
    """)


# =========================================================
# 08. SIDEBAR FOOTER
# =========================================================

def render_sidebar_footer(api_version: str) -> None:

    st.html(f"""
    <div class="sidebar-footer">

        <strong style="color:#E2E8F0;">
            ProcureAI
        </strong>

        <br>

        API Version: {safe_text(api_version)}

        <br>

        Synthetic Demonstration Environment

        <br>

        Human Oversight Required

    </div>
    """)


# =========================================================
# 09. MAIN SIDEBAR RENDERER
# =========================================================

def render_sidebar(
    api_client: ProcureAIAPIClient,
) -> str:

    with st.sidebar:

        render_brand()

        render_section_heading("Workspace")

        pages = get_navigation_pages()

        current_page = validate_page(
            st.session_state.get(
                NAVIGATION_KEY,
                DEFAULT_PAGE,
            )
        )

        if (
            NAVIGATION_KEY not in st.session_state
            or st.session_state[NAVIGATION_KEY]
            != current_page
        ):
            st.session_state[
                NAVIGATION_KEY
            ] = current_page

        selected_page = st.radio(
            label="Application Navigation",
            options=pages,
            format_func=get_page_label,
            key=NAVIGATION_KEY,
            label_visibility="collapsed",
        )

        st.divider()

        render_section_heading("System Status")

        health = fetch_backend_health(api_client)

        render_system_health(health)

        render_financial_safety(health)

        st.divider()

        render_sidebar_footer(
            health.get("api_version", "Unknown")
        )

    return validate_page(selected_page)
