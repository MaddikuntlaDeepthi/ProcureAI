
import json
import logging

from decimal import Decimal

from app.llm.client import LLMClient

from app.services.request_extraction import (
    RequestExtractionService
)


logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s | %(message)s"
)


def display_result(result):

    print(
        json.dumps(
            result.to_dict(),
            indent=4,
            ensure_ascii=False
        )
    )


def main():

    print("=" * 65)
    print("PROCUREAI - REQUEST EXTRACTION VERIFICATION")
    print("=" * 65)

    results = []

    with LLMClient() as llm:

        service = RequestExtractionService(llm)

        # TEST 1: Complete request

        print("\nTEST 1: COMPLETE PROCUREMENT REQUEST")
        print("-" * 65)

        result = service.extract(
            "I need 100 business laptops for our "
            "Hyderabad office. My budget is INR "
            "50 lakhs and I need delivery within "
            "7 days. Only verified suppliers."
        )

        display_result(result)

        assert result.is_complete
        assert result.request.quantity == 100
        assert result.request.budget == Decimal("5000000")
        assert result.request.currency == "INR"
        assert result.request.delivery_days == 7

        assert (
            result.request.delivery_location.lower()
            == "hyderabad"
        )

        assert (
            result.request.verified_suppliers_only
            is True
        )

        assert "laptop" in (
            result.request.product_name.lower()
        )

        assert result.request.minimum_warranty_months is None
        assert result.missing_fields == []

        results.append(result)

        print("Complete request extraction: PASSED")

        # TEST 2: Missing information

        print("\nTEST 2: INCOMPLETE PROCUREMENT REQUEST")
        print("-" * 65)

        result = service.extract(
            "I need 25 office chairs."
        )

        display_result(result)

        assert not result.is_complete
        assert result.request.quantity == 25

        assert "chair" in (
            result.request.product_name.lower()
        )

        assert result.request.budget is None
        assert result.request.currency is None
        assert result.request.delivery_days is None
        assert result.request.delivery_location is None

        assert set(result.missing_fields) == {
            "budget",
            "currency",
            "delivery_days",
            "delivery_location"
        }

        results.append(result)

        print("Incomplete request extraction: PASSED")

        # TEST 3: Unit conversions

        print("\nTEST 3: FINANCIAL AND TIME CONVERSIONS")
        print("-" * 65)

        result = service.extract(
            "We require 40 monitors for Chennai "
            "within three weeks. Our budget is "
            "INR 6 lakhs with a minimum warranty "
            "of two years."
        )

        display_result(result)

        assert result.is_complete
        assert result.request.quantity == 40
        assert result.request.budget == Decimal("600000")
        assert result.request.currency == "INR"
        assert result.request.delivery_days == 21

        assert (
            result.request.minimum_warranty_months
            == 24
        )

        assert (
            result.request.delivery_location.lower()
            == "chennai"
        )

        results.append(result)

        print("Financial and time conversions: PASSED")

        # TEST 4: Currency ambiguity

        print("\nTEST 4: AMBIGUOUS CURRENCY")
        print("-" * 65)

        result = service.extract(
            "Need 10 laptops for Hyderabad within "
            "7 days. Budget is 5 lakhs."
        )

        display_result(result)

        assert result.request.quantity == 10
        assert result.request.budget == Decimal("500000")
        assert result.request.currency is None
        assert "currency" in result.missing_fields
        assert not result.is_complete

        results.append(result)

        print("Currency ambiguity handling: PASSED")

        # TEST 5: Invalid user input

        print("\nTEST 5: INVALID USER INPUT")
        print("-" * 65)

        try:

            service.extract("   ")

        except ValueError as exc:

            print("Input validation:", exc)

        else:

            raise AssertionError(
                "Empty request should be rejected"
            )

        print("Invalid input validation: PASSED")

    # Inference summary

    total_input_tokens = sum(
        result.input_tokens
        for result in results
    )

    total_output_tokens = sum(
        result.output_tokens
        for result in results
    )

    total_tokens = sum(
        result.total_tokens
        for result in results
    )

    average_latency = sum(
        result.latency_seconds
        for result in results
    ) / len(results)

    print("\n" + "=" * 65)
    print("EXTRACTION VERIFICATION SUMMARY")
    print("=" * 65)

    print("Verification scenarios: 5")
    print("Successful LLM extractions:", len(results))
    print("Input tokens:", total_input_tokens)
    print("Output tokens:", total_output_tokens)
    print("Total tokens:", total_tokens)

    print(
        "Average latency:",
        round(average_latency, 4),
        "seconds"
    )

    print("\nALL REQUEST EXTRACTION TESTS PASSED")


if __name__ == "__main__":
    main()
