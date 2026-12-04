
import os
import secrets

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Security
)

from fastapi.security import APIKeyHeader

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database.connection import get_db

from app.database.repositories import (
    SupplierRepository,
    ProductRepository,
    QuotationRepository,
    PurchaseOrderRepository,
    GoodsReceiptRepository,
    InvoiceRepository
)

from app.services.database_invoice_matching import (
    DatabaseInvoiceMatchingService
)

from app.schemas.api_schemas import (
    DashboardStatistics,
    RecordsResponse,
    HealthResponse
)

from app.guardrails.access_control import AccessControl


router = APIRouter(
    prefix="/api/v1",
    tags=["ProcureAI"]
)


api_key_header = APIKeyHeader(
    name="X-API-Key",
    auto_error=False
)


# ==================================================
# LOCAL DEMONSTRATION AUTHENTICATION
# ==================================================

def get_current_user(
    api_key: str | None = Security(api_key_header)
):

    configured_key = os.getenv("PROCUREAI_API_KEY")

    if not configured_key:

        raise HTTPException(
            status_code=503,
            detail="API authentication is not configured."
        )

    
    if not api_key or not secrets.compare_digest(
        api_key.encode("utf-8"),
        configured_key.encode("utf-8")
    ):

        raise HTTPException(
            status_code=401,
            detail="Invalid or missing API key."
        )

    user_id = os.getenv(
        "PROCUREAI_API_USER_ID",
        "local_demo_user"
    )

    role = os.getenv(
        "PROCUREAI_API_ROLE",
        "procurement_analyst"
    )

    access_control = AccessControl()

    if access_control.resolve_role(role) is None:

        raise HTTPException(
            status_code=403,
            detail="Invalid user role."
        )

    return {
        "user_id": user_id,
        "role": role
    }


def require_tool_permission(
    current_user: dict,
    tool_name: str
):

    access_control = AccessControl()

    decision = access_control.authorize(
        current_user["role"],
        tool_name
    )

    if not decision.allowed:

        raise HTTPException(
            status_code=403,
            detail="Access denied."
        )


# ==================================================
# HEALTH ENDPOINT
# ==================================================

@router.get(
    "/health",
    response_model=HealthResponse
)
def health_check(
    db: Session = Depends(get_db)
):

    try:

        db.execute(text("SELECT 1"))

        return HealthResponse(
            status="healthy",
            database_connected=True
        )

    except Exception:

        db.rollback()

        raise HTTPException(
            status_code=503,
            detail="Database unavailable."
        )


# ==================================================
# DASHBOARD ENDPOINT
# ==================================================

@router.get(
    "/dashboard",
    response_model=DashboardStatistics
)
def get_dashboard(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    # Full dashboard includes supplier and invoice
    # statistics. Restrict it to the demo admin.

    if current_user["role"] != "administrator":

        raise HTTPException(
            status_code=403,
            detail="Administrator access required."
        )

    supplier_repo = SupplierRepository(db)
    product_repo = ProductRepository(db)
    quotation_repo = QuotationRepository(db)
    po_repo = PurchaseOrderRepository(db)
    grn_repo = GoodsReceiptRepository(db)
    invoice_repo = InvoiceRepository(db)

    matching_service = DatabaseInvoiceMatchingService(db)

    matching_results = matching_service.match_all_invoices()

    matched = sum(
        item["status"] == "MATCHED"
        for item in matching_results
    )

    on_hold = sum(
        item["status"] == "ON_HOLD"
        for item in matching_results
    )

    mismatched = sum(
        item["status"] == "MISMATCH"
        for item in matching_results
    )

    total_invoices = invoice_repo.count()

    match_rate = (
        round(matched / total_invoices * 100, 2)
        if total_invoices else 0.0
    )

    verified_suppliers = supplier_repo.search(
        verified=True,
        limit=100
    )

    eligible_suppliers = (
        supplier_repo.get_eligible_suppliers()
    )

    return DashboardStatistics(
        total_suppliers=supplier_repo.count(),
        verified_suppliers=len(verified_suppliers),
        eligible_suppliers=len(eligible_suppliers),
        total_products=product_repo.count(),
        total_quotations=quotation_repo.count(),
        total_purchase_orders=po_repo.count(),
        total_goods_receipts=grn_repo.count(),
        total_invoices=total_invoices,
        matched_invoices=matched,
        on_hold_invoices=on_hold,
        mismatched_invoices=mismatched,
        invoice_match_rate=match_rate
    )


# ==================================================
# SUPPLIER ENDPOINT
# ==================================================

@router.get(
    "/suppliers",
    response_model=RecordsResponse
)
def get_suppliers(
    city: str | None = Query(
        default=None,
        max_length=100
    ),
    verified: bool | None = None,
    limit: int = Query(
        default=20,
        ge=1,
        le=50
    ),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    require_tool_permission(
        current_user,
        "search_suppliers"
    )

    repository = SupplierRepository(db)

    suppliers = repository.search(
        city=city,
        verified=verified,
        limit=limit
    )

    records = []

    for supplier in suppliers:

        record = repository.to_dict(supplier)

        # Do not expose supplier contact information.

        record.pop("email", None)
        record.pop("phone", None)

        records.append(record)

    return RecordsResponse(
        entity="suppliers",
        returned_count=len(records),
        records=records
    )


# ==================================================
# PRODUCT ENDPOINT
# ==================================================

@router.get(
    "/products",
    response_model=RecordsResponse
)
def get_products(
    name: str | None = Query(
        default=None,
        max_length=200
    ),
    category: str | None = Query(
        default=None,
        max_length=100
    ),
    limit: int = Query(
        default=20,
        ge=1,
        le=50
    ),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    require_tool_permission(
        current_user,
        "search_products"
    )

    repository = ProductRepository(db)

    products = repository.search(
        name=name,
        category=category,
        limit=limit
    )

    records = [
        repository.to_dict(product)
        for product in products
    ]

    return RecordsResponse(
        entity="products",
        returned_count=len(records),
        records=records
    )


# ==================================================
# INVOICE ENDPOINT
# ==================================================

@router.get(
    "/invoices",
    response_model=RecordsResponse
)
def get_invoices(
    limit: int = Query(
        default=20,
        ge=1,
        le=50
    ),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    require_tool_permission(
        current_user,
        "match_invoice"
    )

    repository = InvoiceRepository(db)

    invoices = repository.search(
        limit=limit
    )

    records = [
        repository.to_dict(invoice)
        for invoice in invoices
    ]

    return RecordsResponse(
        entity="invoices",
        returned_count=len(records),
        records=records
    )

# ==================================================
# AI ASSISTANT AND PERSISTENT HUMAN REVIEW
# ==================================================

import logging

from threading import Lock

from app.schemas.api_schemas import (
    AssistantRequest,
    AssistantResponse,
    HumanReviewRequest
)

from app.workflows.agent_graph import (
    ProcurementAgentGraph
)

from app.workflows.checkpoint_manager import (
    get_checkpoint_saver
)


logger = logging.getLogger(__name__)

# Prevent simultaneous review operations within
# the current backend process.

review_lock = Lock()


# ==================================================
# AI ASSISTANT ENDPOINT
# ==================================================

@router.post(
    "/assistant",
    response_model=AssistantResponse
)
def process_assistant_request(
    request: AssistantRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    try:

        with get_checkpoint_saver() as saver:

            with ProcurementAgentGraph(
                db,
                checkpointer=saver
            ) as graph:

                result = graph.process_request(
                    user_request=request.user_request,
                    user_id=current_user["user_id"],
                    role=current_user["role"]
                )

        return AssistantResponse.model_validate(
            result
        )

    except Exception as exc:

        db.rollback()

        logger.error(
            "Assistant workflow failed: %s",
            type(exc).__name__
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to process the assistant request."
        ) from None


# ==================================================
# HUMAN REVIEW ENDPOINT
# ==================================================

@router.post(
    "/review",
    response_model=AssistantResponse
)
def resume_human_review(
    request: HumanReviewRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    try:

        with review_lock:

            with get_checkpoint_saver() as saver:

                with ProcurementAgentGraph(
                    db,
                    checkpointer=saver
                ) as graph:

                    result = graph.resume_review(
                        thread_id=request.thread_id,
                        decision=request.decision,
                        user_id=current_user["user_id"],
                        role=current_user["role"]
                    )

        return AssistantResponse.model_validate(
            result
        )

    except Exception as exc:

        db.rollback()

        logger.error(
            "Human review workflow failed: %s",
            type(exc).__name__
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to process the human review."
        ) from None
