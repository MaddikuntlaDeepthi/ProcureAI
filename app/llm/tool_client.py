
import os
import json
import time
import logging

from uuid import uuid4

from groq import Groq, APIError

from app.tools.registry import ToolRegistry

from app.prompts.tool_agent_prompt import (
    TOOL_AGENT_SYSTEM_PROMPT,
    TOOL_AGENT_PROMPT_VERSION
)


logger = logging.getLogger(__name__)


class ToolCallingError(RuntimeError):
    pass


class ToolCallingClient:

    MAX_TOOL_CALLS = 5
    MAX_REQUEST_LENGTH = 10000
    MAX_TOOL_OUTPUT_LENGTH = 100000

    def __init__(self, registry: ToolRegistry):

        self.registry = registry

        api_key = os.getenv("GROQ_API_KEY")

        if not api_key:
            raise ValueError("GROQ_API_KEY is not configured")

        self.model = os.getenv(
            "GROQ_MODEL",
            "openai/gpt-oss-20b"
        )

        self.client = Groq(
            api_key=api_key,
            timeout=float(
                os.getenv("GROQ_TIMEOUT", "30")
            ),
            max_retries=int(
                os.getenv("GROQ_MAX_RETRIES", "2")
            )
        )

    def process_request(
        self,
        user_request: str,
        allowed_tools: set[str] | None = None
    ) -> dict:

        # Validate user request.

        if not isinstance(user_request, str):
            raise TypeError("Request must be a string")

        user_request = user_request.strip()

        if not user_request:
            raise ValueError("Request cannot be empty")

        if len(user_request) > self.MAX_REQUEST_LENGTH:
            raise ValueError("Request exceeds maximum length")

        request_id = str(uuid4())

        start_time = time.perf_counter()

        tool_executions = []

        usage = {
            "input_tokens": 0,
            "output_tokens": 0,
            "total_tokens": 0
        }

        llm_calls = 0

        # Freeze permissions for this request.

        permitted = (
            set(self.registry.list_tools())
            if allowed_tools is None
            else set(allowed_tools)
        )

        definitions = self.registry.get_definitions(
            allowed_tools=permitted
        )

        # SECURITY FIX:
        # Stop execution when no tools are permitted.
        # No Groq API calls are made.

        if not definitions:

            return {
                "request_id": request_id,

                "status": "TOOL_ACCESS_RESTRICTED",

                "response": (
                    "Tool access is restricted for this request. "
                    "I cannot retrieve or verify enterprise records "
                    "without the required permissions."
                ),

                "tool_executions": [],

                "metadata": {
                    "model": self.model,

                    "prompt_version": (
                        TOOL_AGENT_PROMPT_VERSION
                    ),

                    "llm_calls": 0,
                    "tool_calls": 0,
                    "successful_tools": 0,
                    "failed_tools": 0,
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "total_tokens": 0,

                    "latency_seconds": round(
                        time.perf_counter() - start_time,
                        4
                    )
                },

                "human_approval_required": True,
                "purchase_authorized": False,
                "payment_authorized": False,
                "payment_executed": False
            }

        # Initialize conversation messages.

        messages = [
            {
                "role": "system",
                "content": TOOL_AGENT_SYSTEM_PROMPT
            },
            {
                "role": "user",
                "content": user_request
            }
        ]

        # Record token consumption.

        def record_usage(response):

            if response.usage:

                usage["input_tokens"] += (
                    response.usage.prompt_tokens or 0
                )

                usage["output_tokens"] += (
                    response.usage.completion_tokens or 0
                )

                usage["total_tokens"] += (
                    response.usage.total_tokens or 0
                )

        # Common Groq completion function.

        def create_completion(**kwargs):

            nonlocal llm_calls

            llm_calls += 1

            response = self.client.chat.completions.create(
                model=self.model,
                temperature=0.1,
                max_completion_tokens=2048,
                **kwargs
            )

            record_usage(response)

            if not response.choices:

                raise ToolCallingError(
                    "LLM returned no choices"
                )

            return response.choices[0]

        try:

            # ==========================================
            # STAGE 1: LLM TOOL SELECTION
            # ==========================================

            first_choice = create_completion(
                messages=messages,
                tools=definitions,
                tool_choice="auto"
            )

            first_message = first_choice.message

            tool_calls = first_message.tool_calls or []

            # ==========================================
            # STAGE 2: TOOL VALIDATION AND EXECUTION
            # ==========================================

            if tool_calls:

                if first_choice.finish_reason != "tool_calls":

                    raise ToolCallingError(
                        "Unexpected tool call finish reason"
                    )

                if len(tool_calls) > self.MAX_TOOL_CALLS:

                    raise ToolCallingError(
                        "Maximum tool call limit exceeded"
                    )

                call_ids = [
                    call.id for call in tool_calls
                ]

                if (
                    not all(call_ids)
                    or len(set(call_ids)) != len(call_ids)
                ):

                    raise ToolCallingError(
                        "Invalid or duplicate tool call IDs"
                    )

                # Validate all call types before execution.

                if any(
                    call.type != "function"
                    for call in tool_calls
                ):

                    raise ToolCallingError(
                        "Unsupported tool call type"
                    )

                # Preserve the assistant tool call message.

                messages.append({
                    "role": "assistant",

                    "content": first_message.content,

                    "tool_calls": [
                        {
                            "id": call.id,

                            "type": "function",

                            "function": {
                                "name": call.function.name,

                                "arguments": (
                                    call.function.arguments
                                )
                            }
                        }

                        for call in tool_calls
                    ]
                })

                # Execute each tool through the registry.

                for call in tool_calls:

                    tool_name = call.function.name

                    arguments = call.function.arguments

                    result = self.registry.execute(
                        name=tool_name,
                        arguments=arguments,
                        allowed_tools=permitted
                    )

                    # Serialize the tool response.

                    serialized = json.dumps(
                        result,
                        ensure_ascii=False,
                        allow_nan=False
                    )

                    # Prevent oversized tool responses.

                    if (
                        len(serialized)
                        > self.MAX_TOOL_OUTPUT_LENGTH
                    ):

                        result = {
                            "tool_name": tool_name,

                            "status": "EXECUTION_ERROR",

                            "data": None,

                            "error": {
                                "code": "OUTPUT_TOO_LARGE",

                                "message": (
                                    "Tool result exceeds "
                                    "the permitted size"
                                )
                            }
                        }

                        serialized = json.dumps(result)

                    # Store execution details.

                    tool_executions.append({
                        "tool_call_id": call.id,
                        "tool_name": tool_name,
                        "arguments": arguments,
                        "result": result
                    })

                    # Return tool results to the LLM.

                    messages.append({
                        "role": "tool",
                        "tool_call_id": call.id,
                        "content": serialized
                    })

                # ======================================
                # STAGE 3: FINAL RESPONSE GENERATION
                # ======================================

                final_choice = create_completion(
                    messages=messages,
                    tools=definitions,
                    tool_choice="none"
                )

            else:

                # No external tool was selected.

                final_choice = first_choice

            # Validate final response.

            if final_choice.finish_reason != "stop":

                raise ToolCallingError(
                    "Final response did not finish normally"
                )

            if final_choice.message.tool_calls:

                raise ToolCallingError(
                    "Unexpected additional tool calls"
                )

            final_response = (
                final_choice.message.content or ""
            ).strip()

            if not final_response:

                raise ToolCallingError(
                    "LLM returned an empty response"
                )

        except APIError as exc:

            logger.error(
                "Groq request failed: %s",
                type(exc).__name__
            )

            raise ToolCallingError(
                "Groq tool calling request failed"
            ) from exc

        # ==============================================
        # STAGE 4: EXECUTION SUMMARY
        # ==============================================

        successful = sum(
            item["result"]["status"] == "SUCCESS"
            for item in tool_executions
        )

        failed = len(tool_executions) - successful

        if failed:

            status = "COMPLETED_WITH_TOOL_ERRORS"

        elif tool_executions:

            status = "COMPLETED"

        else:

            status = "NO_TOOL_REQUIRED"

        return {
            "request_id": request_id,

            "status": status,

            "response": final_response,

            "tool_executions": tool_executions,

            "metadata": {
                "model": self.model,

                "prompt_version": (
                    TOOL_AGENT_PROMPT_VERSION
                ),

                "llm_calls": llm_calls,

                "tool_calls": len(tool_executions),

                "successful_tools": successful,

                "failed_tools": failed,

                "input_tokens": usage["input_tokens"],

                "output_tokens": usage["output_tokens"],

                "total_tokens": usage["total_tokens"],

                "latency_seconds": round(
                    time.perf_counter() - start_time,
                    4
                )
            },

            "human_approval_required": True,

            "purchase_authorized": False,

            "payment_authorized": False,

            "payment_executed": False
        }

    # Close Groq client resources.

    def close(self):

        self.client.close()

    # Context manager support.

    def __enter__(self):

        return self

    def __exit__(
        self,
        exc_type,
        exc_value,
        traceback
    ):

        self.close()
