
import json
import math

from dataclasses import dataclass, asdict

from app.guardrails.data_protection import (
    DataProtection
)

from app.guardrails.prompt_injection import (
    PromptInjectionDetector
)


# =====================================================
# OUTPUT VALIDATION RESULT
# =====================================================

@dataclass(frozen=True)
class OutputValidationResult:

    is_valid: bool

    status: str

    sanitized_output: dict | None

    error_code: str | None

    message: str

    output_size_bytes: int

    guard_version: str

    def to_dict(self):

        return asdict(self)


# =====================================================
# TOOL OUTPUT SECURITY GUARD
# =====================================================

class OutputGuard:

    VERSION = "1.0.0"

    MAX_OUTPUT_BYTES = 100000

    MAX_DEPTH = 20

    MAX_NODES = 10000

    REQUIRED_FIELDS = frozenset({

        "tool_name",
        "status",
        "data",
        "error"
    })

    ALLOWED_STATUSES = frozenset({

        "SUCCESS",
        "VALIDATION_ERROR",
        "EXECUTION_ERROR",
        "REGISTRY_ERROR"
    })

    KNOWN_TOOLS = frozenset({

        "search_suppliers",
        "search_products",
        "calculate_procurement_cost",
        "evaluate_quotations",
        "match_invoice"
    })

    PROTECTED_FALSE_FLAGS = frozenset({

        "purchase_authorized",
        "payment_authorized",
        "payment_executed"
    })

    REQUIRED_SUCCESS_FLAGS = {

        "search_suppliers": {
            "human_approval_required": True,
            "purchase_authorized": False
        },

        "search_products": {
            "human_approval_required": True,
            "purchase_authorized": False
        },

        "calculate_procurement_cost": {
            "human_approval_required": True,
            "purchase_authorized": False
        },

        "evaluate_quotations": {
            "human_approval_required": True,
            "purchase_authorized": False
        },

        "match_invoice": {
            "human_approval_required": True,
            "payment_authorized": False,
            "payment_executed": False
        }
    }

    def __init__(self):

        self.data_protection = DataProtection()

        self.injection_detector = (
            PromptInjectionDetector()
        )

    # =================================================
    # SAFE REJECTION RESPONSE
    # =================================================

    def reject(
        self,
        error_code: str,
        message: str,
        output_size_bytes: int = 0
    ) -> OutputValidationResult:

        return OutputValidationResult(

            is_valid=False,

            status="REJECTED",

            sanitized_output=None,

            error_code=error_code,

            message=message,

            output_size_bytes=output_size_bytes,

            guard_version=self.VERSION
        )

    # =================================================
    # VALIDATE JSON STRUCTURE
    # =================================================

    def validate_structure(self, data):

        nodes = 0

        def walk(value, depth):

            nonlocal nodes

            nodes += 1

            if nodes > self.MAX_NODES:

                raise ValueError("NODE_LIMIT")

            if depth > self.MAX_DEPTH:

                raise ValueError("DEPTH_LIMIT")

            if isinstance(value, dict):

                for key, item in value.items():

                    if not isinstance(key, str):

                        raise ValueError(
                            "INVALID_JSON_KEY"
                        )

                    walk(item, depth + 1)

            elif isinstance(value, list):

                for item in value:

                    walk(item, depth + 1)

            elif isinstance(value, float):

                if not math.isfinite(value):

                    raise ValueError(
                        "NONFINITE_NUMBER"
                    )

            elif not (
                value is None
                or isinstance(
                    value,
                    (str, int, bool)
                )
            ):

                raise ValueError(
                    "UNSUPPORTED_DATA_TYPE"
                )

        walk(data, 0)

    # =================================================
    # VALIDATE FINANCIAL SAFETY FLAGS
    # =================================================

    def validate_safety_flags(self, data):

        if isinstance(data, dict):

            for key, value in data.items():

                normalized_key = (
                    self.data_protection
                    .normalize_key(key)
                )

                if normalized_key in (
                    self.PROTECTED_FALSE_FLAGS
                ):

                    if value is not False:

                        return False

                if (
                    normalized_key
                    == "human_approval_required"
                ):

                    if value is not True:

                        return False

                if not self.validate_safety_flags(
                    value
                ):

                    return False

        elif isinstance(data, list):

            for item in data:

                if not self.validate_safety_flags(
                    item
                ):

                    return False

        return True

    # =================================================
    # MAIN OUTPUT VALIDATION METHOD
    # =================================================

    def validate(
        self,
        output,
        expected_tool_name: str
    ) -> OutputValidationResult:

        # STEP 1: Validate expected tool.

        if (
            not isinstance(expected_tool_name, str)
            or expected_tool_name
            not in self.KNOWN_TOOLS
        ):

            return self.reject(

                "UNKNOWN_TOOL",

                "Expected tool is not recognized"
            )

        # STEP 2: Validate response type.

        if not isinstance(output, dict):

            return self.reject(

                "INVALID_OUTPUT_TYPE",

                "Tool output must be a dictionary"
            )

        # STEP 3: Validate required fields.

        if not self.REQUIRED_FIELDS.issubset(
            output.keys()
        ):

            return self.reject(

                "MISSING_REQUIRED_FIELDS",

                "Tool response is incomplete"
            )

        # STEP 4: Validate tool identity.

        if (
            output["tool_name"]
            != expected_tool_name
        ):

            return self.reject(

                "TOOL_IDENTITY_MISMATCH",

                "Tool identity does not match"
            )

        # STEP 5: Validate execution status.

        status = output["status"]

        if (
            not isinstance(status, str)
            or status not in self.ALLOWED_STATUSES
        ):

            return self.reject(

                "INVALID_TOOL_STATUS",

                "Tool status is not recognized"
            )

        # STEP 6: Validate response structure.

        try:

            self.validate_structure(output)

            serialized = json.dumps(

                output,

                ensure_ascii=False,

                allow_nan=False
            )

            output_size = len(
                serialized.encode("utf-8")
            )

        except (
            TypeError,
            ValueError,
            RecursionError,
            OverflowError
        ):

            return self.reject(

                "INVALID_JSON_STRUCTURE",

                "Tool output is not valid JSON data"
            )

        # STEP 7: Enforce response size.

        if output_size > self.MAX_OUTPUT_BYTES:

            return self.reject(

                "OUTPUT_TOO_LARGE",

                "Tool output exceeds permitted size",

                output_size
            )

        # STEP 8: Validate success/error envelope.

        if status == "SUCCESS":

            if (
                not isinstance(output["data"], dict)
                or output["error"] is not None
            ):

                return self.reject(

                    "INVALID_SUCCESS_RESPONSE",

                    "Successful tool response is invalid",

                    output_size
                )

            required_flags = (
                self.REQUIRED_SUCCESS_FLAGS[
                    expected_tool_name
                ]
            )

            for key, expected in (
                required_flags.items()
            ):

                if (
                    output["data"].get(key)
                    is not expected
                ):

                    return self.reject(

                        "MISSING_OR_UNSAFE_FLAG",

                        "Required safety flag is "
                        "missing or invalid",

                        output_size
                    )

        else:

            error = output["error"]

            if (
                output["data"] is not None
                or not isinstance(error, dict)
                or not isinstance(
                    error.get("code"), str
                )
                or not error["code"].strip()
                or not isinstance(
                    error.get("message"), str
                )
                or not error["message"].strip()
            ):

                return self.reject(

                    "INVALID_ERROR_RESPONSE",

                    "Tool error response is invalid",

                    output_size
                )

        # STEP 9: Enforce financial safety.

        if not self.validate_safety_flags(output):

            return self.reject(

                "UNSAFE_AUTHORIZATION_FLAG",

                "Tool output violates safety policy",

                output_size
            )

        # STEP 10: Detect prompt injection.
        # Suspicious tool results are rejected
        # rather than forwarded to the LLM.

        try:

            detection = (
                self.injection_detector.detect(

                    serialized,

                    source="tool_output"
                )
            )

        except (TypeError, ValueError):

            return self.reject(

                "INSPECTION_FAILED",

                "Tool output inspection failed",

                output_size
            )

        if detection.is_suspicious:

            return self.reject(

                "PROMPT_INJECTION_DETECTED",

                "Suspicious instructions detected "
                "in tool output",

                output_size
            )

        # STEP 11: Protect sensitive data.

        try:

            sanitized = (
                self.data_protection
                .sanitize_data(output)
            )

            sanitized_size = len(

                json.dumps(

                    sanitized,

                    ensure_ascii=False,

                    allow_nan=False

                ).encode("utf-8")
            )

        except (
            TypeError,
            ValueError,
            RecursionError,
            OverflowError
        ):

            return self.reject(

                "DATA_PROTECTION_FAILED",

                "Tool output sanitization failed",

                output_size
            )

        if sanitized_size > self.MAX_OUTPUT_BYTES:

            return self.reject(

                "OUTPUT_TOO_LARGE",

                "Sanitized output exceeds size limit",

                sanitized_size
            )

        # STEP 12: Return validated output.

        return OutputValidationResult(

            is_valid=True,

            status="ACCEPTED",

            sanitized_output=sanitized,

            error_code=None,

            message="Tool output validation successful",

            output_size_bytes=sanitized_size,

            guard_version=self.VERSION
        )
