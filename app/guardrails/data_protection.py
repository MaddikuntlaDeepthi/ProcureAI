
import re
import math

from dataclasses import dataclass, asdict


# =====================================================
# SENSITIVE DATA RULE
# =====================================================

@dataclass(frozen=True)
class SensitiveDataRule:

    rule_id: str
    category: str
    pattern: str
    replacement: str


# =====================================================
# DATA PROTECTION RESULT
# =====================================================

@dataclass(frozen=True)
class DataProtectionResult:

    contains_sensitive_data: bool

    sanitized_text: str

    detected_categories: tuple[str, ...]

    redaction_count: int

    protection_version: str

    def to_dict(self):

        return asdict(self)


# =====================================================
# DATA PROTECTION ENGINE
# =====================================================

class DataProtection:

    VERSION = "1.0.0"

    MAX_TEXT_LENGTH = 100000

    MAX_NESTING_DEPTH = 20

    MAX_NODES = 10000

    SENSITIVE_KEYS = frozenset({

        "password",
        "passwd",
        "api_key",
        "groq_api_key",
        "openai_api_key",
        "secret",
        "client_secret",
        "access_token",
        "refresh_token",
        "authorization",
        "private_key",
        "postgres_password",
        "database_url",
        "email",
        "email_address",
        "phone",
        "phone_number",
        "mobile_number",
        "aadhaar",
        "aadhaar_number",
        "pan",
        "pan_number",
        "card_number",
        "bank_account_number",
        "cvv"
    })

    RULES = (

        # API keys

        SensitiveDataRule(
            "DP001",
            "API_KEY",
            r"\b(?:gsk_|sk-)"
            r"[A-Za-z0-9_-]{12,}\b",
            "[REDACTED_API_KEY]"
        ),

        # Bearer tokens

        SensitiveDataRule(
            "DP002",
            "TOKEN",
            r"\bBearer\s+"
            r"[A-Za-z0-9._~+/=-]{8,}",
            "[REDACTED_TOKEN]"
        ),

        # Assigned credentials

        SensitiveDataRule(
            "DP003",
            "PASSWORD",
            r"\b(?:password|passwd|"
            r"postgres_password)\s*[:=]\s*"
            r"""(?:"[^"\r\n]+"|'[^'\r\n]+'|[^\s,;]+)""",
            "[REDACTED_PASSWORD]"
        ),

        SensitiveDataRule(
            "DP004",
            "API_KEY",
            r"\b(?:api_key|groq_api_key|"
            r"openai_api_key|api-key)"
            r"\s*[:=]\s*"
            r"""(?:"[^"\r\n]+"|'[^'\r\n]+'|[^\s,;]+)""",
            "[REDACTED_API_KEY]"
        ),

        # Email addresses

        SensitiveDataRule(
            "DP005",
            "EMAIL",
            r"\b[A-Za-z0-9._%+-]+"
            r"@[A-Za-z0-9.-]+"
            r"\.[A-Za-z]{2,}\b",
            "[REDACTED_EMAIL]"
        ),

        # Card-like numbers

        SensitiveDataRule(
            "DP006",
            "CARD",
            r"(?<![\w-])"
            r"(?:\d[ -]?){12,18}\d"
            r"(?![\w-])",
            "[REDACTED_CARD]"
        ),

        # Aadhaar-like numbers

        SensitiveDataRule(
            "DP007",
            "AADHAAR",
            r"(?<![\w-])"
            r"\d{4}[ -]?\d{4}[ -]?\d{4}"
            r"(?![\w-])",
            "[REDACTED_AADHAAR]"
        ),

        # PAN-like identifiers

        SensitiveDataRule(
            "DP008",
            "PAN",
            r"\b[A-Z]{5}[0-9]{4}[A-Z]\b",
            "[REDACTED_PAN]"
        ),

        # Indian mobile numbers

        SensitiveDataRule(
            "DP009",
            "PHONE",
            r"(?<![\w-])"
            r"(?:\+91[ -]?)?"
            r"[6-9]\d{4}[ -]?\d{5}"
            r"(?![\w-])",
            "[REDACTED_PHONE]"
        )
    )

    def __init__(self):

        self.compiled_rules = tuple(

            (
                rule,
                re.compile(
                    rule.pattern,
                    re.IGNORECASE
                )
            )

            for rule in self.RULES
        )

    # =================================================
    # REDACT SENSITIVE TEXT
    # =================================================

    def sanitize_text(
        self,
        text: str
    ) -> DataProtectionResult:

        if not isinstance(text, str):

            raise TypeError(
                "Text must be a string"
            )

        if len(text) > self.MAX_TEXT_LENGTH:

            raise ValueError(
                "Text exceeds protection limit"
            )

        sanitized = text

        categories = set()

        redaction_count = 0

        for rule, pattern in self.compiled_rules:

            sanitized, count = pattern.subn(

                rule.replacement,

                sanitized
            )

            if count:

                categories.add(
                    rule.category
                )

                redaction_count += count

        return DataProtectionResult(

            contains_sensitive_data=(
                redaction_count > 0
            ),

            sanitized_text=sanitized,

            detected_categories=tuple(
                sorted(categories)
            ),

            redaction_count=redaction_count,

            protection_version=self.VERSION
        )

    # =================================================
    # NORMALIZE STRUCTURED DATA KEYS
    # =================================================

    @staticmethod
    def normalize_key(key: str) -> str:

        # Convert camelCase to snake_case.

        key = re.sub(
            r"([a-z0-9])([A-Z])",
            r"\1_\2",
            key
        )

        key = re.sub(
            r"[\s-]+",
            "_",
            key
        )

        return key.strip().casefold()

    # =================================================
    # RECURSIVE STRUCTURED DATA SANITIZATION
    # =================================================

    def sanitize_data(self, data):

        nodes = 0

        def walk(value, depth):

            nonlocal nodes

            nodes += 1

            if nodes > self.MAX_NODES:

                raise ValueError(
                    "Data exceeds node limit"
                )

            if depth > self.MAX_NESTING_DEPTH:

                raise ValueError(
                    "Data exceeds nesting limit"
                )

            # Sanitize dictionaries.

            if isinstance(value, dict):

                result = {}

                for key, item in value.items():

                    if not isinstance(key, str):

                        raise TypeError(
                            "Dictionary keys must "
                            "be strings"
                        )

                    normalized_key = (
                        self.normalize_key(key)
                    )

                    if normalized_key in (
                        self.SENSITIVE_KEYS
                    ):

                        nodes += 1

                        if nodes > self.MAX_NODES:

                            raise ValueError(
                                "Data exceeds node limit"
                            )

                        result[key] = "[REDACTED]"

                    else:

                        safe_key = (
                            self.sanitize_text(key)
                            .sanitized_text
                        )

                        if safe_key in result:

                            raise ValueError(
                                "Sanitized key collision"
                            )

                        result[safe_key] = walk(
                            item,
                            depth + 1
                        )

                return result

            # Sanitize lists and tuples.

            if isinstance(value, (list, tuple)):

                return [

                    walk(item, depth + 1)

                    for item in value
                ]

            # Sanitize text values.

            if isinstance(value, str):

                return self.sanitize_text(
                    value
                ).sanitized_text

            # Reject non-finite numbers.

            if isinstance(value, float):

                if not math.isfinite(value):

                    raise ValueError(
                        "Non-finite numeric value"
                    )

                return value

            # Preserve JSON-compatible primitives.

            if (
                value is None
                or isinstance(value, (bool, int))
            ):

                return value

            raise TypeError(
                "Unsupported data type"
            )

        return walk(data, 0)
