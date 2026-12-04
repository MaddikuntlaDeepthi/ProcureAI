
"""
Automated tests for deterministic procurement policy rules.
"""

from decimal import Decimal

import pytest

from app.services.policy_rules import PolicyRules


# =====================================================
# 1. FINANCIAL APPROVAL BOUNDARIES
# =====================================================

@pytest.mark.parametrize(
    "amount, expected_authority",
    [
        ("0.01", "Department Manager"),
        ("10000.00", "Department Manager"),
        ("49999.99", "Department Manager"),
        ("50000.00", "Department Manager"),
        ("50000.01", "Procurement Manager"),
        ("50000.50", "Procurement Manager"),
        ("100000.00", "Procurement Manager"),
        ("499999.99", "Procurement Manager"),
        ("500000.00", "Procurement Manager"),
        ("500000.01", "Finance Director"),
        ("1000000.00", "Finance Director"),
        ("10000000.00", "Finance Director"),
    ]
)
def test_approval_boundaries(
    amount,
    expected_authority
):

    result = PolicyRules.get_approval_authority(
        amount
    )

    assert (
        result["approval_authority"]
        == expected_authority
    )


# =====================================================
# 2. INVALID FINANCIAL AMOUNTS
# =====================================================

@pytest.mark.parametrize(
    "amount",
    [
        "0",
        "-1",
        "-50000",
        "",
        "invalid",
        "NaN",
        "Infinity",
        "-Infinity",
        "50000.001",
        "0.001",
        None,
        True,
        False,
        50000.50,
        [],
        {},
    ]
)
def test_invalid_amounts(amount):

    with pytest.raises(ValueError):

        PolicyRules.get_approval_authority(
            amount
        )


# =====================================================
# 3. SUPPORTED INPUT TYPES
# =====================================================

@pytest.mark.parametrize(
    "amount",
    [
        50000,
        "50000",
        Decimal("50000.00"),
    ]
)
def test_supported_amount_types(amount):

    result = PolicyRules.get_approval_authority(
        amount
    )

    assert result["total_amount"] == "50000.00"

    assert (
        result["approval_authority"]
        == "Department Manager"
    )


# =====================================================
# 4. CURRENCY VALIDATION
# =====================================================

@pytest.mark.parametrize(
    "currency",
    [
        "USD",
        "EUR",
        "GBP",
        "",
        None,
    ]
)
def test_unsupported_currency(currency):

    with pytest.raises(ValueError):

        PolicyRules.get_approval_authority(
            "50000",
            currency=currency
        )


# =====================================================
# 5. FINANCIAL SAFETY CONTROLS
# =====================================================

@pytest.mark.parametrize(
    "amount",
    [
        "10000",
        "100000",
        "1000000",
    ]
)
def test_financial_safety_flags(amount):

    result = PolicyRules.get_approval_authority(
        amount
    )

    assert result["human_approval_required"] is True

    assert result["purchase_authorized"] is False

    assert result["payment_authorized"] is False

    assert result["payment_executed"] is False

    assert result["budget_compliance_required"] is True

    assert result["audit_trail_required"] is True


# =====================================================
# 6. POLICY METADATA
# =====================================================

def test_policy_metadata():

    result = PolicyRules.get_approval_authority(
        "50000"
    )

    assert result["policy_id"] == "POL002"

    assert result["policy_version"] == "1.0.0"

    assert (
        result["policy_filename"]
        == "purchase_approval_policy.pdf"
    )

    assert result["currency"] == "INR"

    assert (
        result["amount_basis"]
        == "Total procurement cost including "
           "applicable taxes"
    )


# =====================================================
# 7. EXACT DECIMAL PRESERVATION
# =====================================================

def test_decimal_precision():

    result = PolicyRules.get_approval_authority(
        "50000.50"
    )

    assert result["total_amount"] == "50000.50"

    assert (
        result["approval_authority"]
        == "Procurement Manager"
    )


# =====================================================
# 8. STRUCTURED POLICY THRESHOLDS
# =====================================================

def test_threshold_structure():

    result = PolicyRules.get_approval_thresholds()

    thresholds = result["thresholds"]

    assert len(thresholds) == 3

    assert (
        thresholds[0]["maximum_inclusive"]
        == "50000.00"
    )

    assert (
        thresholds[1]["minimum_exclusive"]
        == "50000.00"
    )

    assert (
        thresholds[1]["maximum_inclusive"]
        == "500000.00"
    )

    assert (
        thresholds[2]["minimum_exclusive"]
        == "500000.00"
    )

    assert thresholds[2]["maximum_inclusive"] is None


def test_threshold_safety_flags():

    result = PolicyRules.get_approval_thresholds()

    assert result["human_approval_required"] is True

    assert result["purchase_authorized"] is False

    assert result["payment_authorized"] is False

    assert result["payment_executed"] is False


# =====================================================
# 9. DETERMINISTIC RESPONSE GENERATION
# =====================================================

def test_threshold_summary():

    answer = PolicyRules.build_threshold_summary()

    assert "POL002" in answer

    assert "Up to INR 50,000" in answer

    assert (
        "Above INR 50,000 and up to INR 500,000"
        in answer
    )

    assert "Above INR 500,000" in answer

    assert "Department Manager" in answer

    assert "Procurement Manager" in answer

    assert "Finance Director" in answer

    assert "applicable taxes" in answer

    assert "approved budget" in answer

    assert "audit trail" in answer


def test_amount_specific_response():

    answer = PolicyRules.build_amount_response(
        "50000.50"
    )

    assert "INR 50,000.50" in answer

    assert "Procurement Manager" in answer

    assert "Human approval required: Yes" in answer

    assert "Purchase authorized: No" in answer

    assert "Payment authorized: No" in answer

    assert "Budget compliance: Must be verified" in answer
