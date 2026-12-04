
"""
ProcureAI - Enterprise Data Formatting Utilities.

Centralized formatting for financial amounts,
dates, percentages, counts and AI execution metrics.
"""

from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any


UTILITY_VERSION = "1.0.0"

MISSING_VALUE = "—"


# =========================================================
# 01. SAFE NUMERIC CONVERSION
# =========================================================

def to_decimal(value: Any) -> Decimal | None:
    """Convert a valid numeric value to Decimal."""

    if value is None or isinstance(value, bool):
        return None

    try:
        number = Decimal(str(value).strip())

        if not number.is_finite():
            return None

        return number

    except (InvalidOperation, ValueError, TypeError):
        return None


# =========================================================
# 02. INDIAN NUMBER GROUPING
# =========================================================

def indian_grouping(digits: str) -> str:
    """Apply Indian digit grouping."""

    if len(digits) <= 3:
        return digits

    last_three = digits[-3:]
    remaining = digits[:-3]

    groups = []

    while remaining:

        groups.insert(0, remaining[-2:])
        remaining = remaining[:-2]

    return ",".join(groups + [last_three])


# =========================================================
# 03. CURRENCY FORMATTING
# =========================================================

def format_currency(
    value: Any,
    currency: str = "INR",
    decimals: int = 2,
) -> str:
    """Format financial values without float rounding."""

    number = to_decimal(value)

    if number is None:
        return MISSING_VALUE

    decimals = max(0, min(int(decimals), 4))

    precision = Decimal("1").scaleb(-decimals)

    try:
        rounded = number.quantize(
            precision,
            rounding=ROUND_HALF_UP,
        )

    except InvalidOperation:
        return MISSING_VALUE

    sign = "-" if rounded < 0 else ""

    absolute = abs(rounded)

    currency = str(currency).strip().upper()

    formatted = f"{absolute:.{decimals}f}"

    if currency == "INR":

        parts = formatted.split(".")

        integer = indian_grouping(parts[0])

        fraction = (
            f".{parts[1]}"
            if len(parts) > 1
            else ""
        )

        return f"{sign}₹{integer}{fraction}"

    symbols = {
        "USD": "$",
        "EUR": "€",
        "GBP": "£",
    }

    symbol = symbols.get(
        currency,
        f"{currency} ",
    )

    return (
        f"{sign}{symbol}"
        f"{absolute:,.{decimals}f}"
    )


# =========================================================
# 04. NUMBER AND COUNT FORMATTING
# =========================================================

def format_number(
    value: Any,
    decimals: int = 0,
) -> str:
    """Format numeric values with separators."""

    number = to_decimal(value)

    if number is None:
        return MISSING_VALUE

    decimals = max(0, min(int(decimals), 6))

    try:
        rounded = number.quantize(
            Decimal("1").scaleb(-decimals),
            rounding=ROUND_HALF_UP,
        )

        return f"{rounded:,.{decimals}f}"

    except InvalidOperation:
        return MISSING_VALUE


def format_count(value: Any) -> str:
    """Format a nonnegative integer count."""

    number = to_decimal(value)

    if number is None or number < 0:
        return MISSING_VALUE

    if number != number.to_integral_value():
        return MISSING_VALUE

    return f"{int(number):,}"


# =========================================================
# 05. PERCENTAGE FORMATTING
# =========================================================

def format_percentage(
    value: Any,
    decimals: int = 2,
    is_ratio: bool = False,
) -> str:
    """Format a percentage or convert a ratio."""

    number = to_decimal(value)

    if number is None:
        return MISSING_VALUE

    if is_ratio:
        number *= 100

    formatted = format_number(
        number,
        decimals=decimals,
    )

    if formatted == MISSING_VALUE:
        return MISSING_VALUE

    return f"{formatted}%"


def calculate_percentage(
    numerator: Any,
    denominator: Any,
) -> Decimal | None:
    """Calculate a percentage safely."""

    numerator = to_decimal(numerator)
    denominator = to_decimal(denominator)

    if numerator is None or denominator is None:
        return None

    if numerator < 0 or denominator <= 0:
        return None

    return numerator / denominator * 100


# =========================================================
# 06. DATE FORMATTING
# =========================================================

def format_date(value: Any) -> str:
    """Format dates for enterprise tables."""

    if value is None:
        return MISSING_VALUE

    if isinstance(value, (date, datetime)):
        return value.strftime("%d %b %Y")

    try:
        text = str(value).strip()

        parsed = datetime.fromisoformat(
            text.replace("Z", "+00:00")
        )

        return parsed.strftime("%d %b %Y")

    except (ValueError, TypeError):
        return MISSING_VALUE


def format_datetime(value: Any) -> str:
    """Format timestamps while preserving timezone."""

    if value is None:
        return MISSING_VALUE

    try:

        if isinstance(value, datetime):
            parsed = value

        else:
            parsed = datetime.fromisoformat(
                str(value).strip().replace(
                    "Z", "+00:00"
                )
            )

        formatted = parsed.strftime(
            "%d %b %Y, %I:%M %p"
        )

        timezone = parsed.strftime("%z")

        if timezone:
            formatted += (
                f" UTC{timezone[:3]}"
                f":{timezone[3:]}"
            )

        return formatted

    except (ValueError, TypeError):
        return MISSING_VALUE


# =========================================================
# 07. AI LATENCY FORMATTING
# =========================================================

def format_latency(seconds: Any) -> str:
    """Format execution latency in ms, seconds or minutes."""

    number = to_decimal(seconds)

    if number is None or number < 0:
        return MISSING_VALUE

    if number < 1:

        milliseconds = number * 1000

        return (
            f"{format_number(milliseconds, 0)} ms"
        )

    if number < 60:
        return f"{format_number(number, 2)} s"

    minutes = int(number // 60)

    remaining = number % 60

    return (
        f"{minutes} min "
        f"{format_number(remaining, 1)} s"
    )


# =========================================================
# 08. TOKEN FORMATTING
# =========================================================

def format_tokens(value: Any) -> str:
    """Format actual LLM token consumption."""

    return format_count(value)


# =========================================================
# 09. STATUS AND AGENT LABELS
# =========================================================

def format_status(value: Any) -> str:
    """Convert backend status codes to readable labels."""

    if value is None:
        return MISSING_VALUE

    text = str(value).strip()

    if not text:
        return MISSING_VALUE

    return (
        text.replace("_", " ")
        .replace("-", " ")
        .title()
    )


def format_agent_name(value: Any) -> str:
    """Convert internal agent names to display labels."""

    if value is None:
        return MISSING_VALUE

    mapping = {
        "SupervisorAgent": "Supervisor Agent",
        "PolicyAgent": "Policy Agent",
        "SupplierAgent": "Supplier Agent",
        "ProcurementAgent": "Procurement Agent",
        "InvoiceAgent": "Invoice Agent",
        "security_node": "Security Validation",
        "supervisor_agent": "Supervisor Routing",
        "policy_agent": "Policy Agent",
        "supplier_agent": "Supplier Agent",
        "procurement_agent": "Procurement Agent",
        "invoice_agent": "Invoice Agent",
        "human_review_node": "Human Review",
        "final_response_node": "Final Response",
    }

    text = str(value).strip()

    return mapping.get(
        text,
        format_status(text),
    )


# =========================================================
# 10. DELIVERY AND WARRANTY FORMATTING
# =========================================================

def format_days(value: Any) -> str:
    """Format delivery or payment durations."""

    number = to_decimal(value)

    if (
        number is None
        or number < 0
        or number != number.to_integral_value()
    ):
        return MISSING_VALUE

    days = int(number)

    return (
        f"{days} day"
        if days == 1
        else f"{days} days"
    )


def format_warranty(value: Any) -> str:
    """Format warranty duration in months."""

    number = to_decimal(value)

    if (
        number is None
        or number < 0
        or number != number.to_integral_value()
    ):
        return MISSING_VALUE

    months = int(number)

    return (
        f"{months} month"
        if months == 1
        else f"{months} months"
    )


# =========================================================
# 11. BOOLEAN FORMATTING
# =========================================================

def format_boolean(
    value: Any,
    true_label: str = "Yes",
    false_label: str = "No",
) -> str:
    """Format strict boolean values."""

    if value is True:
        return true_label

    if value is False:
        return false_label

    return MISSING_VALUE


# =========================================================
# 12. SUPPLIER SCORE FORMATTING
# =========================================================

def format_score(value: Any) -> str:
    """Format a supplier score between 0 and 100."""

    number = to_decimal(value)

    if number is None or not 0 <= number <= 100:
        return MISSING_VALUE

    return f"{format_number(number, 1)}/100"
