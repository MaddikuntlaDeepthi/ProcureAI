
import json
import time

from app.guardrails.security_manager import (
    SecurityManager,
    SecurityContext
)


class SecuredToolRegistry:

    VERSION = "1.0.0"

    MAX_ARGUMENT_LENGTH = 20000

    def __init__(
        self,
        registry,
        security_manager: SecurityManager,
        context: SecurityContext
    ):

        self.registry = registry
        self.security_manager = security_manager
        self.context = context

    # =================================================
    # PERMITTED TOOLS
    # =================================================

    def get_permitted_tools(self, allowed_tools=None):

        permitted = set(self.context.allowed_tools)

        permitted.intersection_update(
            self.registry.list_tools()
        )

        permitted.intersection_update(
            self.security_manager.access_control
            .get_allowed_tools(self.context.role)
        )

        if allowed_tools is not None:

            permitted.intersection_update(
                allowed_tools
            )

        return permitted

    def list_tools(self):

        return sorted(self.get_permitted_tools())

    def count(self):

        return len(self.list_tools())

    def get_definitions(self, allowed_tools=None):

        return self.registry.get_definitions(
            allowed_tools=self.get_permitted_tools(
                allowed_tools
            )
        )

    # =================================================
    # SAFE ERROR RESPONSE
    # =================================================

    @staticmethod
    def error_response(
        tool_name,
        code,
        message
    ):

        return {
            "tool_name": tool_name,
            "tool_version": None,
            "status": "EXECUTION_ERROR",
            "data": None,
            "error": {
                "code": code,
                "message": message
            },
            "execution_time_seconds": 0.0
        }

    # =================================================
    # ARGUMENT SECURITY
    # =================================================

    def validate_arguments(self, arguments):

        if isinstance(arguments, str):

            if len(arguments) > self.MAX_ARGUMENT_LENGTH:

                raise ValueError("Arguments too large")

            parsed = json.loads(arguments)

        elif isinstance(arguments, dict):

            parsed = arguments

        else:

            raise ValueError("Invalid arguments")

        if not isinstance(parsed, dict):

            raise ValueError(
                "Arguments must be a JSON object"
            )

        serialized = json.dumps(
            parsed,
            ensure_ascii=False,
            allow_nan=False
        )

        if len(serialized.encode("utf-8")) > (
            self.MAX_ARGUMENT_LENGTH
        ):

            raise ValueError("Arguments too large")

        detection = (
            self.security_manager.injection_detector
            .detect(serialized, source="user")
        )

        if detection.is_suspicious:

            raise ValueError(
                "Suspicious tool arguments"
            )

        sanitized = (
            self.security_manager.data_protection
            .sanitize_data(parsed)
        )

        # Do not silently change tool arguments.
        # Changed arguments could affect financial
        # calculations or database searches.

        if sanitized != parsed:

            raise ValueError(
                "Sensitive tool arguments"
            )

        return parsed

    # =================================================
    # SECURE TOOL EXECUTION
    # =================================================

    def execute(
        self,
        name,
        arguments,
        allowed_tools=None
    ):

        manager = self.security_manager
        context = self.context

        known_tools = (
            manager.access_control.KNOWN_TOOLS
        )

        safe_name = (
            name
            if isinstance(name, str)
            and name in known_tools
            else "UNKNOWN"
        )

        # STEP 1: Check role and request permissions.

        if not manager.authorize_tool(context, name):

            return self.error_response(
                safe_name,
                "ACCESS_DENIED",
                "Tool access is not permitted"
            )

        permitted = self.get_permitted_tools(
            allowed_tools
        )

        if name not in permitted:

            manager.audit(
                context,
                event_type="ACCESS_DENIED",
                status="DENIED",
                severity="WARNING",
                tool_name=name,
                reason_code="TOOL_ALLOWLIST_RESTRICTED"
            )

            return self.error_response(
                safe_name,
                "ACCESS_DENIED",
                "Tool is outside the permitted allowlist"
            )

        # STEP 2: Validate tool arguments.

        try:

            safe_arguments = self.validate_arguments(
                arguments
            )

        except (
            TypeError,
            ValueError,
            RecursionError,
            OverflowError
        ):

            manager.audit(
                context,
                event_type="INPUT_REJECTED",
                status="REJECTED",
                severity="WARNING",
                tool_name=name,
                reason_code="UNSAFE_TOOL_ARGUMENTS"
            )

            return self.error_response(
                safe_name,
                "UNSAFE_TOOL_ARGUMENTS",
                "Tool arguments failed security validation"
            )

        # STEP 3: Record execution start.

        manager.audit(
            context,
            event_type="TOOL_EXECUTION_STARTED",
            status="STARTED",
            tool_name=name
        )

        start = time.perf_counter()

        # STEP 4: Execute the registered tool.

        try:

            output = self.registry.execute(
                name=name,
                arguments=safe_arguments,
                allowed_tools=permitted
            )

        except Exception:

            manager.audit(
                context,
                event_type="TOOL_EXECUTION_FAILED",
                status="FAILED",
                severity="ERROR",
                tool_name=name,
                reason_code="TOOL_EXECUTION_FAILED"
            )

            return self.error_response(
                safe_name,
                "TOOL_EXECUTION_FAILED",
                "Tool execution failed"
            )

        elapsed = round(
            time.perf_counter() - start,
            4
        )

        # STEP 5: Validate the actual tool output.

        validation = manager.validate_tool_output(
            context,
            name,
            output
        )

        if not validation.is_valid:

            manager.audit(
                context,
                event_type="TOOL_EXECUTION_FAILED",
                status="FAILED",
                severity="WARNING",
                tool_name=name,
                reason_code=validation.error_code
            )

            return self.error_response(
                safe_name,
                "OUTPUT_SECURITY_REJECTED",
                "Tool output failed security validation"
            )

        sanitized = validation.sanitized_output

        success = sanitized["status"] == "SUCCESS"

        # STEP 6: Record the execution outcome.

        manager.audit(
            context,
            event_type=(
                "TOOL_EXECUTION_COMPLETED"
                if success
                else "TOOL_EXECUTION_FAILED"
            ),
            status=(
                "SUCCESS"
                if success
                else "FAILED"
            ),
            severity=(
                "INFO"
                if success
                else "WARNING"
            ),
            tool_name=name,
            metadata={
                "execution_time_seconds": elapsed,
                "output_size_bytes":
                    validation.output_size_bytes
            }
        )

        # Only validated and sanitized output
        # is returned to the LLM.

        return sanitized
