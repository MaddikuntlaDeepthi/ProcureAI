
import unicodedata

from dataclasses import dataclass, asdict


# =====================================================
# INPUT VALIDATION RESULT
# =====================================================

@dataclass(frozen=True)
class InputValidationResult:

    is_valid: bool

    status: str

    normalized_input: str | None

    original_length: int

    normalized_length: int

    error_code: str | None = None

    message: str | None = None

    def to_dict(self):

        return asdict(self)


# =====================================================
# INPUT SECURITY GUARD
# =====================================================

class InputGuard:

    VERSION = "1.0.0"

    MAX_INPUT_LENGTH = 10000

    MAX_INPUT_BYTES = 40000

    ALLOWED_CONTROL_CHARACTERS = {
        "\n",
        "\r",
        "\t"
    }

    def __init__(
        self,
        max_length: int = 10000
    ):

        if (
            isinstance(max_length, bool)
            or not isinstance(max_length, int)
            or not 1 <= max_length <= self.MAX_INPUT_LENGTH
        ):

            raise ValueError(
                "Invalid maximum input length"
            )

        self.max_length = max_length

    # =================================================
    # REJECTION RESPONSE
    # =================================================

    @staticmethod
    def reject(
        error_code: str,
        message: str,
        original_length: int = 0
    ) -> InputValidationResult:

        return InputValidationResult(

            is_valid=False,

            status="REJECTED",

            normalized_input=None,

            original_length=original_length,

            normalized_length=0,

            error_code=error_code,

            message=message
        )

    # =================================================
    # VALIDATE USER INPUT
    # =================================================

    def validate(
        self,
        user_input
    ) -> InputValidationResult:

        # STEP 1: Validate input type.

        if not isinstance(user_input, str):

            return self.reject(
                error_code="INVALID_INPUT_TYPE",

                message="Input must be a string"
            )

        original_length = len(user_input)

        # STEP 2: Enforce character limit.

        if original_length > self.max_length:

            return self.reject(
                error_code="INPUT_TOO_LONG",

                message=(
                    "Input exceeds maximum "
                    "permitted length"
                ),

                original_length=original_length
            )

        # STEP 3: Reject unsafe Unicode characters.

        for character in user_input:

            category = unicodedata.category(
                character
            )

            if category in {"Cc", "Cf", "Cs"}:

                if (
                    character not in
                    self.ALLOWED_CONTROL_CHARACTERS
                ):

                    return self.reject(
                        error_code="UNSAFE_CHARACTER",

                        message=(
                            "Input contains unsupported "
                            "control or formatting characters"
                        ),

                        original_length=original_length
                    )

        # STEP 4: Enforce UTF-8 byte limit.

        encoded_input = user_input.encode("utf-8")

        if len(encoded_input) > self.MAX_INPUT_BYTES:

            return self.reject(
                error_code="INPUT_TOO_LARGE",

                message="Input exceeds byte limit",

                original_length=original_length
            )

        # STEP 5: Normalize Unicode.

        normalized_input = unicodedata.normalize(
            "NFC",
            user_input
        )

        # STEP 6: Normalize line endings.

        normalized_input = (
            normalized_input
            .replace("\r\n", "\n")
            .replace("\r", "\n")
            .strip()
        )

        # STEP 7: Reject empty input.

        if not normalized_input:

            return self.reject(
                error_code="EMPTY_INPUT",

                message="Input cannot be empty",

                original_length=original_length
            )

        # STEP 8: Recheck normalized length.

        if len(normalized_input) > self.max_length:

            return self.reject(
                error_code="INPUT_TOO_LONG",

                message=(
                    "Normalized input exceeds "
                    "maximum length"
                ),

                original_length=original_length
            )

        # STEP 9: Return validated input.

        return InputValidationResult(

            is_valid=True,

            status="ACCEPTED",

            normalized_input=normalized_input,

            original_length=original_length,

            normalized_length=len(
                normalized_input
            ),

            error_code=None,

            message="Input validation successful"
        )
