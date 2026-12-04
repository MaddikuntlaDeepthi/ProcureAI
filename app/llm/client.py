
import os
import time
import logging

from dataclasses import dataclass

from dotenv import load_dotenv
from groq import Groq, APIError


load_dotenv(override=False)

logger = logging.getLogger(__name__)


# =====================================================
# CUSTOM LLM EXCEPTION
# =====================================================

class LLMError(RuntimeError):
    pass


# =====================================================
# STRUCTURED LLM RESPONSE
# =====================================================

@dataclass
class LLMResponse:

    content: str

    model: str

    input_tokens: int

    output_tokens: int

    total_tokens: int

    latency_seconds: float

    finish_reason: str


# =====================================================
# CORE LLM CLIENT
# =====================================================

class LLMClient:

    def __init__(self):

        api_key = os.getenv("GROQ_API_KEY")

        if not api_key:

            raise ValueError(
                "GROQ_API_KEY is not configured"
            )

        self.model = os.getenv(
            "GROQ_MODEL",
            "openai/gpt-oss-20b"
        )

        self.timeout = float(
            os.getenv("GROQ_TIMEOUT", "30")
        )

        self.max_retries = int(
            os.getenv("GROQ_MAX_RETRIES", "2")
        )

        self.client = Groq(
            api_key=api_key,

            timeout=self.timeout,

            max_retries=self.max_retries
        )

    # =================================================
    # GENERATE LLM RESPONSE
    # =================================================

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.2,
        max_tokens: int = 2048,
        json_mode: bool = False
    ) -> LLMResponse:

        # =============================================
        # INPUT VALIDATION
        # =============================================

        if (
            not isinstance(system_prompt, str)
            or not system_prompt.strip()
        ):

            raise ValueError(
                "System prompt cannot be empty"
            )

        if (
            not isinstance(user_prompt, str)
            or not user_prompt.strip()
        ):

            raise ValueError(
                "User prompt cannot be empty"
            )

        if not 0 <= temperature <= 2:

            raise ValueError(
                "Temperature must be between 0 and 2"
            )

        if (
            isinstance(max_tokens, bool)
            or not isinstance(max_tokens, int)
            or max_tokens <= 0
        ):

            raise ValueError(
                "Max tokens must be a positive integer"
            )

        # =============================================
        # PREPARE REQUEST
        # =============================================

        messages = [
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": user_prompt
            }
        ]

        parameters = {
            "model": self.model,

            "messages": messages,

            "temperature": temperature,

            "max_completion_tokens": max_tokens
        }

        # Enable structured JSON output when required.

        if json_mode:

            parameters["response_format"] = {
                "type": "json_object"
            }

        start_time = time.perf_counter()

        # =============================================
        # EXECUTE GROQ API REQUEST
        # =============================================

        try:

            response = (
                self.client.chat.completions.create(
                    **parameters
                )
            )

        except APIError as exc:

            logger.error(
                "Groq API request failed: %s",
                type(exc).__name__
            )

            raise LLMError(
                "Groq API request failed"
            ) from exc

        latency = round(
            time.perf_counter() - start_time,
            6
        )

        # =============================================
        # VALIDATE LLM RESPONSE
        # =============================================

        if not response.choices:

            raise LLMError(
                "LLM returned no choices"
            )

        choice = response.choices[0]

        finish_reason = choice.finish_reason

        if finish_reason != "stop":

            raise LLMError(
                f"LLM response did not finish normally: "
                f"{finish_reason}"
            )

        content = (
            choice.message.content or ""
        ).strip()

        if not content:

            raise LLMError(
                "LLM returned an empty response"
            )

        # =============================================
        # TOKEN USAGE TRACKING
        # =============================================

        input_tokens = 0

        output_tokens = 0

        total_tokens = 0

        if response.usage:

            input_tokens = (
                response.usage.prompt_tokens or 0
            )

            output_tokens = (
                response.usage.completion_tokens or 0
            )

            total_tokens = (
                response.usage.total_tokens or 0
            )

        # =============================================
        # RETURN STRUCTURED RESPONSE
        # =============================================

        return LLMResponse(
            content=content,

            model=response.model or self.model,

            input_tokens=input_tokens,

            output_tokens=output_tokens,

            total_tokens=total_tokens,

            latency_seconds=latency,

            finish_reason=finish_reason
        )

    # =================================================
    # RESOURCE MANAGEMENT
    # =================================================

    def close(self):

        self.client.close()

    def __enter__(self):

        return self

    def __exit__(
        self,
        exc_type,
        exc_value,
        traceback
    ):

        self.close()
