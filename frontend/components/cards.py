
"""
ProcureAI - Reusable Enterprise UI Cards.

Provides consistent metric cards, page headers,
hero banners and informational panels.
"""

from html import escape

import streamlit as st


COMPONENT_VERSION = "1.0.0"


# =========================================================
# 01. SVG ICON LIBRARY
# =========================================================

ICONS = {
    "users": """
        <path d="M16 21v-2a4 4 0 0 0-4-4H6
                 a4 4 0 0 0-4 4v2"/>
        <circle cx="9" cy="7" r="4"/>
        <path d="M22 21v-2a4 4 0 0 0-3-3.87"/>
        <path d="M16 3.13a4 4 0 0 1 0 7.75"/>
    """,

    "package": """
        <path d="M12 22 3 17V7l9-5 9 5v10z"/>
        <path d="m3 7 9 5 9-5"/>
        <path d="M12 12v10"/>
        <path d="m7.5 4.5 9 5"/>
    """,

    "quotation": """
        <rect x="5" y="3" width="14" height="18"
              rx="2"/>
        <path d="M8 8h8M8 12h8M8 16h5"/>
    """,

    "cart": """
        <circle cx="9" cy="21" r="1"/>
        <circle cx="20" cy="21" r="1"/>
        <path d="M1 1h4l2.68 13.39
                 a2 2 0 0 0 2 1.61h9.72
                 a2 2 0 0 0 2-1.61L23 6H6"/>
    """,

    "receipt": """
        <path d="M4 3h16v18l-4-3-4 3-4-3-4 3z"/>
        <path d="M8 8h8M8 12h8M8 16h4"/>
    """,

    "chart": """
        <path d="M3 3v18h18"/>
        <path d="m7 14 4-4 4 4 6-7"/>
    """,

    "check": """
        <circle cx="12" cy="12" r="9"/>
        <path d="m8 12 3 3 5-6"/>
    """,

    "clock": """
        <circle cx="12" cy="12" r="9"/>
        <path d="M12 7v5l3 2"/>
    """,

    "alert": """
        <path d="M10.3 3.9 2.2 18
                 a2 2 0 0 0 1.7 3h16.2
                 a2 2 0 0 0 1.7-3L13.7 3.9
                 a2 2 0 0 0-3.4 0z"/>
        <path d="M12 9v4M12 17h.01"/>
    """,

    "shield": """
        <path d="M12 22s8-4 8-11V5l-8-3-8 3v6
                 c0 7 8 11 8 11z"/>
        <path d="m9 12 2 2 4-4"/>
    """,

    "activity": """
        <path d="M2 12h5l3-8 4 16 3-8h5"/>
    """,

    "sparkles": """
        <path d="m12 3 2.5 6.5L21 12
                 l-6.5 2.5L12 21
                 l-2.5-6.5L3 12l6.5-2.5z"/>
        <path d="M5 3v4M3 5h4"/>
        <path d="M19 17v4M17 19h4"/>
    """,

    "database": """
        <ellipse cx="12" cy="5" rx="9" ry="3"/>
        <path d="M3 5v14c0 1.7 4 3 9 3
                 s9-1.3 9-3V5"/>
        <path d="M3 12c0 1.7 4 3 9 3
                 s9-1.3 9-3"/>
    """,

    "default": """
        <rect x="3" y="3" width="18" height="18"
              rx="3"/>
        <path d="M8 12h8M12 8v8"/>
    """,
}


ALLOWED_VARIANTS = {
    "primary",
    "success",
    "warning",
    "danger",
}


# =========================================================
# 02. SAFE HTML HELPERS
# =========================================================

def safe_text(value) -> str:
    """Escape dynamic content before rendering HTML."""

    return escape(
        "" if value is None else str(value),
        quote=True,
    )


def get_icon(
    icon_name: str,
    size: int = 22,
) -> str:
    """Return an SVG icon from the trusted icon library."""

    icon_content = ICONS.get(
        icon_name,
        ICONS["default"],
    )

    size = max(12, min(int(size), 48))

    return f"""
    <svg
        xmlns="http://www.w3.org/2000/svg"
        width="{size}"
        height="{size}"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        stroke-width="1.8"
        stroke-linecap="round"
        stroke-linejoin="round"
        aria-hidden="true"
    >
        {icon_content}
    </svg>
    """


# =========================================================
# 03. PREMIUM METRIC CARD
# =========================================================

def metric_card(
    label: str,
    value,
    description: str = "",
    icon: str = "default",
    variant: str = "primary",
) -> None:
    """Render a reusable enterprise KPI card."""

    if variant not in ALLOWED_VARIANTS:
        variant = "primary"

    label = safe_text(label)
    value = safe_text(value)
    description = safe_text(description)

    icon_html = get_icon(icon)

    html = f"""
    <div class="metric-card">

        <div class="metric-card-header">

            <div class="metric-label">
                {label}
            </div>

            <div class="metric-icon {variant}">
                {icon_html}
            </div>

        </div>

        <div class="metric-value">
            {value}
        </div>

        <div class="metric-description">
            {description}
        </div>

    </div>
    """

    st.html(html)


# =========================================================
# 04. PAGE HEADER
# =========================================================

def page_header(
    title: str,
    description: str = "",
    breadcrumb: str = "Workspace",
) -> None:
    """Render a consistent page heading."""

    html = f"""
    <div class="page-header">

        <div class="breadcrumb">
            {safe_text(breadcrumb)}
        </div>

        <div class="page-title">
            {safe_text(title)}
        </div>

        <div class="page-description">
            {safe_text(description)}
        </div>

    </div>
    """

    st.html(html)


# =========================================================
# 05. EXECUTIVE HERO BANNER
# =========================================================

def hero_banner(
    title: str,
    description: str,
    eyebrow: str = "ProcureAI Intelligence",
) -> None:
    """Render a premium gradient hero banner."""

    html = f"""
    <div class="hero-banner">

        <div class="hero-eyebrow">
            {safe_text(eyebrow)}
        </div>

        <div class="hero-title">
            {safe_text(title)}
        </div>

        <div class="hero-description">
            {safe_text(description)}
        </div>

    </div>
    """

    st.html(html)


# =========================================================
# 06. PANEL HEADER
# =========================================================

def panel_header(
    title: str,
    description: str = "",
) -> None:
    """Render a heading for an analytics panel."""

    html = f"""
    <div class="panel-title">
        {safe_text(title)}
    </div>

    <div class="panel-description">
        {safe_text(description)}
    </div>
    """

    st.html(html)


# =========================================================
# 07. AI COPILOT BANNER
# =========================================================

def copilot_banner(
    title: str = "ProcureAI Copilot",
    description: str = (
        "Your intelligent assistant for procurement "
        "operations, supplier intelligence, invoice "
        "matching and enterprise policies."
    ),
) -> None:
    """Render the AI assistant introduction banner."""

    html = f"""
    <div class="copilot-banner">

        <div class="copilot-title">
            {safe_text(title)}
        </div>

        <div class="copilot-description">
            {safe_text(description)}
        </div>

    </div>
    """

    st.html(html)


# =========================================================
# 08. SECURITY INFORMATION PANEL
# =========================================================

def security_panel(
    message: str,
    warning: bool = False,
) -> None:
    """Display security or compliance information."""

    panel_class = (
        "warning-panel"
        if warning
        else "security-panel"
    )

    html = f"""
    <div class="{panel_class}">
        {safe_text(message)}
    </div>
    """

    st.html(html)


# =========================================================
# 09. APPLICATION FOOTER
# =========================================================

def app_footer() -> None:
    """Render the shared application footer."""

    st.html("""
    <div class="app-footer">

        ProcureAI Enterprise Intelligence Platform
        &nbsp; | &nbsp; Version 1.0.0

        <br>

        Synthetic demonstration data
        &nbsp; | &nbsp;
        Financial execution disabled

    </div>
    """)
