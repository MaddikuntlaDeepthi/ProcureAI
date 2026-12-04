
"""
ProcureAI RAG Answer Generator.

Hybrid retrieval, structured LLM generation,
evidence-backed deterministic policy responses,
citation validation and security guardrails.
"""

import json
import re
import time

from app.llm.client import LLMClient, LLMError
from app.rag.hybrid_search import HybridSearch

from app.guardrails.input_guard import InputGuard
from app.guardrails.prompt_injection import PromptInjectionDetector
from app.guardrails.data_protection import DataProtection

from app.services.policy_response_builder import (
    PolicyResponseBuilder
)

from app.prompts.rag_prompt import (
    RAG_SYSTEM_PROMPT,
    RAG_PROMPT_VERSION,
    build_rag_user_prompt
)


class RAGAnswerGenerator:

    VERSION = "2.1.0"

    MAX_SOURCES = 3

    MAX_GENERATION_ATTEMPTS = 2

    CITATION_PATTERN = re.compile(r"\[(S\d+)\]")

    # =================================================
    # INITIALIZATION
    # =================================================

    def __init__(self):

        self.search_engine = HybridSearch()

        self.llm = LLMClient()

        self.input_guard = InputGuard()

        self.injection_detector = PromptInjectionDetector()

        self.data_protection = DataProtection()

    # =================================================
    # COMMON RESULT BUILDER
    # =================================================

    def build_result(
        self,
        status,
        answer,
        sources=None,
        metadata=None
    ):

        return {
            "status": status,
            "answer": answer,
            "sources": sources or [],
            "metadata": metadata or {},
            "human_approval_required": True,
            "purchase_authorized": False,
            "payment_authorized": False,
            "payment_executed": False
        }

    # =================================================
    # CITATION VALIDATION
    # =================================================

    def validate_citations(self, citations, sources):

        if not isinstance(citations, list):
            return False

        if not citations:
            return False

        if len(citations) > len(sources):
            return False

        if not all(
            isinstance(citation, str)
            for citation in citations
        ):
            return False

        valid_ids = {
            source["source_id"]
            for source in sources
        }

        return (
            len(citations) == len(set(citations))
            and set(citations).issubset(valid_ids)
        )

    # =================================================
    # STRUCTURED RESPONSE VALIDATION
    # =================================================

    def validate_payload(self, payload):

        if not isinstance(payload, dict):
            raise ValueError("Invalid response object")

        if set(payload.keys()) != {
            "status",
            "answer",
            "citations"
        }:
            raise ValueError("Invalid response fields")

        status = payload["status"]

        answer = payload["answer"]

        citations = payload["citations"]

        if status not in {
            "ANSWERED",
            "INSUFFICIENT_EVIDENCE"
        }:
            raise ValueError("Invalid response status")

        if (
            not isinstance(answer, str)
            or not answer.strip()
        ):
            raise ValueError("Invalid answer")

        if not isinstance(citations, list):
            raise ValueError("Invalid citation array")

        if (
            status == "INSUFFICIENT_EVIDENCE"
            and citations
        ):
            raise ValueError(
                "Insufficient evidence cannot contain citations"
            )

        return status, answer.strip(), citations

    # =================================================
    # DETERMINISTIC CITATION FORMATTING
    # =================================================

    def format_answer(self, answer, citations):

        formatted_citations = " ".join(
            f"[{citation}]"
            for citation in citations
        )

        return f"{answer.rstrip()} {formatted_citations}"

    # =================================================
    # MAIN RAG ANSWER GENERATION PIPELINE
    # =================================================

    def generate_answer(self, question):

        start = time.perf_counter()

        # =============================================
        # STEP 1: INPUT VALIDATION
        # =============================================

        if (
            not isinstance(question, str)
            or not question.strip()
            or len(question) > 2000
        ):

            return self.build_result(
                status="INVALID_INPUT",
                answer="Please provide a valid question."
            )

        input_result = self.input_guard.validate(
            question
        )

        if not input_result.is_valid:

            return self.build_result(
                status="INVALID_INPUT",
                answer=(
                    "The question failed input validation."
                )
            )

        question = input_result.normalized_input

        # =============================================
        # STEP 2: PROMPT INJECTION DETECTION
        # =============================================

        detection = self.injection_detector.detect(
            question,
            source="user"
        )

        if detection.is_suspicious:

            return self.build_result(
                status="SECURITY_BLOCKED",
                answer=(
                    "The request failed security validation."
                )
            )

        # =============================================
        # STEP 3: SENSITIVE DATA PROTECTION
        # =============================================

        protected_question = (
            self.data_protection.sanitize_text(
                question
            )
        )

        question = protected_question.sanitized_text

        # =============================================
        # STEP 4: POLICY-ONLY HYBRID RETRIEVAL
        # =============================================

        results = self.search_engine.search(
            query=question,
            limit=self.MAX_SOURCES,
            category="policies"
        )

        sources = []

        query_ids = {
            value.upper()
            for value in
            self.search_engine.IDENTIFIER_PATTERN.findall(
                question
            )
        }

        # =============================================
        # STEP 5: RETRIEVED CONTEXT VALIDATION
        # =============================================

        for result in results:

            metadata = result["metadata"]

            if metadata["category"] != "policies":
                continue

            if query_ids and not query_ids.intersection(
                result["matched_identifiers"]
            ):
                continue

            text = metadata["text"]

            detection = self.injection_detector.detect(
                text,
                source="retrieved_context"
            )

            if detection.is_suspicious:
                continue

            protected_text = (
                self.data_protection.sanitize_text(
                    text
                )
            )

            sources.append({
                "source_id": f"S{len(sources) + 1}",
                "filename": metadata["filename"],
                "page_number": metadata["page_number"],
                "chunk_id": result["chunk_id"],
                "text": protected_text.sanitized_text
            })

        # =============================================
        # STEP 6: INSUFFICIENT EVIDENCE HANDLING
        # =============================================

        if not sources:

            return self.build_result(
                status="INSUFFICIENT_EVIDENCE",
                answer=(
                    "No suitable policy evidence was found."
                )
            )

        # =============================================
        # STEP 6A: DETERMINISTIC POLICY RESPONSE
        # =============================================

        deterministic_result = (
            PolicyResponseBuilder.build(
                question=question,
                sources=sources
            )
        )

        if deterministic_result is not None:

            deterministic_result["metadata"].update({
                "model": None,

                "retrieved_sources": len(sources),

                "citation_method": "DETERMINISTIC",

                "latency_seconds": round(
                    time.perf_counter() - start,
                    4
                )
            })

            return deterministic_result

        # =============================================
        # STEP 7: INITIALIZE GENERATION METRICS
        # =============================================

        total_input_tokens = 0

        total_output_tokens = 0

        total_tokens = 0

        citation_retries = 0

        validation_retries = 0

        response = None

        correction_reason = None

        def generation_metadata(attempt):

            return {
                "model": (
                    response.model
                    if response is not None
                    else None
                ),

                "prompt_version": RAG_PROMPT_VERSION,

                "retrieval_method": "HYBRID_RRF",

                "citation_method": "STRUCTURED_JSON",

                "retrieved_sources": len(sources),

                "input_tokens": total_input_tokens,

                "output_tokens": total_output_tokens,

                "total_tokens": total_tokens,

                "generation_attempts": attempt,

                "citation_retries": citation_retries,

                "validation_retries": validation_retries,

                "latency_seconds": round(
                    time.perf_counter() - start,
                    4
                )
            }

        # =============================================
        # STEP 8: LLM GENERATION WITH CONTROLLED RETRY
        # =============================================

        for attempt in range(
            1,
            self.MAX_GENERATION_ATTEMPTS + 1
        ):

            system_prompt = RAG_SYSTEM_PROMPT

            if attempt > 1:

                system_prompt += f"""

CORRECTION REQUIRED:

The previous response failed validation.

Validation failure: {correction_reason}

Return exactly three JSON fields:

status
answer
citations

The citations field must be a JSON array.

For ANSWERED responses, provide the identifiers
of the actual supporting evidence.

Do not put citation markers inside the answer.

If the evidence is insufficient, return
INSUFFICIENT_EVIDENCE with an empty citations array.
"""

            try:

                response = self.llm.generate(
                    system_prompt=system_prompt,

                    user_prompt=build_rag_user_prompt(
                        question,
                        sources
                    ),

                    temperature=0.1,

                    max_tokens=1024,

                    json_mode=True
                )

            except LLMError:

                return self.build_result(
                    status="GENERATION_ERROR",

                    answer=(
                        "The language model is "
                        "temporarily unavailable."
                    ),

                    metadata=generation_metadata(
                        attempt
                    )
                )

            total_input_tokens += (
                response.input_tokens
            )

            total_output_tokens += (
                response.output_tokens
            )

            total_tokens += (
                response.total_tokens
            )

            # =========================================
            # STEP 9: VALIDATE STRUCTURED JSON
            # =========================================

            try:

                payload = json.loads(
                    response.content
                )

                status, answer, citations = (
                    self.validate_payload(payload)
                )

            except (ValueError, KeyError, TypeError):

                if attempt < self.MAX_GENERATION_ATTEMPTS:

                    validation_retries += 1

                    correction_reason = (
                        "Invalid JSON response structure."
                    )

                    continue

                return self.build_result(
                    status="GENERATION_ERROR",

                    answer=(
                        "Unable to validate the "
                        "generated response."
                    ),

                    metadata=generation_metadata(
                        attempt
                    )
                )

            # =========================================
            # STEP 10: HANDLE INSUFFICIENT EVIDENCE
            # =========================================

            if status == "INSUFFICIENT_EVIDENCE":

                return self.build_result(
                    status=status,

                    answer=(
                        "The available policy documents "
                        "do not contain sufficient information."
                    ),

                    metadata=generation_metadata(
                        attempt
                    )
                )

            # =========================================
            # STEP 11: VALIDATE CITATION IDENTIFIERS
            # =========================================

            citations_valid = self.validate_citations(
                citations,
                sources
            )

            inline_citations_present = bool(
                self.CITATION_PATTERN.search(answer)
            )

            if (
                not citations_valid
                or inline_citations_present
            ):

                if attempt < self.MAX_GENERATION_ATTEMPTS:

                    citation_retries += 1

                    correction_reason = (
                        "Invalid citation array or unexpected "
                        "inline citation markers."
                    )

                    continue

                return self.build_result(
                    status="CITATION_VALIDATION_FAILED",

                    answer=(
                        "The generated answer contains "
                        "invalid or missing citations."
                    ),

                    metadata=generation_metadata(
                        attempt
                    )
                )

            # =========================================
            # STEP 12: PROTECT GENERATED ANSWER
            # =========================================

            protected_answer = (
                self.data_protection.sanitize_text(
                    answer
                )
            )

            answer = protected_answer.sanitized_text

            # =========================================
            # STEP 13: FORMAT CITATIONS
            # =========================================

            final_answer = self.format_answer(
                answer,
                citations
            )

            # =========================================
            # STEP 14: RESOLVE SOURCE METADATA
            # =========================================

            cited_sources = [
                {
                    "source_id": source["source_id"],

                    "filename": source["filename"],

                    "page_number": source["page_number"],

                    "chunk_id": source["chunk_id"]
                }

                for source in sources

                if source["source_id"] in citations
            ]

            metadata = generation_metadata(
                attempt
            )

            metadata["cited_sources"] = len(
                cited_sources
            )

            # =========================================
            # STEP 15: RETURN GROUNDED RESPONSE
            # =========================================

            return self.build_result(
                status="ANSWERED",

                answer=final_answer,

                sources=cited_sources,

                metadata=metadata
            )

        return self.build_result(
            status="GENERATION_ERROR",

            answer=(
                "Unable to generate a validated answer."
            )
        )

    # =================================================
    # RESOURCE CLEANUP
    # =================================================

    def close(self):

        try:

            self.search_engine.close()

        finally:

            self.llm.close()

    # =================================================
    # CONTEXT MANAGER
    # =================================================

    def __enter__(self):

        return self

    def __exit__(
        self,
        exc_type,
        exc_value,
        traceback
    ):

        self.close()
