
import logging

from tenacity import (
    Retrying,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
    before_sleep_log
)

from app.core.exceptions import (
    ExtractionValidationError
)


logger = logging.getLogger(__name__)


def create_extraction_retry(
    max_attempts: int = 2,
    min_wait: float = 1.0,
    max_wait: float = 4.0
) -> Retrying:

    if not 1 <= max_attempts <= 3:
        raise ValueError(
            "max_attempts must be between 1 and 3"
        )

    if min_wait < 0 or max_wait < min_wait:
        raise ValueError(
            "Invalid retry wait configuration"
        )

    return Retrying(

        stop=stop_after_attempt(max_attempts),

        wait=wait_exponential(
            multiplier=1,
            min=min_wait,
            max=max_wait
        ),

        retry=retry_if_exception_type(
            ExtractionValidationError
        ),

        before_sleep=before_sleep_log(
            logger,
            logging.WARNING
        ),

        reraise=True
    )
