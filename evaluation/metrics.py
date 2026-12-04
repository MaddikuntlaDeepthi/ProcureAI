
import math
import re

from decimal import Decimal
from statistics import mean

from app.schemas.procurement_request import (
    ProcurementRequest
)


EVALUATED_FIELDS = [
    "product_name",
    "quantity",
    "budget",
    "currency",
    "delivery_days",
    "delivery_location",
    "verified_suppliers_only",
    "minimum_warranty_months"
]


def normalize_value(field, value):

    if value is None:
        return None

    if field == "budget":
        return Decimal(str(value))

    if isinstance(value, str):

        return re.sub(
            r"\s+",
            " ",
            value.strip().casefold()
        )

    return value


def evaluate_prediction(case, prediction):

    expected = ProcurementRequest.model_validate(
        case["expected"]
    ).model_dump()

    actual = prediction.model_dump()

    ignored = set(case.get("ignore_fields", []))

    field_results = {}

    unsupported_fields = 0
    expected_null_fields = 0

    missing_tp = 0
    missing_fp = 0
    missing_fn = 0

    for field in EVALUATED_FIELDS:

        if field in ignored:
            continue

        expected_value = normalize_value(
            field,
            expected[field]
        )

        actual_value = normalize_value(
            field,
            actual[field]
        )

        correct = expected_value == actual_value

        field_results[field] = {
            "expected": expected[field],
            "predicted": actual[field],
            "correct": correct
        }

        if expected_value is None:

            expected_null_fields += 1

            if actual_value is not None:
                unsupported_fields += 1

        if field in [
            "product_name",
            "quantity",
            "budget",
            "currency",
            "delivery_days",
            "delivery_location"
        ]:

            if expected_value is None:

                if actual_value is None:
                    missing_tp += 1
                else:
                    missing_fn += 1

            elif actual_value is None:

                missing_fp += 1

    requirements_text = " ".join(
        prediction.additional_requirements
    ).casefold()

    phrase_results = {
        phrase: phrase.casefold() in requirements_text
        for phrase in case.get("required_phrases", [])
    }

    correct_fields = sum(
        result["correct"]
        for result in field_results.values()
    )

    total_fields = len(field_results)

    exact_match = (
        correct_fields == total_fields
        and all(phrase_results.values())
    )

    return {
        "field_results": field_results,
        "phrase_results": phrase_results,
        "correct_fields": correct_fields,
        "total_fields": total_fields,
        "field_accuracy": (
            correct_fields / total_fields
            if total_fields else 0
        ),
        "exact_match": exact_match,
        "unsupported_fields": unsupported_fields,
        "expected_null_fields": expected_null_fields,
        "missing_tp": missing_tp,
        "missing_fp": missing_fp,
        "missing_fn": missing_fn
    }


def safe_divide(numerator, denominator):

    if denominator == 0:
        return None

    return numerator / denominator


def calculate_summary(results):

    successful = [
        row for row in results
        if row["success"]
    ]

    total = len(results)

    correct_fields = sum(
        row["metrics"]["correct_fields"]
        for row in successful
    )

    total_fields = sum(
        row["metrics"]["total_fields"]
        for row in successful
    )

    unsupported = sum(
        row["metrics"]["unsupported_fields"]
        for row in successful
    )

    expected_null = sum(
        row["metrics"]["expected_null_fields"]
        for row in successful
    )

    tp = sum(
        row["metrics"]["missing_tp"]
        for row in successful
    )

    fp = sum(
        row["metrics"]["missing_fp"]
        for row in successful
    )

    fn = sum(
        row["metrics"]["missing_fn"]
        for row in successful
    )

    exact_matches = sum(
        row["metrics"]["exact_match"]
        for row in successful
    )

    latencies = sorted(
        row["metadata"]["latency_seconds"]
        for row in successful
    )

    p95 = (
        latencies[
            math.ceil(0.95 * len(latencies)) - 1
        ]
        if latencies else None
    )

    precision = safe_divide(tp, tp + fp)
    recall = safe_divide(tp, tp + fn)

    f1 = (
        safe_divide(
            2 * precision * recall,
            precision + recall
        )
        if precision is not None
        and recall is not None
        else None
    )

    return {
        "total_cases": total,
        "successful_extractions": len(successful),
        "failed_extractions": total - len(successful),
        "extraction_success_rate": safe_divide(
            len(successful), total
        ),
        "field_accuracy_successful_cases": safe_divide(
            correct_fields, total_fields
        ),
        "exact_match_accuracy": safe_divide(
            exact_matches, total
        ),
        "unsupported_field_rate": safe_divide(
            unsupported, expected_null
        ),
        "missing_field_precision": precision,
        "missing_field_recall": recall,
        "missing_field_f1": f1,
        "average_latency_seconds": (
            mean(latencies) if latencies else None
        ),
        "p95_latency_seconds": p95,
        "total_input_tokens": sum(
            row["metadata"]["input_tokens"]
            for row in successful
        ),
        "total_output_tokens": sum(
            row["metadata"]["output_tokens"]
            for row in successful
        ),
        "total_tokens": sum(
            row["metadata"]["total_tokens"]
            for row in successful
        ),
        "application_retry_rate": safe_divide(
            sum(
                row["metadata"]["attempts"] > 1
                for row in successful
            ),
            len(successful)
        )
    }
