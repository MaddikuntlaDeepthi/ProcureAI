
import json
import logging

from app.llm.client import LLMClient


logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s | %(message)s"
)


def display_response(response):

    print("\nModel:", response.model)
    print("Input tokens:", response.input_tokens)
    print("Output tokens:", response.output_tokens)
    print("Total tokens:", response.total_tokens)
    print("Latency:", response.latency_seconds)
    print("Finish reason:", response.finish_reason)


def main():

    print("=" * 65)
    print("PROCUREAI - LLM CLIENT VERIFICATION")
    print("=" * 65)

    with LLMClient() as llm:

        # TEST 1: Normal text generation

        print("\nTEST 1: TEXT GENERATION")
        print("-" * 65)

        response = llm.generate(
            system_prompt=(
                "You are an enterprise "
                "procurement assistant."
            ),
            user_prompt=(
                "Explain supplier risk assessment "
                "in three sentences."
            )
        )

        print(response.content)

        display_response(response)

        # TEST 2: JSON generation

        print("\nTEST 2: JSON GENERATION")
        print("-" * 65)

        response = llm.generate(
            system_prompt=(
                "You are a procurement information "
                "extraction assistant. "
                "Return only a valid JSON object. "
                "Extract product_name, quantity, "
                "budget, currency, delivery_days "
                "and delivery_location. "
                "Convert lakh to its numeric value. "
                "Use null for missing information. "
                "Do not invent information."
            ),
            user_prompt=(
                "I need 100 business laptops "
                "for our Hyderabad office. "
                "My budget is INR 50 lakhs "
                "and I need delivery within 7 days."
            ),
            temperature=0.1,
            json_mode=True
        )

        structured_data = json.loads(
            response.content
        )

        assert isinstance(structured_data, dict)

        print(
            json.dumps(
                structured_data,
                indent=4
            )
        )

        display_response(response)

        expected = {
            "quantity": 100,
            "budget": 5000000,
            "currency": "INR",
            "delivery_days": 7
        }

        for field, value in expected.items():

            assert structured_data.get(field) == value, (
                f"Incorrect extraction: {field}"
            )

        print("\nStructured extraction checks: PASSED")

        # TEST 3: Input validation

        print("\nTEST 3: INPUT VALIDATION")
        print("-" * 65)

        try:

            llm.generate(
                system_prompt="Procurement assistant",
                user_prompt=""
            )

        except ValueError as exc:

            print("Validation successful:", exc)

        else:

            raise AssertionError(
                "Empty prompt should be rejected"
            )

    print("\n" + "=" * 65)
    print("ALL LLM CLIENT VERIFICATION TESTS PASSED")
    print("=" * 65)


if __name__ == "__main__":
    main()
