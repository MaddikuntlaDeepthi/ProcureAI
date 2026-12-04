
"""
Evidence-backed deterministic policy responses.

Supports explicit INR approval threshold questions
under the synthetic POL002 purchase approval policy.
"""

import re

from app.services.policy_rules import PolicyRules


class PolicyResponseBuilder:

    VERSION = "1.0.0"

    REQUIRED_EVIDENCE = (
        "policy id: pol002 | version: 1.0 |",
        "purchases up to inr 50,000 require "
        "department manager approval.",
        "purchases above inr 50,000 and up "
        "to inr 500,000 require procurement "
        "manager approval.",
        "purchases above inr 500,000 require "
        "finance director approval.",
        "the total procurement cost, including "
        "applicable taxes, must not exceed "
        "the approved budget.",
        "purchase orders must not be issued "
        "without the required human approval.",
        "all approvals and procurement decisions "
        "must be recorded in an audit trail."
    )

    AMOUNT_PATTERN = re.compile(
        r"(?:\bINR\s*|₹\s*)"
        r"([0-9]+(?:,[0-9]+)*"
        r"(?:\.[0-9]+)?)"
        r"(?![\w.,])",
        re.IGNORECASE
    )

    # =================================================
    # 1. NORMALIZE POLICY EVIDENCE
    # =================================================

    @staticmethod
    def normalize_text(text):

        return " ".join(
            text.casefold().split()
        )

    # =================================================
    # 2. VERIFY RETRIEVED POLICY EVIDENCE
    # =================================================

    @classmethod
    def find_policy_source(cls, sources):

        for source in sources:

            if source.get("filename") != (
                PolicyRules.POLICY_FILENAME
            ):
                continue

            text = cls.normalize_text(
                source.get("text", "")
            )

            if all(
                phrase in text
                for phrase in cls.REQUIRED_EVIDENCE
            ):
                return source

        return None

    # =================================================
    # 3. IDENTIFY APPROVAL QUESTIONS
    # =================================================

    @staticmethod
    def is_approval_question(question):

        normalized = question.casefold()

        approval_terms = (
            "approval",
            "approve",
            "approver",
            "authorization",
            "authorise",
            "authorize",
            "sign off"
        )

        return any(
            re.search(
                r"\b" + re.escape(term) + r"\b",
                normalized
            )
            for term in approval_terms
        )

    # =================================================
    # 4. BUILD EVIDENCE-BACKED RESPONSE
    # =================================================

    @classmethod
    def build(cls, question, sources):

        if not cls.is_approval_question(question):
            return None

        source = cls.find_policy_source(sources)

        if source is None:
            return None

        # Limit deterministic amount assessments to
        # simple, explicit questions about authority.

        normalized = " ".join(question.split())

        match = re.fullmatch(
            r"(?:who (?:must|should|can) approve|"
            r"what approval is required for|"
            r"who is the approval authority for)"
            r"\s+(?:a\s+)?"
            r"(?:purchase of\s+|"
            r"total procurement cost of\s+)?"
            r"(?:INR\s*|₹\s*)"
            r"([0-9]+(?:,[0-9]+)*"
            r"(?:\.[0-9]{1,2})?)"
            r"\s*\??",
            normalized,
            re.IGNORECASE
        )

        if match:

            amount = match.group(1)

            # Validate Indian or international
            # digit grouping before removing commas.

            if "," in amount:

                integer_part = amount.split(".")[0]

                valid_grouping = (
                    re.fullmatch(
                        r"\d{1,3}(?:,\d{3})+",
                        integer_part
                    )
                    or re.fullmatch(
                        r"\d{1,2}(?:,\d{2})*,\d{3}",
                        integer_part
                    )
                )

                if not valid_grouping:
                    return None

            try:

                answer = (
                    PolicyRules.build_amount_response(
                        total_amount=amount.replace(",", ""),
                        currency="INR"
                    )
                )

            except ValueError:
                return None

            response_mode = (
                "DETERMINISTIC_APPROVAL_AMOUNT"
            )

        elif re.fullmatch(
            r"(?:what are|list|show|explain)"
            r"\s+(?:the\s+)?"
            r"(?:purchase\s+|procurement\s+)?"
            r"approval thresholds"
            r"(?:\s+(?:in|under|for)\s+POL002)?"
            r"\s*\??",
            normalized,
            re.IGNORECASE
        ):

            answer = (
                PolicyRules.build_threshold_summary()
            )

            response_mode = (
                "DETERMINISTIC_APPROVAL_THRESHOLDS"
            )

        else:

            # Preserve general RAG handling for
            # questions outside the supported scope.

            return None

        return {
            "status": "ANSWERED",
            "answer": (
                f"{answer} [{source['source_id']}]"
            ),
            "sources": [
                {
                    "source_id": source["source_id"],
                    "filename": source["filename"],
                    "page_number": source["page_number"],
                    "chunk_id": source["chunk_id"]
                }
            ],
            "metadata": {
                "response_mode": response_mode,
                "policy_id": PolicyRules.POLICY_ID,
                "policy_version": PolicyRules.VERSION,
                "response_builder_version": cls.VERSION,
                "retrieval_method": "HYBRID_RRF",
                "cited_sources": 1,
                "input_tokens": 0,
                "output_tokens": 0,
                "total_tokens": 0,
                "generation_attempts": 0
            },
            "human_approval_required": True,
            "purchase_authorized": False,
            "payment_authorized": False,
            "payment_executed": False
        }
