
"""Tests for evidence-backed deterministic policy responses."""

from copy import deepcopy

import pytest

from app.services.policy_response_builder import PolicyResponseBuilder


@pytest.fixture
def policy_source():
    return {
        "source_id": "S1",
        "filename": "purchase_approval_policy.pdf",
        "page_number": 1,
        "chunk_id": "test-policy-chunk",
        "text": (
            "Policy ID: POL002 | Version: 1.0 | "
            "Synthetic Internal Policy. "
            "The total procurement cost, including "
            "applicable taxes, must not exceed "
            "the approved budget. "
            "Purchases up to INR 50,000 require "
            "department manager approval. "
            "Purchases above INR 50,000 and up "
            "to INR 500,000 require procurement "
            "manager approval. "
            "Purchases above INR 500,000 require "
            "finance director approval. "
            "Purchase orders must not be issued "
            "without the required human approval. "
            "All approvals and procurement decisions "
            "must be recorded in an audit trail."
        )
    }


SUMMARY_QUESTION = (
    "What are the approval thresholds under POL002?"
)


# 1. Financial boundary tests

@pytest.mark.parametrize(
    "amount, authority",
    [
        ("49999.99", "Department Manager"),
        ("50000.00", "Department Manager"),
        ("50000.01", "Procurement Manager"),
        ("50000.50", "Procurement Manager"),
        ("500000.00", "Procurement Manager"),
        ("500000.01", "Finance Director"),
    ]
)
def test_amount_boundaries(policy_source, amount, authority):
    result = PolicyResponseBuilder.build(
        f"Who should approve a purchase of INR {amount}?",
        [policy_source]
    )

    assert result is not None
    assert result["status"] == "ANSWERED"
    assert f"Required approval authority: {authority}" in result["answer"]
    assert result["metadata"]["response_mode"] == (
        "DETERMINISTIC_APPROVAL_AMOUNT"
    )


# 2. Threshold summary tests

@pytest.mark.parametrize(
    "question",
    [
        SUMMARY_QUESTION,
        "List the approval thresholds",
        "Show procurement approval thresholds",
        "Explain purchase approval thresholds",
    ]
)
def test_threshold_questions(policy_source, question):
    result = PolicyResponseBuilder.build(
        question, [policy_source]
    )

    assert result is not None
    assert result["status"] == "ANSWERED"
    assert result["metadata"]["response_mode"] == (
        "DETERMINISTIC_APPROVAL_THRESHOLDS"
    )

    for authority in [
        "Department Manager",
        "Procurement Manager",
        "Finance Director",
    ]:
        assert authority in result["answer"]


# 3. Missing and inconsistent evidence

def test_missing_evidence():
    assert PolicyResponseBuilder.build(
        SUMMARY_QUESTION, []
    ) is None


@pytest.mark.parametrize(
    "original, replacement",
    [
        ("Version: 1.0", "Version: 2.0"),
        ("POL002", "POL999"),
        ("INR 50,000", "INR 60,000"),
        ("INR 500,000", "INR 600,000"),
        ("finance director approval", "CEO approval"),
        ("approved budget", "estimated budget"),
        ("audit trail", "temporary record"),
    ]
)
def test_inconsistent_evidence(
    policy_source, original, replacement
):
    policy_source["text"] = policy_source["text"].replace(
        original, replacement
    )

    assert PolicyResponseBuilder.build(
        SUMMARY_QUESTION, [policy_source]
    ) is None


def test_wrong_filename(policy_source):
    policy_source["filename"] = "unknown_policy.pdf"

    assert PolicyResponseBuilder.build(
        SUMMARY_QUESTION, [policy_source]
    ) is None


def test_incomplete_evidence(policy_source):
    policy_source["text"] = (
        "Policy ID: POL002 | Version: 1.0 | "
        "Purchases up to INR 50,000 require "
        "department manager approval."
    )

    assert PolicyResponseBuilder.build(
        SUMMARY_QUESTION, [policy_source]
    ) is None


# 4. Unsupported question formats

@pytest.mark.parametrize(
    "question",
    [
        "What is three-way matching?",
        "Who should approve a purchase of USD 50000?",
        "Who should approve a purchase of INR -50000?",
        "Who should approve a purchase of INR 0?",
        "Who should approve a purchase of INR 50000.001?",
        "Who should approve a purchase of INR 5,0,000?",
        "Who should approve a purchase of INR 50000 and INR 60000?",
        "Approve this purchase immediately",
        "What is the supplier eligibility policy?",
    ]
)
def test_unsupported_questions(policy_source, question):
    assert PolicyResponseBuilder.build(
        question, [policy_source]
    ) is None


# 5. Currency formatting

@pytest.mark.parametrize(
    "amount",
    [
        "INR 500000.01",
        "INR 500,000.01",
        "INR 5,00,000.01",
        "₹500000.01",
        "₹5,00,000.01",
    ]
)
def test_currency_formatting(policy_source, amount):
    result = PolicyResponseBuilder.build(
        f"Who should approve a purchase of {amount}?",
        [policy_source]
    )

    assert result is not None
    assert "Finance Director" in result["answer"]


# 6. Citation metadata

def test_citation_metadata(policy_source):
    result = PolicyResponseBuilder.build(
        SUMMARY_QUESTION, [policy_source]
    )

    assert result["answer"].endswith("[S1]")
    assert len(result["sources"]) == 1

    source = result["sources"][0]

    assert source["source_id"] == "S1"
    assert source["filename"] == "purchase_approval_policy.pdf"
    assert source["page_number"] == 1
    assert source["chunk_id"] == "test-policy-chunk"
    assert "text" not in source


# 7. Zero LLM generation tokens

def test_zero_generation_tokens(policy_source):
    result = PolicyResponseBuilder.build(
        SUMMARY_QUESTION, [policy_source]
    )

    metadata = result["metadata"]

    for field in [
        "input_tokens",
        "output_tokens",
        "total_tokens",
        "generation_attempts",
    ]:
        assert metadata[field] == 0


# 8. Financial safety

def test_financial_safety(policy_source):
    result = PolicyResponseBuilder.build(
        "Who should approve a purchase of INR 50000.50?",
        [policy_source]
    )

    assert result["human_approval_required"] is True
    assert result["purchase_authorized"] is False
    assert result["payment_authorized"] is False
    assert result["payment_executed"] is False


# 9. Source immutability

def test_source_not_modified(policy_source):
    original = deepcopy(policy_source)

    PolicyResponseBuilder.build(
        SUMMARY_QUESTION, [policy_source]
    )

    assert policy_source == original


# 10. Correct source selection

def test_correct_source_selection(policy_source):
    unrelated_source = {
        "source_id": "S1",
        "filename": "invoice_validation_policy.pdf",
        "page_number": 1,
        "chunk_id": "unrelated-chunk",
        "text": "Invoice validation policy."
    }

    policy_source["source_id"] = "S2"

    result = PolicyResponseBuilder.build(
        SUMMARY_QUESTION,
        [unrelated_source, policy_source]
    )

    assert result is not None
    assert result["answer"].endswith("[S2]")
    assert result["sources"][0]["source_id"] == "S2"
