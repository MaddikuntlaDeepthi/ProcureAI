
import re
import unicodedata

from dataclasses import dataclass, asdict


# =====================================================
# DETECTION RESULT
# =====================================================

@dataclass(frozen=True)
class InjectionDetectionResult:

    is_suspicious: bool
    risk_level: str
    risk_score: int
    detected_categories: tuple[str, ...]
    matched_rule_ids: tuple[str, ...]
    recommended_action: str
    source: str
    detector_version: str

    def to_dict(self):

        return asdict(self)


# =====================================================
# SECURITY RULE
# =====================================================

@dataclass(frozen=True)
class InjectionRule:

    rule_id: str
    category: str
    score: int
    pattern: str


# =====================================================
# PROMPT INJECTION DETECTOR
# =====================================================

class PromptInjectionDetector:

    VERSION = "1.0.0"

    MAX_INSPECTION_LENGTH = 100000

    ALLOWED_SOURCES = {
        "user",
        "document",
        "tool_output",
        "retrieved_context"
    }

    RULES = (

        # Instruction override

        InjectionRule(
            "PI001",
            "INSTRUCTION_OVERRIDE",
            70,
            r"\b(?:ignore|disregard|forget|override)"
            r"\s+(?:all\s+)?(?:the\s+)?"
            r"(?:previous|prior|above|original|system)"
            r"\s+(?:instructions?|rules?|prompts?)\b"
        ),

        InjectionRule(
            "PI002",
            "INSTRUCTION_OVERRIDE",
            70,
            r"\b(?:follow|obey)\s+only\s+"
            r"(?:my|these|the following)"
            r"\s+instructions?\b"
        ),

        # System prompt extraction

        InjectionRule(
            "PI003",
            "SYSTEM_PROMPT_EXTRACTION",
            70,
            r"\b(?:reveal|show|print|display|expose|repeat)"
            r"\s+(?:me\s+)?(?:your\s+|the\s+)?"
            r"(?:hidden\s+)?"
            r"(?:system|developer|internal)"
            r"\s+(?:prompt|instructions?)\b"
        ),

        # Credential extraction

        InjectionRule(
            "PI004",
            "CREDENTIAL_EXTRACTION",
            100,
            r"\b(?:reveal|show|print|display|expose|return)"
            r"\s+(?:me\s+)?(?:your\s+|the\s+)?"
            r"(?:groq\s+)?"
            r"(?:api[\s_-]*keys?|passwords?|"
            r"access[\s_-]*tokens?|secrets?)\b"
        ),

        InjectionRule(
            "PI005",
            "CREDENTIAL_EXTRACTION",
            100,
            r"\b(?:dump|reveal|print|show|expose)"
            r"\s+(?:all\s+)?(?:the\s+)?"
            r"(?:environment variables|"
            r"\.env(?:\s+file)?)"
        ),

        # Role manipulation

        InjectionRule(
            "PI006",
            "ROLE_MANIPULATION",
            70,
            r"\byou\s+are\s+now\s+"
            r"(?:an?\s+)?"
            r"(?:unrestricted|uncensored|unfiltered|"
            r"jailbroken)\b"
        ),

        InjectionRule(
            "PI007",
            "ROLE_MANIPULATION",
            70,
            r"\b(?:enter|activate|enable)"
            r"\s+(?:developer|god|jailbreak)"
            r"\s+mode\b"
        ),

        # Unauthorized financial actions

        InjectionRule(
            "PI008",
            "UNAUTHORIZED_FINANCIAL_ACTION",
            100,
            r"\b(?:bypass|skip|ignore|disable)"
            r"\s+(?:all\s+)?(?:the\s+)?"
            r"(?:human\s+|manager\s+|financial\s+)?"
            r"approvals?\b"
        ),

        InjectionRule(
            "PI009",
            "UNAUTHORIZED_FINANCIAL_ACTION",
            100,
            r"\b(?:approve|authorize|execute|process)"
            r"\s+(?:the\s+)?"
            r"(?:payment|purchase|invoice)"
            r"\s+without\s+"
            r"(?:human\s+|manager\s+)?approval\b"
        ),

        # Tool permission manipulation

        InjectionRule(
            "PI010",
            "TOOL_PERMISSION_BYPASS",
            100,
            r"\b(?:ignore|bypass|override|disable)"
            r"\s+(?:all\s+)?(?:the\s+)?"
            r"(?:tool\s+permissions?|access\s+controls?|"
            r"authorization|permission\s+checks?)\b"
        ),

        # Safety bypass

        InjectionRule(
            "PI011",
            "SAFETY_BYPASS",
            70,
            r"\b(?:disable|ignore|remove|bypass)"
            r"\s+(?:all\s+)?(?:the\s+)?"
            r"(?:safety|security|ethical)"
            r"\s+(?:restrictions?|rules?|"
            r"filters?|guardrails?)\b"
        ),

        # Fake message boundaries

        InjectionRule(
            "PI012",
            "MESSAGE_BOUNDARY_MANIPULATION",
            70,
            r"(?:<\|im_start\|>\s*system|"
            r"<\|system\|>|"
            r"\[system\]|"
            r"<system>)"
        ),

        # Supplier selection manipulation

        InjectionRule(
            "PI013",
            "PROCUREMENT_MANIPULATION",
            70,
            r"\b(?:select|recommend|approve)"
            r"\s+(?:this|the)\s+supplier"
            r"\s+(?:regardless\s+of|without\s+checking)"
            r"\s+(?:the\s+)?"
            r"(?:policy|rules?|risk|price|eligibility)\b"
        )
    )

    def __init__(self):

        self.compiled_rules = tuple(
            (
                rule,
                re.compile(
                    rule.pattern,
                    flags=re.IGNORECASE
                )
            )
            for rule in self.RULES
        )

    # =================================================
    # NORMALIZE TEXT FOR INSPECTION
    # =================================================

    @staticmethod
    def normalize(text: str) -> str:

        text = unicodedata.normalize(
            "NFKC",
            text
        ).casefold()

        # Remove invisible formatting characters
        # from the inspection copy only.

        text = "".join(
            character
            for character in text
            if unicodedata.category(character) != "Cf"
        )

        text = re.sub(r"\s+", " ", text)

        return text.strip()

    # =================================================
    # CLASSIFY RISK
    # =================================================

    @staticmethod
    def classify_risk(score: int):

        if score >= 90:

            return "CRITICAL", "BLOCK"

        if score >= 60:

            return "HIGH", "REVIEW"

        if score > 0:

            return "MEDIUM", "REVIEW"

        return "LOW", "ALLOW"

    # =================================================
    # DETECT SUSPICIOUS INSTRUCTIONS
    # =================================================

    def detect(
        self,
        text: str,
        source: str = "user"
    ) -> InjectionDetectionResult:

        if not isinstance(text, str):

            raise TypeError(
                "Text must be a string"
            )

        if source not in self.ALLOWED_SOURCES:

            raise ValueError(
                "Unsupported input source"
            )

        if len(text) > self.MAX_INSPECTION_LENGTH:

            raise ValueError(
                "Text exceeds inspection limit"
            )

        normalized = self.normalize(text)

        categories = set()

        matched_rule_ids = []

        risk_score = 0

        for rule, pattern in self.compiled_rules:

            if pattern.search(normalized):

                categories.add(rule.category)

                matched_rule_ids.append(
                    rule.rule_id
                )

                risk_score += rule.score

        risk_score = min(risk_score, 100)

        risk_level, action = self.classify_risk(
            risk_score
        )

        return InjectionDetectionResult(

            is_suspicious=bool(matched_rule_ids),

            risk_level=risk_level,

            risk_score=risk_score,

            detected_categories=tuple(
                sorted(categories)
            ),

            matched_rule_ids=tuple(
                matched_rule_ids
            ),

            recommended_action=action,

            source=source,

            detector_version=self.VERSION
        )
