
import logging
import time

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy.orm import Session

from app.llm.client import LLMClient

from app.core.exceptions import ExtractionError

from app.services.request_extraction import (
    RequestExtractionService
)

from app.services.quotation_evaluation import (
    QuotationEvaluationService
)


logger = logging.getLogger(__name__)

WORKFLOW_VERSION = "1.0.0"


class ProcurementWorkflow:

    def __init__(
        self,
        db: Session,
        llm_client: LLMClient
    ):

        self.extraction_service = (
            RequestExtractionService(llm_client)
        )

        self.evaluation_service = (
            QuotationEvaluationService(db)
        )

    def process_request(
        self,
        user_request: str
    ) -> dict:

        if not isinstance(user_request, str):

            raise TypeError(
                "User request must be a string"
            )

        if not user_request.strip():

            raise ValueError(
                "User request cannot be empty"
            )

        if len(user_request) > 10000:

            raise ValueError(
                "User request exceeds maximum length"
            )

        request_id = str(uuid4())

        started_at = datetime.now(
            timezone.utc
        ).isoformat()

        start_time = time.perf_counter()

        stages = []

        result = {
            "request_id": request_id,
            "workflow_version": WORKFLOW_VERSION,
            "started_at": started_at,
            "status": "PROCESSING",
            "extraction": None,
            "evaluation": None,
            "stages": stages,
            "human_approval_required": True,
            "purchase_authorized": False
        }

        logger.info(
            "Starting procurement workflow: %s",
            request_id
        )

        # STAGE 1: LLM request extraction

        extraction_start = time.perf_counter()

        try:

            extraction = (
                self.extraction_service.extract(
                    user_request
                )
            )

        except ExtractionError as exc:

            stages.append({
                "stage": "REQUEST_EXTRACTION",
                "status": "FAILED",
                "duration_seconds": round(
                    time.perf_counter()
                    - extraction_start,
                    4
                )
            })

            result["status"] = "EXTRACTION_FAILED"

            result["error"] = {
                "type": type(exc).__name__,
                "message": (
                    "Unable to extract procurement "
                    "requirements."
                )
            }

            logger.warning(
                "Extraction failed: %s | %s",
                request_id,
                type(exc).__name__
            )

            return self.finalize(
                result,
                start_time
            )

        result["extraction"] = (
            extraction.to_dict()
        )

        stages.append({
            "stage": "REQUEST_EXTRACTION",
            "status": "COMPLETED",
            "duration_seconds": round(
                time.perf_counter()
                - extraction_start,
                4
            )
        })

        # STAGE 2: Check mandatory requirements

        request = extraction.request

        stages.append({
            "stage": "REQUEST_COMPLETENESS",
            "status": (
                "COMPLETED"
                if request.is_complete()
                else "CLARIFICATION_REQUIRED"
            ),
            "missing_fields": (
                request.get_missing_fields()
            )
        })

        # STAGE 3: Database-backed evaluation

        evaluation_start = time.perf_counter()

        evaluation = (
            self.evaluation_service.evaluate_request(
                request
            )
        )

        result["evaluation"] = evaluation

        result["status"] = evaluation["status"]

        stages.append({
            "stage": "PROCUREMENT_EVALUATION",
            "status": (
                "COMPLETED"
                if "summary" in evaluation
                else "STOPPED"
            ),
            "outcome": evaluation["status"],
            "duration_seconds": round(
                time.perf_counter()
                - evaluation_start,
                4
            )
        })

        return self.finalize(
            result,
            start_time
        )

    @staticmethod
    def finalize(
        result: dict,
        start_time: float
    ) -> dict:

        result["completed_at"] = datetime.now(
            timezone.utc
        ).isoformat()

        result["total_latency_seconds"] = round(
            time.perf_counter() - start_time,
            4
        )

        # This workflow cannot authorize purchases.

        result["human_approval_required"] = True

        result["purchase_authorized"] = False

        logger.info(
            "Workflow completed: %s | %s | %.4fs",
            result["request_id"],
            result["status"],
            result["total_latency_seconds"]
        )

        return result
