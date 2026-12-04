
"""
ProcureAI - Enterprise AI Application.

Main Streamlit entry point, application routing,
enterprise styling and secure backend integration.
"""

from pathlib import Path

import streamlit as st


# =========================================================
# 01. APPLICATION CONFIGURATION
# =========================================================

st.set_page_config(
    page_title="ProcureAI | Enterprise Intelligence",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)


from frontend.api_client import (
    ProcureAIAPIClient,
    APIClientError,
)

from frontend.components.sidebar import (
    render_sidebar,
)

from frontend.views.dashboard import (
    render_dashboard,
)

from frontend.views.ai_copilot import (
    render_ai_copilot,
    initialize_copilot_state,
)

from frontend.views.suppliers import (
    render_suppliers,
)

from frontend.views.procurement import (
    render_procurement,
)

from frontend.views.invoices import (
    render_invoices,
)

from frontend.views.human_review import (
    render_human_review,
)

from frontend.views.ai_monitoring import (
    render_ai_monitoring,
)


APP_VERSION = "1.0.0"

APP_NAME = "ProcureAI"

FRONTEND_DIR = Path(__file__).resolve().parent

CSS_PATH = FRONTEND_DIR / "assets" / "styles.css"


# =========================================================
# 02. APPLICATION PAGE REGISTRY
# =========================================================

PAGE_REGISTRY = {
    "overview": render_dashboard,

    "ai_copilot": render_ai_copilot,

    "suppliers": render_suppliers,

    "procurement": render_procurement,

    "invoices": render_invoices,

    "human_review": render_human_review,

    "ai_monitoring": render_ai_monitoring,
}

DEFAULT_PAGE = "overview"


# =========================================================
# 03. ENTERPRISE DESIGN SYSTEM
# =========================================================

def load_enterprise_styles() -> bool:

    if not CSS_PATH.is_file():

        return False

    try:

        css = CSS_PATH.read_text(
            encoding="utf-8"
        )

    except (OSError, UnicodeError):

        return False

    if not css.strip():

        return False

    # CSS is loaded exclusively from the trusted
    # application asset file.

    st.html(
        f"<style>{css}</style>"
    )

    return True


# =========================================================
# 04. PAGE ROUTING
# =========================================================

def get_page_renderer(page_key: str):

    return PAGE_REGISTRY.get(
        page_key,
        PAGE_REGISTRY[DEFAULT_PAGE],
    )


def validate_page_registry() -> bool:

    if len(PAGE_REGISTRY) != 7:

        return False

    if DEFAULT_PAGE not in PAGE_REGISTRY:

        return False

    return all(
        callable(renderer)
        for renderer in PAGE_REGISTRY.values()
    )


# =========================================================
# 05. APPLICATION ERROR HANDLING
# =========================================================

def render_application_error() -> None:

    st.error(
        "ProcureAI could not load this workspace."
    )

    st.info(
        "Check the backend connection, application "
        "configuration and service availability."
    )

    st.caption(
        "Financial execution remains disabled."
    )


# =========================================================
# 06. MAIN APPLICATION
# =========================================================

def main() -> None:

    styles_loaded = load_enterprise_styles()

    if not styles_loaded:

        st.warning(
            "Enterprise styling could not be loaded. "
            "The default interface will be used."
        )

    if not validate_page_registry():

        st.error(
            "Application page configuration is invalid."
        )

        return

    initialize_copilot_state()

    try:

        # The client is scoped to the current render.
        # Credentials are never displayed in the UI.

        with ProcureAIAPIClient() as api_client:

            selected_page = render_sidebar(
                api_client
            )

            renderer = get_page_renderer(
                selected_page
            )

            renderer(api_client)

    except APIClientError:

        render_application_error()


# =========================================================
# 07. ENTRY POINT
# =========================================================

if __name__ == "__main__":

    main()
