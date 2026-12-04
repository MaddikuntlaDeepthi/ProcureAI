
from typing import Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool
)


API_VERSION = "1.0.0"


UserRole = Literal[
    "procurement_analyst",
    "procurement_manager",
    "finance_reviewer",
    "administrator"
]


class APIBaseModel(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )


# ==================================================
# AI ASSISTANT REQUEST
# ==================================================

class AssistantRequest(APIBaseModel):

    user_request: str = Field(
        ...,
        min_length=1,
        max_length=10000,
        description="Natural language procurement request"
    )


# ==================================================
# HUMAN REVIEW REQUEST
# ==================================================

class HumanReviewRequest(APIBaseModel):

    thread_id: str = Field(
        ...,
        min_length=36,
        max_length=36,
        pattern=(
            r"^[0-9a-fA-F]{8}-"
            r"[0-9a-fA-F]{4}-"
            r"[0-9a-fA-F]{4}-"
            r"[0-9a-fA-F]{4}-"
            r"[0-9a-fA-F]{12}$"
        )
    )

    decision: Literal[
        "acknowledge",
        "reject"
    ]


# ==================================================
# FINANCIAL SAFETY FLAGS
# ==================================================

class FinancialSafetyFlags(APIBaseModel):

    human_approval_required: Literal[True] = True

    purchase_authorized: Literal[False] = False

    payment_authorized: Literal[False] = False

    payment_executed: Literal[False] = False


# ==================================================
# AI ASSISTANT RESPONSE
# ==================================================

class AssistantResponse(FinancialSafetyFlags):

    thread_id: str | None = None

    request_id: str | None = None

    status: str

    route: str | None = None

    selected_agent: str | None = None

    answer: str = ""

    sources: list[dict[str, Any]] = Field(
        default_factory=list
    )

    approval_status: str | None = None

    execution_trace: list[str] = Field(
        default_factory=list
    )

    metadata: dict[str, Any] = Field(
        default_factory=dict
    )


# ==================================================
# DASHBOARD STATISTICS
# ==================================================

class DashboardStatistics(APIBaseModel):

    total_suppliers: int = Field(ge=0)

    verified_suppliers: int = Field(ge=0)

    eligible_suppliers: int = Field(ge=0)

    total_products: int = Field(ge=0)

    total_quotations: int = Field(ge=0)

    total_purchase_orders: int = Field(ge=0)

    total_goods_receipts: int = Field(ge=0)

    total_invoices: int = Field(ge=0)

    matched_invoices: int = Field(ge=0)

    on_hold_invoices: int = Field(ge=0)

    mismatched_invoices: int = Field(ge=0)

    invoice_match_rate: float = Field(
        ge=0,
        le=100
    )

    data_type: Literal["synthetic"] = "synthetic"


# ==================================================
# LIST RESPONSE
# ==================================================

class RecordsResponse(APIBaseModel):

    entity: str

    returned_count: int = Field(ge=0)

    records: list[dict[str, Any]] = Field(
        default_factory=list
    )

    data_type: Literal["synthetic"] = "synthetic"


# ==================================================
# HEALTH RESPONSE
# ==================================================

class HealthResponse(APIBaseModel):

    service: str = "ProcureAI"

    status: Literal[
        "healthy",
        "degraded",
        "unhealthy"
    ]

    api_version: str = API_VERSION

    database_connected: StrictBool

    financial_execution_enabled: Literal[False] = False


# ==================================================
# ERROR RESPONSE
# ==================================================

class ErrorResponse(APIBaseModel):

    status: str = "ERROR"

    error_code: str

    message: str

    request_id: str | None = None
