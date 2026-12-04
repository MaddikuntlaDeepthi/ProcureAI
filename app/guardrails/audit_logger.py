
import json
import math
import re
import threading

from pathlib import Path
from datetime import datetime, timezone
from dataclasses import dataclass, asdict
from uuid import uuid4

from app.guardrails.access_control import (
    AccessControl
)

from app.guardrails.data_protection import (
    DataProtection
)


# =====================================================
# AUDIT EVENT
# =====================================================

@dataclass(frozen=True)
class AuditEvent:

    event_id: str

    request_id: str

    timestamp: str

    event_type: str

    severity: str

    user_id: str

    role: str

    tool_name: str | None

    status: str

    reason_code: str | None

    metadata: dict

    audit_version: str

    def to_dict(self):

        return asdict(self)


# =====================================================
# SECURITY AUDIT LOGGER
# =====================================================

class SecurityAuditLogger:

    VERSION = "1.0.0"

    DEFAULT_LOG_PATH = (
        "data/logs/security_audit.jsonl"
    )

    MAX_EVENT_BYTES = 16384

    _write_lock = threading.Lock()

    ALLOWED_EVENTS = frozenset({

        "REQUEST_RECEIVED",
        "INPUT_ACCEPTED",
        "INPUT_REJECTED",
        "PROMPT_INJECTION_DETECTED",
        "ACCESS_GRANTED",
        "ACCESS_DENIED",
        "SENSITIVE_DATA_REDACTED",
        "TOOL_EXECUTION_STARTED",
        "TOOL_EXECUTION_COMPLETED",
        "TOOL_EXECUTION_FAILED",
        "OUTPUT_ACCEPTED",
        "OUTPUT_REJECTED",
        "REQUEST_COMPLETED",
        "REQUEST_BLOCKED",
        "SYSTEM_ERROR"
    })

    ALLOWED_SEVERITIES = frozenset({

        "INFO",
        "WARNING",
        "ERROR",
        "CRITICAL"
    })

    ALLOWED_STATUSES = frozenset({

        "RECEIVED",
        "STARTED",
        "SUCCESS",
        "FAILED",
        "ACCEPTED",
        "REJECTED",
        "ALLOWED",
        "DENIED",
        "BLOCKED",
        "DETECTED",
        "REDACTED",
        "COMPLETED"
    })

    # Only explicitly permitted metadata is logged.

    NUMERIC_METADATA = frozenset({

        "input_length",
        "output_size_bytes",
        "risk_score",
        "redaction_count",
        "tool_calls",
        "tool_rounds",
        "input_tokens",
        "output_tokens",
        "total_tokens",
        "latency_seconds",
        "execution_time_seconds"
    })

    BOOLEAN_METADATA = frozenset({

        "is_suspicious",
        "human_approval_required",
        "purchase_authorized",
        "payment_authorized",
        "payment_executed"
    })

    CODE_METADATA = frozenset({

        "error_code",
        "policy_version",
        "guard_version",
        "detector_version",
        "protection_version",
        "risk_level",
        "termination_reason"
    })

    ID_PATTERN = re.compile(

        r"^[A-Za-z0-9_-]{1,128}$"
    )

    CODE_PATTERN = re.compile(

        r"^[A-Za-z0-9_.-]{1,80}$"
    )

    def __init__(
        self,
        log_path=None
    ):

        self.log_path = Path(

            log_path
            if log_path is not None
            else self.DEFAULT_LOG_PATH
        )

        self.data_protection = (
            DataProtection()
        )

        self.log_path.parent.mkdir(

            parents=True,

            exist_ok=True
        )

    # =================================================
    # VALIDATE IDENTIFIERS
    # =================================================

    def validate_identifier(
        self,
        value,
        field_name
    ):

        if (
            not isinstance(value, str)
            or not self.ID_PATTERN.fullmatch(value)
        ):

            raise ValueError(
                f"Invalid {field_name}"
            )

        if self.data_protection.sanitize_text(
            value
        ).contains_sensitive_data:

            raise ValueError(
                f"Sensitive {field_name}"
            )

        return value

    # =================================================
    # VALIDATE SAFE CODES
    # =================================================

    def safe_code(self, value):

        if (
            not isinstance(value, str)
            or not self.CODE_PATTERN.fullmatch(value)
        ):

            return None

        if self.data_protection.sanitize_text(
            value
        ).contains_sensitive_data:

            return None

        return value

    # =================================================
    # FILTER AUDIT METADATA
    # =================================================

    def sanitize_metadata(
        self,
        metadata
    ):

        if metadata is None:

            return {}

        if not isinstance(metadata, dict):

            raise TypeError(
                "Metadata must be a dictionary"
            )

        sanitized = {}

        for key, value in metadata.items():

            if key in self.NUMERIC_METADATA:

                if type(value) not in {
                    int, float
                }:

                    continue

                if isinstance(value, float):

                    if not math.isfinite(value):

                        continue

                if value >= 0:

                    sanitized[key] = value

            elif key in self.BOOLEAN_METADATA:

                if type(value) is bool:

                    sanitized[key] = value

            elif key in self.CODE_METADATA:

                safe_value = self.safe_code(value)

                if safe_value is not None:

                    sanitized[key] = safe_value

        return sanitized

    # =================================================
    # RECORD SECURITY EVENT
    # =================================================

    def log_event(
        self,
        *,
        request_id: str,
        event_type: str,
        user_id: str,
        role,
        status: str,
        severity: str = "INFO",
        tool_name: str | None = None,
        reason_code: str | None = None,
        metadata: dict | None = None
    ) -> AuditEvent:

        request_id = self.validate_identifier(

            request_id,

            "request_id"
        )

        user_id = self.validate_identifier(

            user_id,

            "user_id"
        )

        if (
            not isinstance(event_type, str)
            or event_type not in self.ALLOWED_EVENTS
        ):

            raise ValueError(
                "Unsupported audit event type"
            )

        if (
            not isinstance(severity, str)
            or severity not in self.ALLOWED_SEVERITIES
        ):

            raise ValueError(
                "Unsupported severity"
            )

        if (
            not isinstance(status, str)
            or status not in self.ALLOWED_STATUSES
        ):

            raise ValueError(
                "Unsupported audit status"
            )

        resolved_role = (
            AccessControl.resolve_role(role)
        )

        safe_role = (

            resolved_role.value

            if resolved_role is not None

            else "UNKNOWN"
        )

        if tool_name is None:

            safe_tool_name = None

        elif (
            isinstance(tool_name, str)
            and tool_name in (
                AccessControl.KNOWN_TOOLS
                | AccessControl.PROHIBITED_OPERATIONS
            )
        ):

            safe_tool_name = tool_name

        else:

            safe_tool_name = "UNKNOWN"

        safe_metadata = self.sanitize_metadata(
            metadata
        )

        event = AuditEvent(

            event_id=str(uuid4()),

            request_id=request_id,

            timestamp=datetime.now(
                timezone.utc
            ).isoformat(),

            event_type=event_type,

            severity=severity,

            user_id=user_id,

            role=safe_role,

            tool_name=safe_tool_name,

            status=status,

            reason_code=self.safe_code(
                reason_code
            ),

            metadata=safe_metadata,

            audit_version=self.VERSION
        )

        serialized = json.dumps(

            event.to_dict(),

            ensure_ascii=False,

            allow_nan=False,

            separators=(",", ":")
        )

        line = serialized + "\n"

        if len(
            line.encode("utf-8")
        ) > self.MAX_EVENT_BYTES:

            raise ValueError(
                "Audit event exceeds size limit"
            )

        # Serialize writes within this process.

        with self._write_lock:

            with self.log_path.open(

                "a",

                encoding="utf-8"

            ) as log_file:

                log_file.write(line)

        return event
