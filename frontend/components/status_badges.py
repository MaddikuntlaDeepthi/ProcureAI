
"""
ProcureAI - Enterprise Status Badge Components.

Provides consistent semantic status indicators
across all frontend modules.
"""

from html import escape

import streamlit as st


COMPONENT_VERSION = "1.0.0"


# =========================================================
# 01. STATUS CONFIGURATION
# =========================================================

STATUS_CONFIG = {

    # Supplier verification

    "VERIFIED": ("Verified", "success"),
    "UNVERIFIED": ("Unverified", "danger"),

    # Supplier risk

    "LOW": ("Low Risk", "success"),
    "MEDIUM": ("Medium Risk", "warning"),
    "HIGH": ("High Risk", "danger"),

    # Invoice matching

    "MATCHED": ("Matched", "success"),
    "ON_HOLD": ("On Hold", "warning"),
    "MISMATCH": ("Mismatch", "danger"),

    # Quotation screening

    "SCREENING_PASSED": (
        "Screening Passed", "success"
    ),

    "CANDIDATES_FOUND": (
        "Candidates Found", "success"
    ),

    "NO_ELIGIBLE_QUOTATIONS": (
        "No Eligible Quotations", "warning"
    ),

    "NO_QUOTATIONS_FOUND": (
        "No Quotations Found", "neutral"
    ),

    # AI execution

    "COMPLETED": ("Completed", "success"),

    "COMPLETED_WITH_TOOL_ERRORS": (
        "Completed with Errors", "warning"
    ),

    "NO_TOOL_REQUIRED": (
        "No Tool Required", "info"
    ),

    "ANSWERED": ("Answered", "success"),

    "INSUFFICIENT_EVIDENCE": (
        "Insufficient Evidence", "warning"
    ),

    "FAILED": ("Failed", "danger"),

    "SECURITY_BLOCKED": (
        "Security Blocked", "danger"
    ),

    "TOOL_ACCESS_RESTRICTED": (
        "Access Restricted", "danger"
    ),

    "CLARIFICATION_REQUIRED": (
        "Clarification Required", "info"
    ),

    "UNSUPPORTED_REQUEST": (
        "Unsupported Request", "neutral"
    ),

    "LIMIT_REACHED": (
        "Execution Limit Reached", "warning"
    ),

    # Human review

    "AWAITING_HUMAN_REVIEW": (
        "Awaiting Human Review", "warning"
    ),

    "PENDING": ("Pending", "warning"),

    "REVIEW_COMPLETED": (
        "Review Completed", "success"
    ),

    "REVIEW_ACKNOWLEDGED": (
        "Acknowledged", "success"
    ),

    "REVIEW_REJECTED": (
        "Review Rejected", "danger"
    ),

    "REJECTED": ("Rejected", "danger"),

    "NO_PENDING_REVIEW": (
        "No Pending Review", "neutral"
    ),

    "NOT_APPLICABLE": (
        "Not Applicable", "neutral"
    ),

    "INVALID_DECISION": (
        "Invalid Decision", "danger"
    ),

    # Payment recommendations

    "READY_FOR_HUMAN_APPROVAL": (
        "Ready for Human Approval", "info"
    ),

    "WAIT_FOR_DELIVERY": (
        "Wait for Delivery", "warning"
    ),

    "DO_NOT_PAY": ("Do Not Pay", "danger"),

    # System health

    "HEALTHY": ("Operational", "success"),
    "DEGRADED": ("Degraded", "warning"),
    "UNHEALTHY": ("Unavailable", "danger"),

    # General states

    "SUCCESS": ("Success", "success"),
    "ERROR": ("Error", "danger"),
    "NOT_FOUND": ("Not Found", "neutral"),
    "ACTIVE": ("Active", "success"),
    "INACTIVE": ("Inactive", "neutral"),
    "UNKNOWN": ("Unknown", "neutral"),
}


ALLOWED_VARIANTS = {
    "success",
    "warning",
    "danger",
    "info",
    "neutral",
}


# =========================================================
# 02. STATUS NORMALIZATION
# =========================================================

def normalize_status(status) -> str:
    """Convert a status into a consistent lookup key."""

    if status is None:
        return "UNKNOWN"

    if isinstance(status, bool):
        return "VERIFIED" if status else "UNVERIFIED"

    normalized = (
        str(status)
        .strip()
        .upper()
        .replace("-", "_")
        .replace(" ", "_")
    )

    return normalized or "UNKNOWN"


# =========================================================
# 03. STATUS CONFIGURATION LOOKUP
# =========================================================

def get_status_config(status) -> dict:
    """Return a safe label and semantic color variant."""

    normalized = normalize_status(status)

    if normalized in STATUS_CONFIG:
        label, variant = STATUS_CONFIG[normalized]

    else:
        label = (
            normalized[:80]
            .replace("_", " ")
            .title()
        )

        variant = "neutral"

    return {
        "status": normalized,
        "label": label,
        "variant": variant,
    }


# =========================================================
# 04. BADGE HTML GENERATOR
# =========================================================

def badge_html(
    status,
    custom_label: str | None = None,
    show_dot: bool = True,
) -> str:
    """Generate escaped HTML for a status badge."""

    config = get_status_config(status)

    variant = config["variant"]

    if variant not in ALLOWED_VARIANTS:
        variant = "neutral"

    label = (
        custom_label
        if custom_label is not None
        else config["label"]
    )

    label = escape(str(label), quote=True)

    dot = (
        '<span class="status-dot"></span>'
        if show_dot
        else ""
    )

    return (
        f'<span class="status-badge '
        f'badge-{variant}">'
        f'{dot}{label}</span>'
    )


# =========================================================
# 05. STREAMLIT STATUS BADGE
# =========================================================

def status_badge(
    status,
    custom_label: str | None = None,
    show_dot: bool = True,
) -> None:
    """Render a professional status badge."""

    st.html(
        badge_html(
            status=status,
            custom_label=custom_label,
            show_dot=show_dot,
        )
    )


# =========================================================
# 06. SPECIALIZED BADGES
# =========================================================

def risk_badge(risk_level: str) -> None:
    """Render supplier risk status."""

    normalized = normalize_status(risk_level)

    if normalized not in {"LOW", "MEDIUM", "HIGH"}:
        normalized = "UNKNOWN"

    status_badge(normalized)


def verification_badge(verified: bool) -> None:
    """Render supplier verification status."""

    if verified is True:
        status_badge("VERIFIED")

    elif verified is False:
        status_badge("UNVERIFIED")

    else:
        status_badge("UNKNOWN")


def invoice_badge(status: str) -> None:
    """Render invoice matching status."""

    normalized = normalize_status(status)

    if normalized not in {
        "MATCHED",
        "ON_HOLD",
        "MISMATCH",
    }:
        normalized = "UNKNOWN"

    status_badge(normalized)


def review_badge(status: str) -> None:
    """Render human review status."""

    normalized = normalize_status(status)

    allowed = {
        "PENDING",
        "AWAITING_HUMAN_REVIEW",
        "REVIEW_COMPLETED",
        "REVIEW_ACKNOWLEDGED",
        "REVIEW_REJECTED",
        "REJECTED",
        "NO_PENDING_REVIEW",
        "NOT_APPLICABLE",
        "INVALID_DECISION",
    }

    if normalized not in allowed:
        normalized = "UNKNOWN"

    status_badge(normalized)


# =========================================================
# 07. MULTIPLE STATUS BADGES
# =========================================================

def badge_group(statuses: list) -> None:
    """Render multiple badges in a flexible row."""

    badges = "".join(
        badge_html(status)
        for status in statuses
    )

    html = (
        '<div style="display:flex;'
        'flex-wrap:wrap;gap:8px;'
        'align-items:center;">'
        f'{badges}'
        '</div>'
    )

    st.html(html)


# =========================================================
# 08. FINANCIAL SAFETY INDICATORS
# =========================================================

def financial_safety_badges(
    result: dict,
) -> None:
    """Display financial safety indicators."""

    checks = [
        (
            "human_approval_required",
            True,
            "Human Approval Required",
        ),
        (
            "purchase_authorized",
            False,
            "Purchase Not Authorized",
        ),
        (
            "payment_authorized",
            False,
            "Payment Not Authorized",
        ),
        (
            "payment_executed",
            False,
            "Payment Not Executed",
        ),
    ]

    badges = []

    for field, expected, label in checks:

        if result.get(field) is expected:
            badges.append(
                badge_html(
                    "SUCCESS",
                    custom_label=label,
                )
            )

        else:
            badges.append(
                badge_html(
                    "ERROR",
                    custom_label=(
                        f"Safety Check Failed: {field}"
                    ),
                )
            )

    html = (
        '<div style="display:flex;'
        'flex-wrap:wrap;gap:8px;'
        'align-items:center;">'
        f'{"".join(badges)}'
        '</div>'
    )

    st.html(html)
