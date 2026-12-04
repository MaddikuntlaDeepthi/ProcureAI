
from unittest.mock import Mock

from app.llm.client import (
    LLMClient,
    LLMResponse,
    LLMError
)

from app.core.exceptions import (
    ExtractionAPIError,
    ExtractionValidationError
)

from app.services.request_extraction import (
    RequestExtractionService
)


VALID_JSON = """
{
    "product_name": "business laptops",
    "quantity": 100,
    "budget": "5000000",
    "currency": "INR",
    "delivery_days": 7,
    "delivery_location": "Hyderabad"
}
"""


INVALID_JSON = """
{
    "product_name": "business laptops",
    "quantity": -100
}
"""


def create_response(content):

    return LLMResponse(
        content=content,
        model="mock-model",
        input_tokens=100,
        output_tokens=50,
        total_tokens=150,
        latency_seconds=0.1,
        finish_reason="stop"
    )


def create_service(mock_client):

    return RequestExtractionService(
        llm_client=mock_client,
        max_attempts=2,
        min_wait=0,
        max_wait=0
    )


def main():

    print("=" * 65)
    print("PROCUREAI - EXTRACTION RETRY VERIFICATION")
    print("=" * 65)

    # TEST 1: First attempt succeeds

    print("\nTEST 1: FIRST ATTEMPT SUCCESS")

    client = Mock(spec=LLMClient)

    client.generate.return_value = (
        create_response(VALID_JSON)
    )

    service = create_service(client)

    result = service.extract(
        "Need 100 business laptops"
    )

    assert result.attempts == 1
    assert result.is_complete
    assert client.generate.call_count == 1

    print("First attempt success: PASSED")

    # TEST 2: Invalid schema then valid schema

    print("\nTEST 2: SCHEMA VALIDATION RETRY")

    client = Mock(spec=LLMClient)

    client.generate.side_effect = [
        create_response(INVALID_JSON),
        create_response(VALID_JSON)
    ]

    service = create_service(client)

    result = service.extract(
        "Need 100 business laptops"
    )

    assert result.attempts == 2
    assert result.is_complete
    assert client.generate.call_count == 2

    print("Schema validation retry: PASSED")

    # TEST 3: Invalid JSON then valid JSON

    print("\nTEST 3: INVALID JSON RETRY")

    client = Mock(spec=LLMClient)

    client.generate.side_effect = [
        create_response("Invalid JSON"),
        create_response(VALID_JSON)
    ]

    service = create_service(client)

    result = service.extract(
        "Need 100 business laptops"
    )

    assert result.attempts == 2
    assert result.is_complete

    print("Invalid JSON retry: PASSED")

    # TEST 4: Retry exhaustion

    print("\nTEST 4: RETRY EXHAUSTION")

    client = Mock(spec=LLMClient)

    client.generate.return_value = (
        create_response(INVALID_JSON)
    )

    service = create_service(client)

    try:

        service.extract(
            "Need 100 business laptops"
        )

    except ExtractionValidationError:

        assert client.generate.call_count == 2

    else:

        raise AssertionError(
            "Expected extraction validation error"
        )

    print("Retry exhaustion: PASSED")

    # TEST 5: API errors must not be retried
    # again at the extraction layer

    print("\nTEST 5: API ERROR HANDLING")

    client = Mock(spec=LLMClient)

    client.generate.side_effect = LLMError(
        "Groq API rate limit exceeded"
    )

    service = create_service(client)

    try:

        service.extract(
            "Need 100 business laptops"
        )

    except ExtractionAPIError:

        assert client.generate.call_count == 1

    else:

        raise AssertionError(
            "Expected extraction API error"
        )

    print("API error handling: PASSED")

    # TEST 6: Invalid user input

    print("\nTEST 6: INVALID USER INPUT")

    client = Mock(spec=LLMClient)

    service = create_service(client)

    try:

        service.extract("   ")

    except ValueError:

        assert client.generate.call_count == 0

    else:

        raise AssertionError(
            "Expected input validation error"
        )

    print("Invalid user input: PASSED")

    # TEST 7: Cumulative token tracking

    print("\nTEST 7: CUMULATIVE TOKEN TRACKING")

    client = Mock(spec=LLMClient)

    client.generate.side_effect = [
        create_response(INVALID_JSON),
        create_response(VALID_JSON)
    ]

    service = create_service(client)

    result = service.extract(
        "Need 100 business laptops"
    )

    assert result.input_tokens == 200
    assert result.output_tokens == 100
    assert result.total_tokens == 300
    assert result.attempts == 2

    print("Input tokens:", result.input_tokens)
    print("Output tokens:", result.output_tokens)
    print("Total tokens:", result.total_tokens)
    print("Attempts:", result.attempts)

    print("Cumulative token tracking: PASSED")

    # TEST 8: Corrective prompt

    print("\nTEST 8: CORRECTIVE RETRY PROMPT")

    calls = client.generate.call_args_list

    first_prompt = calls[0].kwargs["system_prompt"]
    second_prompt = calls[1].kwargs["system_prompt"]

    assert first_prompt != second_prompt

    assert (
        "previous response failed"
        in second_prompt
    )

    print("Corrective retry prompt: PASSED")

    # TEST 9: Incomplete but valid requests
    # must not trigger retries

    print("\nTEST 9: VALID INCOMPLETE REQUEST")

    client = Mock(spec=LLMClient)

    client.generate.return_value = create_response(
        '{"product_name": "office chairs", "quantity": 25}'
    )

    service = create_service(client)

    result = service.extract(
        "Need 25 office chairs"
    )

    assert not result.is_complete
    assert result.attempts == 1
    assert client.generate.call_count == 1

    print("Valid incomplete request: PASSED")

    print("\n" + "=" * 65)
    print("ALL EXTRACTION RETRY TESTS PASSED")
    print("=" * 65)


if __name__ == "__main__":
    main()
