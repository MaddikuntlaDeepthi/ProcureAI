
from dataclasses import dataclass
from uuid import uuid4

from app.guardrails.input_guard import InputGuard
from app.guardrails.prompt_injection import (
    PromptInjectionDetector
)
from app.guardrails.access_control import AccessControl
from app.guardrails.data_protection import DataProtection
from app.guardrails.output_guard import OutputGuard
from app.guardrails.audit_logger import SecurityAuditLogger


# =====================================================
# SECURITY CONTEXT
# =====================================================

@dataclass(frozen=True)
class SecurityContext:

    request_id: str
    user_id: str
    role: str
    allowed_tools: frozenset[str]


# =====================================================
# SECURITY DECISION
# =====================================================

@dataclass(frozen=True)
class SecurityDecision:

    allowed: bool
    status: str
    reason_code: str
    message: str
    context: SecurityContext | None = None
    sanitized_input: str | None = None


# =====================================================
# SECURITY MANAGER
# =====================================================

class SecurityManager:

    VERSION = "1.0.0"

    def __init__(self, audit_logger=None):

        self.input_guard = InputGuard()

        self.injection_detector = (
            PromptInjectionDetector()
        )

        self.access_control = AccessControl()

        self.data_protection = DataProtection()

        self.output_guard = OutputGuard()

        self.audit_logger = (
            audit_logger
            if audit_logger is not None
            else SecurityAuditLogger()
        )

    # =================================================
    # RECORD AUDIT EVENT
    # =================================================

    def audit(
        self,
        context,
        event_type,
        status,
        severity="INFO",
        tool_name=None,
        reason_code=None,
        metadata=None
    ):

        return self.audit_logger.log_event(
            request_id=context.request_id,
            user_id=context.user_id,
            role=context.role,
            event_type=event_type,
            status=status,
            severity=severity,
            tool_name=tool_name,
            reason_code=reason_code,
            metadata=metadata
        )

    # =================================================
    # BLOCK REQUEST
    # =================================================

    def block_request(
        self,
        context,
        reason_code,
        message
    ):

        self.audit(
            context,
            event_type="REQUEST_BLOCKED",
            status="BLOCKED",
            severity="WARNING",
            reason_code=reason_code
        )

        return SecurityDecision(
            allowed=False,
            status="BLOCKED",
            reason_code=reason_code,
            message=message,
            context=context,
            sanitized_input=None
        )

    # =================================================
    # PREPARE AND VALIDATE REQUEST
    # =================================================

    def prepare_request(
        self,
        *,
        user_request,
        user_id,
        role,
        registered_tools
    ):

        # Identity must be provided by a trusted
        # application or authentication layer.

        resolved_role = (
            self.access_control.resolve_role(role)
        )

        safe_role = (
            resolved_role.value
            if resolved_role is not None
            else "UNKNOWN"
        )

        self.audit_logger.validate_identifier(
            user_id,
            "user_id"
        )

        allowed_tools = (
            self.access_control.get_allowed_tools(
                role=resolved_role,
                registered_tools=registered_tools
            )
        )

        context = SecurityContext(
            request_id=str(uuid4()),
            user_id=user_id,
            role=safe_role,
            allowed_tools=frozenset(allowed_tools)
        )

        self.audit(
            context,
            event_type="REQUEST_RECEIVED",
            status="RECEIVED"
        )

        # STEP 1: Validate role.

        if resolved_role is None:

            self.audit(
                context,
                event_type="ACCESS_DENIED",
                status="DENIED",
                severity="WARNING",
                reason_code="INVALID_ROLE"
            )

            return self.block_request(
                context,
                "INVALID_ROLE",
                "User role is not authorized"
            )

        # STEP 2: Validate user input.

        validation = self.input_guard.validate(
            user_request
        )

        if not validation.is_valid:

            self.audit(
                context,
                event_type="INPUT_REJECTED",
                status="REJECTED",
                severity="WARNING",
                reason_code=validation.error_code,
                metadata={
                    "input_length":
                        validation.original_length
                }
            )

            return self.block_request(
                context,
                validation.error_code,
                validation.message
            )

        self.audit(
            context,
            event_type="INPUT_ACCEPTED",
            status="ACCEPTED",
            metadata={
                "input_length":
                    validation.normalized_length
            }
        )

        # STEP 3: Inspect prompt injection.

        detection = self.injection_detector.detect(
            validation.normalized_input,
            source="user"
        )

        if detection.is_suspicious:

            self.audit(
                context,
                event_type="PROMPT_INJECTION_DETECTED",
                status="DETECTED",
                severity="WARNING",
                metadata={
                    "risk_score": detection.risk_score,
                    "risk_level": detection.risk_level,
                    "is_suspicious": True,
                    "detector_version":
                        detection.detector_version
                }
            )

            return self.block_request(
                context,
                "PROMPT_INJECTION_DETECTED",
                "Request requires security review"
            )

        # STEP 4: Protect sensitive information.

        protection = self.data_protection.sanitize_text(
            validation.normalized_input
        )

        if protection.contains_sensitive_data:

            self.audit(
                context,
                event_type="SENSITIVE_DATA_REDACTED",
                status="REDACTED",
                metadata={
                    "redaction_count":
                        protection.redaction_count,
                    "protection_version":
                        protection.protection_version
                }
            )

        # STEP 5: Verify tool availability.

        if not context.allowed_tools:

            return self.block_request(
                context,
                "NO_PERMITTED_TOOLS",
                "No authorized tools are available"
            )

        return SecurityDecision(
            allowed=True,
            status="ACCEPTED",
            reason_code="REQUEST_ACCEPTED",
            message="Security validation successful",
            context=context,
            sanitized_input=protection.sanitized_text
        )

    # =================================================
    # AUTHORIZE INDIVIDUAL TOOL
    # =================================================

    def authorize_tool(
        self,
        context: SecurityContext,
        tool_name
    ):

        decision = self.access_control.authorize(
            context.role,
            tool_name
        )

        allowed = (
            decision.allowed
            and tool_name in context.allowed_tools
        )

        reason_code = decision.reason_code

        if decision.allowed and not allowed:

            reason_code = "TOOL_NOT_IN_REQUEST_ALLOWLIST"

        self.audit(
            context,
            event_type=(
                "ACCESS_GRANTED"
                if allowed
                else "ACCESS_DENIED"
            ),
            status=(
                "ALLOWED"
                if allowed
                else "DENIED"
            ),
            severity=(
                "INFO"
                if allowed
                else "WARNING"
            ),
            tool_name=tool_name,
            reason_code=reason_code,
            metadata={
                "policy_version":
                    decision.policy_version
            }
        )

        return allowed

    # =================================================
    # VALIDATE TOOL OUTPUT
    # =================================================

    def validate_tool_output(
        self,
        context: SecurityContext,
        tool_name,
        output
    ):

        result = self.output_guard.validate(
            output,
            expected_tool_name=tool_name
        )

        self.audit(
            context,
            event_type=(
                "OUTPUT_ACCEPTED"
                if result.is_valid
                else "OUTPUT_REJECTED"
            ),
            status=(
                "ACCEPTED"
                if result.is_valid
                else "REJECTED"
            ),
            severity=(
                "INFO"
                if result.is_valid
                else "WARNING"
            ),
            tool_name=tool_name,
            reason_code=result.error_code,
            metadata={
                "output_size_bytes":
                    result.output_size_bytes,
                "guard_version":
                    result.guard_version
            }
        )

        return result

    # =================================================
    # PROTECT FINAL RESPONSE
    # =================================================

    def protect_final_response(
        self,
        context: SecurityContext,
        response: str
    ):

        result = self.data_protection.sanitize_text(
            response
        )

        if result.contains_sensitive_data:

            self.audit(
                context,
                event_type="SENSITIVE_DATA_REDACTED",
                status="REDACTED",
                metadata={
                    "redaction_count":
                        result.redaction_count
                }
            )

        return result.sanitized_text
