
import time
import uuid

from app.rag.answer_generator import RAGAnswerGenerator
from app.llm.secure_agent import SecureMultiToolAgent
from app.tools.factory import create_tool_registry

from app.guardrails.access_control import AccessControl
from app.guardrails.input_guard import InputGuard
from app.guardrails.prompt_injection import PromptInjectionDetector
from app.guardrails.audit_logger import SecurityAuditLogger


class UnifiedProcurementAssistant:

    VERSION = "1.0.0"

    ALLOWED_MODES = {
        "policy",
        "operations"
    }

    def __init__(self, db):

        self.db = db

        self.registry = create_tool_registry(db)

        self.tool_agent = SecureMultiToolAgent(
            registry=self.registry
        )

        self.access_control = AccessControl()

        self.input_guard = InputGuard()

        self.injection_detector = PromptInjectionDetector()

        self.audit_logger = SecurityAuditLogger()

        # Lazy initialization avoids loading the
        # embedding model for operations-only requests.
        self.rag_generator = None

    def get_rag_generator(self):

        if self.rag_generator is None:

            self.rag_generator = RAGAnswerGenerator()

        return self.rag_generator

    def build_result(
        self,
        request_id,
        status,
        mode,
        answer,
        sources=None,
        metadata=None
    ):

        return {
            "request_id": request_id,
            "status": status,
            "mode": mode,
            "answer": answer,
            "sources": sources or [],
            "metadata": metadata or {},
            "human_approval_required": True,
            "purchase_authorized": False,
            "payment_authorized": False,
            "payment_executed": False
        }

    def process_request(
        self,
        user_request,
        user_id,
        role,
        mode="policy"
    ):

        start = time.perf_counter()

        request_id = str(uuid.uuid4())

        # STEP 1: Validate execution mode

        if (
            not isinstance(mode, str)
            or mode not in self.ALLOWED_MODES
        ):

            return self.build_result(
                request_id=request_id,
                status="INVALID_MODE",
                mode=None,
                answer="Select policy or operations mode."
            )

        # STEP 2: Validate role

        try:

            resolved_role = (
                self.access_control.resolve_role(role)
            )

        except (ValueError, TypeError):

            resolved_role = None

        if resolved_role is None:

            return self.build_result(
                request_id=request_id,
                status="SECURITY_BLOCKED",
                mode=mode,
                answer="The supplied role is not authorized."
            )

        role_value = resolved_role.value

        # STEP 3: Validate user identifier

        if (
            not isinstance(user_id, str)
            or not self.audit_logger.ID_PATTERN.fullmatch(
                user_id
            )
        ):

            return self.build_result(
                request_id=request_id,
                status="SECURITY_BLOCKED",
                mode=mode,
                answer="Invalid user identifier."
            )

        # STEP 4: Audit request receipt

        self.audit_logger.log_event(
            request_id=request_id,
            event_type="REQUEST_RECEIVED",
            user_id=user_id,
            role=role_value,
            status="RECEIVED",
            severity="INFO"
        )

        # STEP 5: Validate input

        input_result = self.input_guard.validate(
            user_request
        )

        if not input_result.is_valid:

            self.audit_logger.log_event(
                request_id=request_id,
                event_type="INPUT_REJECTED",
                user_id=user_id,
                role=role_value,
                status="REJECTED",
                severity="WARNING"
            )

            return self.build_result(
                request_id=request_id,
                status="INVALID_INPUT",
                mode=mode,
                answer="The request failed input validation."
            )

        user_request = input_result.normalized_input

        # STEP 6: Prompt injection protection

        detection = self.injection_detector.detect(
            user_request,
            source="user"
        )

        if detection.is_suspicious:

            self.audit_logger.log_event(
                request_id=request_id,
                event_type="PROMPT_INJECTION_DETECTED",
                user_id=user_id,
                role=role_value,
                status="DETECTED",
                severity="WARNING",
                metadata={
                    "risk_score": detection.risk_score
                }
            )

            return self.build_result(
                request_id=request_id,
                status="SECURITY_BLOCKED",
                mode=mode,
                answer="The request failed security validation."
            )

        # STEP 7: Execute the selected route

        try:

            if mode == "policy":

                result = (
                    self.get_rag_generator()
                    .generate_answer(user_request)
                )

                answer = result["answer"]

                sources = result.get("sources", [])

                execution_route = "POLICY_RAG"

            else:

                result = self.tool_agent.process_request(
                    user_request=user_request,
                    user_id=user_id,
                    role=role_value
                )

                answer = result["response"]

                sources = []

                execution_route = "SECURE_TOOL_AGENT"

            metadata = dict(
                result.get("metadata") or {}
            )

            metadata.update({
                "assistant_version": self.VERSION,
                "execution_route": execution_route,
                "total_latency_seconds": round(
                    time.perf_counter() - start,
                    4
                )
            })

            if result.get("request_id"):

                metadata["child_request_id"] = (
                    result["request_id"]
                )

            successful_statuses = {
                "ANSWERED",
                "COMPLETED",
                "COMPLETED_WITH_TOOL_ERRORS",
                "NO_TOOL_REQUIRED",
                "INSUFFICIENT_EVIDENCE"
            }

            successful = (
                result["status"] in successful_statuses
            )

            self.audit_logger.log_event(
                request_id=request_id,
                event_type=(
                    "REQUEST_COMPLETED"
                    if successful
                    else "REQUEST_BLOCKED"
                ),
                user_id=user_id,
                role=role_value,
                status=(
                    "COMPLETED"
                    if successful
                    else "BLOCKED"
                ),
                severity=(
                    "INFO"
                    if successful
                    else "WARNING"
                ),
                metadata={
                    "latency_seconds": metadata[
                        "total_latency_seconds"
                    ],
                    "human_approval_required": True,
                    "purchase_authorized": False,
                    "payment_authorized": False,
                    "payment_executed": False
                }
            )

            return self.build_result(
                request_id=request_id,
                status=result["status"],
                mode=mode,
                answer=answer,
                sources=sources,
                metadata=metadata
            )

        except Exception:

            self.db.rollback()

            self.audit_logger.log_event(
                request_id=request_id,
                event_type="SYSTEM_ERROR",
                user_id=user_id,
                role=role_value,
                status="FAILED",
                severity="ERROR"
            )

            return self.build_result(
                request_id=request_id,
                status="FAILED",
                mode=mode,
                answer="Unable to process the request safely."
            )

    def close(self):

        if self.rag_generator is not None:

            self.rag_generator.close()

            self.rag_generator = None

    def __enter__(self):

        return self

    def __exit__(
        self,
        exc_type,
        exc_value,
        traceback
    ):

        self.close()

