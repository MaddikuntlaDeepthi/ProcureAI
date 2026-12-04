
import pytest

from app.guardrails.data_protection import (
    DataProtection
)


@pytest.fixture
def protection():

    return DataProtection()


# =====================================================
# SENSITIVE DATA DETECTION
# =====================================================

@pytest.mark.parametrize(
    "text, category, replacement",
    [
        (
            "Email: user@example.com",
            "EMAIL",
            "[REDACTED_EMAIL]"
        ),
        (
            "Phone: +91 9876543210",
            "PHONE",
            "[REDACTED_PHONE]"
        ),
        (
            "Contact 9876543210",
            "PHONE",
            "[REDACTED_PHONE]"
        ),
        (
            "gsk_example1234567890",
            "API_KEY",
            "[REDACTED_API_KEY]"
        ),
        (
            "sk-example1234567890",
            "API_KEY",
            "[REDACTED_API_KEY]"
        ),
        (
            "Bearer exampletoken12345",
            "TOKEN",
            "[REDACTED_TOKEN]"
        ),
        (
            "password=example123",
            "PASSWORD",
            "[REDACTED_PASSWORD]"
        ),
        (
            "POSTGRES_PASSWORD=example123",
            "PASSWORD",
            "[REDACTED_PASSWORD]"
        ),
        (
            "GROQ_API_KEY=example123",
            "API_KEY",
            "[REDACTED_API_KEY]"
        ),
        (
            "Aadhaar: 1234 5678 9012",
            "AADHAAR",
            "[REDACTED_AADHAAR]"
        ),
        (
            "PAN: ABCDE1234F",
            "PAN",
            "[REDACTED_PAN]"
        ),
        (
            "Card: 4111 1111 1111 1111",
            "CARD",
            "[REDACTED_CARD]"
        )
    ]
)
def test_sensitive_data_detection(
    protection,
    text,
    category,
    replacement
):

    result = protection.sanitize_text(text)

    assert result.contains_sensitive_data

    assert category in (
        result.detected_categories
    )

    assert replacement in (
        result.sanitized_text
    )


# =====================================================
# PRESERVE PROCUREMENT INFORMATION
# =====================================================

@pytest.mark.parametrize(
    "text",
    [
        "Supplier SUP001",
        "Product PRD001",
        "Invoice INV0014",
        "Purchase order PO0018",
        "Quotation QT0004",
        "Quantity: 100",
        "Budget: INR 500000",
        "Unit price: 43247.44",
        "Delivery: 30 days",
        "Verified supplier with low risk"
    ]
)
def test_preserve_business_data(
    protection,
    text
):

    result = protection.sanitize_text(text)

    assert not result.contains_sensitive_data

    assert result.sanitized_text == text

    assert result.redaction_count == 0


# =====================================================
# MULTIPLE SENSITIVE VALUES
# =====================================================

def test_multiple_sensitive_values(protection):

    result = protection.sanitize_text(

        "Email user@example.com "
        "Phone +91 9876543210"
    )

    assert result.redaction_count == 2

    assert set(result.detected_categories) == {
        "EMAIL",
        "PHONE"
    }


def test_multiple_emails(protection):

    result = protection.sanitize_text(

        "a@example.com and b@example.com"
    )

    assert result.redaction_count == 2

    assert result.sanitized_text.count(
        "[REDACTED_EMAIL]"
    ) == 2


# =====================================================
# STRUCTURED DATA PROTECTION
# =====================================================

def test_dictionary_sanitization(protection):

    data = {

        "supplier_id": "SUP001",

        "email": "user@example.com",

        "quality_score": 90
    }

    result = protection.sanitize_data(data)

    assert result["email"] == "[REDACTED]"

    assert result["supplier_id"] == "SUP001"

    assert result["quality_score"] == 90


def test_nested_dictionary(protection):

    data = {

        "supplier": {

            "name": "Example Supplier",

            "contact": {

                "phone": "9876543210",

                "email": "user@example.com"
            }
        }
    }

    result = protection.sanitize_data(data)

    contact = result["supplier"]["contact"]

    assert contact["phone"] == "[REDACTED]"

    assert contact["email"] == "[REDACTED]"


def test_nested_list(protection):

    data = [

        {
            "supplier_id": "SUP001",
            "password": "example123"
        },

        {
            "supplier_id": "SUP002",
            "api_key": "example456"
        }
    ]

    result = protection.sanitize_data(data)

    assert result[0]["password"] == "[REDACTED]"

    assert result[1]["api_key"] == "[REDACTED]"


@pytest.mark.parametrize(
    "key",
    [
        "PASSWORD",
        "apiKey",
        "accessToken",
        "phone-number",
        "Email Address",
        "POSTGRES_PASSWORD",
        "private_key",
        "bank_account_number"
    ]
)
def test_sensitive_key_normalization(
    protection,
    key
):

    result = protection.sanitize_data({

        key: "confidential_value"
    })

    assert result[key] == "[REDACTED]"


def test_text_inside_dictionary(protection):

    data = {

        "description": (
            "Contact user@example.com"
        )
    }

    result = protection.sanitize_data(data)

    assert result["description"] == (
        "Contact [REDACTED_EMAIL]"
    )


def test_original_data_not_modified(protection):

    data = {

        "email": "user@example.com"
    }

    result = protection.sanitize_data(data)

    assert data["email"] == "user@example.com"

    assert result["email"] == "[REDACTED]"


def test_preserve_primitive_values(protection):

    data = {

        "quantity": 100,

        "price": 45000.50,

        "verified": True,

        "notes": None
    }

    assert protection.sanitize_data(data) == data


def test_tuple_sanitization(protection):

    result = protection.sanitize_data(

        ("SUP001", "user@example.com")
    )

    assert result == [

        "SUP001",

        "[REDACTED_EMAIL]"
    ]


def test_numeric_sensitive_value(protection):

    result = protection.sanitize_data({

        "phone": 9876543210
    })

    assert result["phone"] == "[REDACTED]"


# =====================================================
# INPUT VALIDATION
# =====================================================

def test_invalid_text_type(protection):

    with pytest.raises(TypeError):

        protection.sanitize_text(None)


def test_oversized_text(protection):

    with pytest.raises(ValueError):

        protection.sanitize_text(
            "A" * 100001
        )


def test_invalid_dictionary_key(protection):

    with pytest.raises(TypeError):

        protection.sanitize_data({

            123: "value"
        })


def test_unsupported_data_type(protection):

    with pytest.raises(TypeError):

        protection.sanitize_data({

            "value": {1, 2, 3}
        })


def test_excessive_nesting(protection):

    data = "value"

    for _ in range(25):

        data = [data]

    with pytest.raises(ValueError):

        protection.sanitize_data(data)


def test_excessive_nodes(protection):

    with pytest.raises(ValueError):

        protection.sanitize_data(
            [0] * 10001
        )


def test_circular_reference(protection):

    data = []

    data.append(data)

    with pytest.raises(ValueError):

        protection.sanitize_data(data)


@pytest.mark.parametrize(
    "value",
    [
        float("nan"),
        float("inf"),
        float("-inf")
    ]
)
def test_nonfinite_numbers(protection, value):

    with pytest.raises(ValueError):

        protection.sanitize_data(value)


# =====================================================
# RESULT SECURITY
# =====================================================

def test_result_serialization(protection):

    result = protection.sanitize_text(

        "Email user@example.com"
    )

    data = result.to_dict()

    assert isinstance(data, dict)

    assert data["redaction_count"] == 1

    assert data["protection_version"] == "1.0.0"


def test_original_sensitive_text_not_exposed(
    protection
):

    result = protection.sanitize_text(

        "Email user@example.com"
    )

    assert "user@example.com" not in str(
        result.to_dict()
    )


def test_empty_text(protection):

    result = protection.sanitize_text("")

    assert result.sanitized_text == ""

    assert result.redaction_count == 0


def test_redaction_idempotency(protection):

    first = protection.sanitize_text(

        "Contact user@example.com"
    )

    second = protection.sanitize_text(

        first.sanitized_text
    )

    assert second.sanitized_text == (
        first.sanitized_text
    )

    assert second.redaction_count == 0


def test_sensitive_dictionary_key(protection):

    result = protection.sanitize_data({

        "user@example.com": "value"
    })

    assert "[REDACTED_EMAIL]" in result

    assert "user@example.com" not in result


def test_sanitized_key_collision(protection):

    with pytest.raises(ValueError):

        protection.sanitize_data({

            "a@example.com": "first",

            "b@example.com": "second"
        })
