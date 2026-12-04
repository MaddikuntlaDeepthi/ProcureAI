
import logging
import time

from dataclasses import dataclass

from pydantic import ValidationError

from app.llm.client import LLMClient, LLMError

from app.core.exceptions import (
    ExtractionError,
    ExtractionAPIError,
    ExtractionValidationError
)

from app.core.retry import (
    create_extraction_retry
)

from app.prompts.procurement_prompt import (
    PROMPT_VERSION,
    build_system_prompt,
    build_user_prompt
)

from app.schemas.procurement_request import (
    ProcurementRequest
)


logger = logging.getLogger(__name__)


@dataclass
class ExtractionResult:

    request: ProcurementRequest
    model: str
    prompt_version: str
    input_tokens: int
    output_tokens: int
    total_tokens: int
    latency_seconds: float
    attempts: int = 1

    @property
    def is_complete(self) -> bool:

        return self.request.is_complete()

    @property
    def missing_fields(self) -> list[str]:

        return self.request.get_missing_fields()

    def to_dict(self) -> dict:

        return {
            "status": (
                "COMPLETE"
                if self.is_complete
                else "INCOMPLETE"
            ),

            "procurement_request": (
                self.request.model_dump(mode="json")
            ),

            "missing_fields": self.missing_fields,

            "metadata": {
                "model": self.model,
                "prompt_version": self.prompt_version,
                "input_tokens": self.input_tokens,
                "output_tokens": self.output_tokens,
                "total_tokens": self.total_tokens,
                "latency_seconds": self.latency_seconds,
                "attempts": self.attempts
            }
        }


class RequestExtractionService:

    def __init__(
        self,
        llm_client: LLMClient,
        max_attempts: int = 2,
        min_wait: float = 1.0,
        max_wait: float = 4.0
    ):

        self.llm_client = llm_client
        self.system_prompt = build_system_prompt()

        self.max_attempts = max_attempts
        self.min_wait = min_wait
        self.max_wait = max_wait

    def extract(
        self,
        user_request: str
    ) -> ExtractionResult:

        user_prompt = build_user_prompt(
            user_request
        )

        start_time = time.perf_counter()

        attempts = 0
        input_tokens = 0
        output_tokens = 0
        total_tokens = 0

        retry_policy = create_extraction_retry(
            max_attempts=self.max_attempts,
            min_wait=self.min_wait,
            max_wait=self.max_wait
        )

        def execute_extraction():

            nonlocal attempts
            nonlocal input_tokens
            nonlocal output_tokens
            nonlocal total_tokens

            attempts += 1

            logger.info(
                "Extraction attempt %s | "
                "Prompt version: %s",
                attempts,
                PROMPT_VERSION
            )

            current_system_prompt = self.system_prompt

            if attempts > 1:

                current_system_prompt += (
                    "\n\nThe previous response failed "
                    "schema validation. Regenerate the "
                    "JSON object carefully. Follow all "
                    "field types and constraints. "
                    "Do not invent missing information."
                )

            try:

                response = self.llm_client.generate(
                    system_prompt=current_system_prompt,
                    user_prompt=user_prompt,
                    temperature=0.1,
                    max_tokens=2048,
                    json_mode=True
                )

            except LLMError as exc:

                raise ExtractionAPIError(
                    "Unable to extract procurement "
                    "requirements through the LLM API"
                ) from exc

            input_tokens += response.input_tokens
            output_tokens += response.output_tokens
            total_tokens += response.total_tokens

            try:

                request = (
                    ProcurementRequest.model_validate_json(
                        response.content
                    )
                )

            except ValidationError as exc:

                logger.warning(
                    "Schema validation failed | "
                    "Attempt: %s | Errors: %s",
                    attempts,
                    exc.error_count()
                )

                raise ExtractionValidationError(
                    "LLM returned invalid procurement data"
                ) from exc

            return request, response.model

        request, model = retry_policy(
            execute_extraction
        )

        latency = (
            time.perf_counter() - start_time
        )

        result = ExtractionResult(
            request=request,
            model=model,
            prompt_version=PROMPT_VERSION,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
            latency_seconds=round(latency, 4),
            attempts=attempts
        )

        logger.info(
            "Extraction completed | "
            "Attempts: %s | Complete: %s | "
            "Tokens: %s | Latency: %.4fs",
            result.attempts,
            result.is_complete,
            result.total_tokens,
            result.latency_seconds
        )

        return result
