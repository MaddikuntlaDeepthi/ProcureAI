
class ProcureAIError(RuntimeError):
    """Base exception for ProcureAI."""
    pass


class ExtractionError(ProcureAIError):
    """Base procurement extraction error."""
    pass


class ExtractionAPIError(ExtractionError):
    """LLM API communication failed."""
    pass


class ExtractionValidationError(ExtractionError):
    """LLM output failed schema validation."""
    pass
