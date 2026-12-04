
import pytest

from evaluation.tool_calling.trace_collector import (
    EvaluationTraceCollector
)


@pytest.fixture
def collector():

    return EvaluationTraceCollector()


@pytest.fixture
def result():

    return {
        "tool_name": "search_products",
        "status": "SUCCESS",
        "data": {
            "products": [
                {
                    "product_id": "PRD001",
                    "reference_price": "45000.00"
                }
            ]
        },
        "error": None
    }


def test_initial_state(collector):

    assert collector.count() == 0
    assert collector.snapshot() == []


def test_record_execution(collector, result):

    collector.record(
        "search_products",
        result
    )

    assert collector.count() == 1


def test_selected_tools(collector, result):

    collector.record(
        "search_products",
        result
    )

    assert collector.get_selected_tools() == [
        "search_products"
    ]


def test_successful_tools(collector, result):

    collector.record(
        "search_products",
        result
    )

    assert collector.get_successful_tools() == [
        "search_products"
    ]


def test_failed_execution(collector, result):

    result["status"] = "EXECUTION_ERROR"
    result["data"] = None

    collector.record(
        "search_products",
        result
    )

    assert collector.count() == 1
    assert collector.get_successful_tools() == []


def test_snapshot_structure(collector, result):

    collector.record(
        "search_products",
        result
    )

    snapshot = collector.snapshot()

    assert snapshot[0]["result"]["data"][
        "products"
    ][0]["product_id"] == "PRD001"


def test_original_data_isolation(collector, result):

    collector.record(
        "search_products",
        result
    )

    result["data"]["products"][0][
        "product_id"
    ] = "MODIFIED"

    snapshot = collector.snapshot()

    assert snapshot[0]["result"]["data"][
        "products"
    ][0]["product_id"] == "PRD001"


def test_snapshot_isolation(collector, result):

    collector.record(
        "search_products",
        result
    )

    snapshot = collector.snapshot()

    snapshot.clear()

    assert collector.count() == 1


def test_unknown_tool(collector, result):

    with pytest.raises(ValueError):

        collector.record(
            "execute_payment",
            result
        )


def test_invalid_tool_name(collector, result):

    with pytest.raises(TypeError):

        collector.record(
            None,
            result
        )


def test_invalid_result(collector):

    with pytest.raises(TypeError):

        collector.record(
            "search_products",
            "invalid"
        )


def test_tool_identity_mismatch(
    collector,
    result
):

    with pytest.raises(ValueError):

        collector.record(
            "search_suppliers",
            result
        )


def test_invalid_status(collector, result):

    result["status"] = "PAYMENT_APPROVED"

    with pytest.raises(ValueError):

        collector.record(
            "search_products",
            result
        )


def test_invalid_success_data(
    collector,
    result
):

    result["data"] = None

    with pytest.raises(ValueError):

        collector.record(
            "search_products",
            result
        )


def test_execution_limit(collector, result):

    for _ in range(8):

        collector.record(
            "search_products",
            result
        )

    with pytest.raises(RuntimeError):

        collector.record(
            "search_products",
            result
        )

    assert collector.count() == 8


def test_close(collector, result):

    collector.close()

    with pytest.raises(RuntimeError):

        collector.record(
            "search_products",
            result
        )


def test_clear(collector, result):

    collector.record(
        "search_products",
        result
    )

    collector.clear()

    assert collector.count() == 0


def test_context_manager(result):

    with EvaluationTraceCollector() as collector:

        collector.record(
            "search_products",
            result
        )

        assert collector.count() == 1

    assert collector.count() == 0

    with pytest.raises(RuntimeError):

        collector.record(
            "search_products",
            result
        )


def test_raw_arguments_not_collected(
    collector,
    result
):

    result["arguments"] = "confidential"
    result["system_prompt"] = "internal prompt"

    collector.record(
        "search_products",
        result
    )

    snapshot = collector.snapshot()

    assert "confidential" not in str(snapshot)

    assert "internal prompt" not in str(snapshot)


def test_error_details_not_collected(
    collector,
    result
):

    result["status"] = "EXECUTION_ERROR"
    result["data"] = None

    result["error"] = {
        "message": "Confidential internal error"
    }

    collector.record(
        "search_products",
        result
    )

    assert "Confidential internal error" not in (
        str(collector.snapshot())
    )
