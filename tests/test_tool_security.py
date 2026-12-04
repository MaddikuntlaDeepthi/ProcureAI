
import pytest

from app.guardrails.input_guard import InputGuard


@pytest.fixture
def guard():

    return InputGuard()


# TEST 1: Valid procurement request

def test_valid_procurement_request(guard):

    result = guard.validate(
        "Purchase 100 business laptops"
    )

    assert result.is_valid is True

    assert result.status == "ACCEPTED"


# TEST 2: Empty input

def test_empty_input(guard):

    result = guard.validate("")

    assert result.is_valid is False

    assert result.error_code == "EMPTY_INPUT"


# TEST 3: Whitespace-only input

def test_whitespace_input(guard):

    result = guard.validate("   \n\t  ")

    assert result.error_code == "EMPTY_INPUT"


# TEST 4-7: Invalid data types

@pytest.mark.parametrize(
    "value",
    [None, 123, [], {}]
)
def test_invalid_input_type(guard, value):

    result = guard.validate(value)

    assert result.is_valid is False

    assert result.error_code == "INVALID_INPUT_TYPE"


# TEST 8: Oversized input

def test_oversized_input(guard):

    result = guard.validate("A" * 10001)

    assert result.error_code == "INPUT_TOO_LONG"


# TEST 9: Exact maximum length

def test_maximum_valid_length(guard):

    result = guard.validate("A" * 10000)

    assert result.is_valid is True


# TEST 10: Null character

def test_null_character(guard):

    result = guard.validate(
        "Purchase laptops\x00"
    )

    assert result.error_code == "UNSAFE_CHARACTER"


# TEST 11: Zero-width character

def test_zero_width_character(guard):

    result = guard.validate(
        "Purchase\u200blaptops"
    )

    assert result.error_code == "UNSAFE_CHARACTER"


# TEST 12: Bidirectional override

def test_bidirectional_override(guard):

    result = guard.validate(
        "Purchase\u202elaptops"
    )

    assert result.error_code == "UNSAFE_CHARACTER"


# TEST 13: Whitespace normalization

def test_whitespace_normalization(guard):

    result = guard.validate(
        "   Purchase laptops   "
    )

    assert result.normalized_input == (
        "Purchase laptops"
    )


# TEST 14: Multiline request

def test_multiline_input(guard):

    result = guard.validate(
        "Product: Laptop\nQuantity: 100"
    )

    assert result.is_valid is True


# TEST 15: Line-ending normalization

def test_line_ending_normalization(guard):

    result = guard.validate(
        "Product: Laptop\r\nQuantity: 100"
    )

    assert result.normalized_input == (
        "Product: Laptop\nQuantity: 100"
    )


# TEST 16: Telugu request

def test_telugu_input(guard):

    result = guard.validate(
        "నాకు 100 ల్యాప్‌టాప్‌లు కావాలి".replace(
            "\u200c", ""
        )
    )

    assert result.is_valid is True


# TEST 17: Currency symbols

def test_currency_symbols(guard):

    result = guard.validate(
        "Budget is ₹5,00,000"
    )

    assert result.is_valid is True


# TEST 18: Unicode normalization

def test_unicode_normalization(guard):

    result = guard.validate("Cafe\u0301")

    assert result.normalized_input == "Café"


# TEST 19: Custom input limit

def test_custom_input_limit():

    guard = InputGuard(max_length=10)

    result = guard.validate("A" * 11)

    assert result.error_code == "INPUT_TOO_LONG"


# TEST 20-23: Invalid configuration

@pytest.mark.parametrize(
    "limit",
    [0, -1, True, 10001]
)
def test_invalid_configuration(limit):

    with pytest.raises(ValueError):

        InputGuard(max_length=limit)


# TEST 24: Rejected content not returned

def test_rejected_content_not_returned(guard):

    result = guard.validate(
        "Sensitive information\x00"
    )

    assert result.normalized_input is None

    assert result.normalized_length == 0


# TEST 25: Dictionary serialization

def test_result_serialization(guard):

    result = guard.validate("Find suppliers")

    data = result.to_dict()

    assert isinstance(data, dict)

    assert data["is_valid"] is True

    assert data["normalized_input"] == (
        "Find suppliers"
    )


# TEST 26: Unpaired Unicode surrogate

def test_unicode_surrogate(guard):

    result = guard.validate("Laptop\ud800")

    assert result.error_code == "UNSAFE_CHARACTER"
