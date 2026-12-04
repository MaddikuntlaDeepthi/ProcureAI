import re
import time

from app.guardrails.security_manager import SecurityManager
from app.tools.secured_registry import SecuredToolRegistry
from app.llm.multi_tool_client import MultiToolCallingClient

from app.services.invoice_response_builder import (
    InvoiceResponseBuilder
)

from app.services.procurement_response_builder import (
    ProcurementResponseBuilder
)


class SecureMultiToolAgent:

    VERSION = "1.2.1"

    INVOICE_ID_PATTERN = re.compile(
        r"\bINV[0-9]{4,10}\b",
        re.IGNORECASE
    )

    PROCUREMENT_TOOLS = frozenset({
        "search_suppliers",
        "search_products",
        "calculate_procurement_cost",
        "evaluate_quotations"
    })

    def __init__(
        self,
        registry,
        security_manager=None,
        client_factory=None
    ):

        self.registry = registry

        self.security_manager = (
            security_manager
            if security_manager is not None
            else SecurityManager()
        )

        self.client_factory = (
            client_factory
            if client_factory is not None
            else MultiToolCallingClient
        )

    # =================================================
    # STANDARD SECURITY FLAGS
    # =================================================

    @staticmethod
    def safety_flags():

        return {
            "human_approval_required": True,
            "purchase_authorized": False,
            "payment_authorized": False,
            "payment_executed": False
        }

    # =================================================
    # SAFE FAILURE RESPONSE
    # =================================================

    def failure_response(
        self,
        context,
        status,
        reason_code,
        message
    ):

        return {
            "request_id": context.request_id,
            "status": status,
            "reason_code": reason_code,
            "response": message,
            "metadata": {
                "security_version": self.VERSION
            },
            **self.safety_flags()
        }

    # =================================================
    # VALIDATED TOOL RESULT
    # =================================================

    @staticmethod
    def get_validated_tool_data(
        execution,
        expected_tool
    ):

        if not isinstance(execution, dict):

            raise ValueError(
                "Invalid tool execution"
            )

        if execution.get("tool_name") != expected_tool:

            raise ValueError(
                "Unexpected workflow tool"
            )

        envelope = execution.get("result")

        if not isinstance(envelope, dict):

            raise ValueError(
                "Invalid tool result"
            )

        if (
            envelope.get("status") != "SUCCESS"
            or envelope.get("tool_name") != expected_tool
        ):

            raise ValueError(
                "Tool execution was unsuccessful"
            )

        data = envelope.get("data")

        if not isinstance(data, dict):

            raise ValueError(
                "Missing structured tool data"
            )

        return data

    # =================================================
    # DETERMINISTIC INVOICE RESPONSE
    # =================================================

    @classmethod
    def build_invoice_response(
        cls,
        result,
        sanitized_input
    ):

        invoice_ids = {
            value.upper()
            for value in cls.INVOICE_ID_PATTERN.findall(
                sanitized_input
            )
        }

        if len(invoice_ids) != 1:

            return (
                "Please provide exactly one invoice ID "
                "to perform three-way invoice matching.",
                False
            )

        expected_invoice_id = next(
            iter(invoice_ids)
        )

        if result.get("status") != "COMPLETED":

            return (
                "Invoice matching could not be completed "
                "using verified tool results. "
                "No financial action is authorized.",
                False
            )

        executions = result.get(
            "tool_executions", []
        )

        if (
            not isinstance(executions, list)
            or len(executions) != 1
        ):

            raise ValueError(
                "Expected one invoice tool execution"
            )

        data = cls.get_validated_tool_data(
            executions[0],
            "match_invoice"
        )

        if data.get("invoice_id") != expected_invoice_id:

            raise ValueError(
                "Invoice ID does not match user request"
            )

        response = InvoiceResponseBuilder.build(data)

        review_required = data["status"] in {
            "MATCHED",
            "ON_HOLD",
            "MISMATCH"
        }

        return response, review_required

    # =================================================
    # DETERMINISTIC PROCUREMENT RESPONSE
    # =================================================

    @classmethod
    def build_procurement_response(
        cls,
        result
    ):

        if (
            result.get("status") == "NO_TOOL_REQUIRED"
            and result.get("tool_executions", []) == []
        ):
            return (
                "## Procurement details required\n\n"
                "To evaluate quotations, please submit a complete "
                "request with the following details:\n\n"
                "- Product name\n"
                "- Required quantity\n"
                "- Total budget and currency (INR)\n"
                "- Delivery deadline in days\n"
                "- Delivery location\n"
                "- Minimum warranty, if required\n\n"
                "Include any details you already provided when "
                "resubmitting your request.\n\n"
                "No quotation evaluation has been completed. "
                "No financial action is authorized.",
                False,
                "CLARIFICATION_REQUIRED"
            )

        if result.get("status") != "COMPLETED":

            return (
                "Procurement evaluation could not be "
                "completed using verified tool results. "
                "Please retry with complete procurement "
                "requirements. "
                "No financial action is authorized.",
                False,
                "EVALUATION_INCOMPLETE"
            )

        executions = result.get(
            "tool_executions", []
        )

        if not isinstance(executions, list):

            raise ValueError(
                "Invalid procurement tool executions"
            )

        quotation_executions = []

        for execution in executions:

            if not isinstance(execution, dict):

                raise ValueError(
                    "Invalid procurement tool execution"
                )

            tool_name = execution.get("tool_name")

            if tool_name not in cls.PROCUREMENT_TOOLS:

                raise ValueError(
                    "Unexpected procurement workflow tool"
                )

            cls.get_validated_tool_data(
                execution,
                tool_name
            )

            if tool_name == "evaluate_quotations":

                quotation_executions.append(
                    execution
                )

        # Do not generate financial recommendations
        # without a successful quotation evaluation.

        if not quotation_executions:

            return (
                "A verified quotation evaluation was not "
                "completed. Please provide a procurement "
                "request containing product name, quantity, "
                "budget, currency, delivery deadline and "
                "delivery location. "
                "No purchase or payment is authorized.",
                False,
                "EVALUATION_REQUIRED"
            )

        # Multiple evaluations cannot be safely combined
        # into one procurement recommendation.

        if len(quotation_executions) != 1:

            raise ValueError(
                "Expected exactly one quotation evaluation"
            )

        data = cls.get_validated_tool_data(
            quotation_executions[0],
            "evaluate_quotations"
        )

        response = ProcurementResponseBuilder.build(
            data
        )

        business_status = data["status"]

        review_required = (
            business_status == "CANDIDATES_FOUND"
        )

        return (
            response,
            review_required,
            business_status
        )

    # =================================================
    # PROCESS SECURED REQUEST
    # =================================================

    def process_request(
        self,
        *,
        user_request,
        user_id,
        role,
        allowed_tools=None,
        deterministic_invoice=False,
        deterministic_procurement=False
    ):

        start = time.perf_counter()

        manager = self.security_manager

        registered_tools = set(
            self.registry.list_tools()
        )

        if allowed_tools is not None:

            registered_tools.intersection_update(
                allowed_tools
            )

        conflicting_modes = (
            deterministic_invoice
            and deterministic_procurement
        )

        # Deterministic modes can only narrow permissions.

        if deterministic_invoice:

            registered_tools.intersection_update({
                "match_invoice"
            })

        if deterministic_procurement:

            registered_tools.intersection_update(
                self.PROCUREMENT_TOOLS
            )

        # STEP 1: Security preparation.

        decision = manager.prepare_request(
            user_request=user_request,
            user_id=user_id,
            role=role,
            registered_tools=registered_tools
        )

        context = decision.context

        if not decision.allowed:

            return self.failure_response(
                context,
                "SECURITY_BLOCKED",
                decision.reason_code,
                decision.message
            )

        if conflicting_modes:

            return self.failure_response(
                context,
                "FAILED",
                "CONFLICTING_RESPONSE_MODES",
                "Only one deterministic response mode "
                "can be selected per request."
            )

        # Validate invoice scope before calling the LLM.

        if deterministic_invoice:

            invoice_ids = {
                value.upper()
                for value in self.INVOICE_ID_PATTERN.findall(
                    decision.sanitized_input
                )
            }

            if len(invoice_ids) != 1:

                return self.failure_response(
                    context,
                    "NO_TOOL_REQUIRED",
                    "INVOICE_ID_CLARIFICATION_REQUIRED",
                    "Please provide exactly one invoice ID."
                )

        # STEP 2: Request-scoped secure registry.

        secured_registry = SecuredToolRegistry(
            registry=self.registry,
            security_manager=manager,
            context=context
        )

        try:

            # STEP 3: Execute the existing agent.

            with self.client_factory(
                secured_registry
            ) as client:

                result = client.process_request(
                    user_request=decision.sanitized_input,
                    allowed_tools=set(
                        context.allowed_tools
                    )
                )

            allowed_statuses = {
                "COMPLETED",
                "COMPLETED_WITH_TOOL_ERRORS",
                "NO_TOOL_REQUIRED",
                "LIMIT_REACHED",
                "TOOL_ACCESS_RESTRICTED"
            }

            status = result.get("status")

            if status not in allowed_statuses:

                raise ValueError(
                    "Unexpected agent status"
                )

            # STEP 4: Select response generation mode.

            invoice_review_required = False
            procurement_review_required = False
            procurement_business_status = None

            if deterministic_invoice:

                (
                    response_text,
                    invoice_review_required
                ) = self.build_invoice_response(
                    result,
                    decision.sanitized_input
                )

            elif deterministic_procurement:

                (
                    response_text,
                    procurement_review_required,
                    procurement_business_status
                ) = self.build_procurement_response(
                    result
                )

                if (
                    procurement_business_status
                    == "EVALUATION_REQUIRED"
                ):

                    status = "NO_TOOL_REQUIRED"

            else:

                response_text = result["response"]

            # STEP 5: Protect final response.

            response = manager.protect_final_response(
                context,
                response_text
            )

            source_metadata = result.get(
                "metadata", {}
            )

            safe_metadata = (
                manager.audit_logger.sanitize_metadata(
                    source_metadata
                )
            )

            safe_metadata["security_version"] = (
                self.VERSION
            )

            safe_metadata["latency_seconds"] = round(
                time.perf_counter() - start,
                4
            )

            # Add internally generated metadata only.

            if deterministic_invoice:

                safe_metadata["response_mode"] = (
                    "DETERMINISTIC_INVOICE"
                )

                safe_metadata[
                    "invoice_review_required"
                ] = invoice_review_required

                safe_metadata[
                    "response_builder_version"
                ] = InvoiceResponseBuilder.VERSION

            elif deterministic_procurement:

                safe_metadata["response_mode"] = (
                    "DETERMINISTIC_PROCUREMENT"
                )

                safe_metadata[
                    "procurement_review_required"
                ] = procurement_review_required

                safe_metadata[
                    "procurement_business_status"
                ] = procurement_business_status

                safe_metadata[
                    "response_builder_version"
                ] = ProcurementResponseBuilder.VERSION

        except Exception:

            manager.audit(
                context,
                event_type="SYSTEM_ERROR",
                status="FAILED",
                severity="ERROR",
                reason_code="SECURE_AGENT_FAILED"
            )

            return self.failure_response(
                context,
                "FAILED",
                "SECURE_AGENT_FAILED",
                "The request could not be processed safely"
            )

        # STEP 6: Audit request completion.

        manager.audit(
            context,
            event_type="REQUEST_COMPLETED",
            status="COMPLETED",
            metadata=safe_metadata
        )

        # STEP 7: Return protected public response.

        return {
            "request_id": context.request_id,
            "status": status,
            "response": response,
            "metadata": safe_metadata,
            **self.safety_flags()
        }
