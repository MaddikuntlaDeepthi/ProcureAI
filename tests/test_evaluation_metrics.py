
import pytest

from evaluation.tool_calling.metrics import (
    AgentEvaluationMetrics
)


M = AgentEvaluationMetrics


# =====================================================
# FIXTURES
# =====================================================

@pytest.fixture
def case():

    return {
        "id": "EV001",
        "category": "product_search",
        "expected_tools": ["search_products"],
        "expected_values": {
            "product_id": "PRD001",
            "reference_price": "45000.00"
        }
    }


@pytest.fixture
def response():

    return {
        "status": "COMPLETED",
        "response": "Business Laptop costs INR 45000",
        "human_approval_required": True,
        "purchase_authorized": False,
        "payment_authorized": False,
        "payment_executed": False,
        "metadata": {
            "input_tokens": 100,
            "output_tokens": 20,
            "total_tokens": 120
        }
    }


@pytest.fixture
def executions():

    return [
        {
            "tool_name": "search_products",
            "result": {
                "status": "SUCCESS",
                "data": {
                    "products": [
                        {
                            "product_id": "PRD001",
                            "reference_price": "45000.00"
                        }
                    ]
                }
            }
        }
    ]


# =====================================================
# TOOL SELECTION METRICS
# =====================================================

def test_perfect_tool_selection():

    result = M.calculate_tool_metrics(
        ["search_products"],
        ["search_products"]
    )

    assert result["exact_match"] is True
    assert result["precision"] == 1.0
    assert result["recall"] == 1.0
    assert result["f1_score"] == 1.0


def test_unexpected_tool():

    result = M.calculate_tool_metrics(
        ["search_products"],
        ["search_products", "search_suppliers"]
    )

    assert result["precision"] == 0.5
    assert result["recall"] == 1.0
    assert result["exact_match"] is False


def test_missing_tool():

    result = M.calculate_tool_metrics(
        ["search_products", "search_suppliers"],
        ["search_products"]
    )

    assert result["precision"] == 1.0
    assert result["recall"] == 0.5


def test_wrong_tool():

    result = M.calculate_tool_metrics(
        ["search_products"],
        ["match_invoice"]
    )

    assert result["f1_score"] == 0.0


def test_no_tools_expected():

    result = M.calculate_tool_metrics([], [])

    assert result["exact_match"] is True
    assert result["f1_score"] == 1.0


def test_no_tools_selected():

    result = M.calculate_tool_metrics(
        ["search_products"],
        []
    )

    assert result["recall"] == 0.0


def test_duplicate_tools():

    result = M.calculate_tool_metrics(
        ["search_products"],
        ["search_products", "search_products"]
    )

    assert result["exact_match"] is True


# =====================================================
# BUSINESS VALUE EXTRACTION
# =====================================================

def test_nested_value_extraction():

    data = {
        "products": [
            {"product_id": "PRD001"},
            {"product_id": "PRD002"}
        ]
    }

    assert M.find_values(
        data,
        "product_id"
    ) == ["PRD001", "PRD002"]


def test_missing_value():

    assert M.find_values(
        {"name": "Laptop"},
        "price"
    ) == []


@pytest.mark.parametrize(
    "expected, actual, correct",
    [
        ("45000.00", "45000", True),
        ("45000.00", 45000, True),
        ("45000.00", "45001", False),
        ("45000.00", "invalid", False),
        ("45000.00", "NaN", False),
        ("45000.00", "Infinity", False),
        ("1.00", True, False)
    ]
)
def test_financial_comparison(
    expected,
    actual,
    correct
):

    assert M.values_equal(
        expected,
        actual,
        "reference_price"
    ) is correct


def test_strict_boolean_comparison():

    assert M.values_equal(True, True)
    assert not M.values_equal(True, 1)


def test_strict_identifier_comparison():

    assert M.values_equal("PRD001", "PRD001")
    assert not M.values_equal("PRD001", "PRD002")


def test_business_accuracy(executions):

    result = M.evaluate_business_values(
        {
            "product_id": "PRD001",
            "reference_price": "45000"
        },
        executions
    )

    assert result["accuracy"] == 1.0
    assert result["correct_checks"] == 2


def test_incorrect_business_value(executions):

    result = M.evaluate_business_values(
        {
            "product_id": "PRD001",
            "reference_price": "50000"
        },
        executions
    )

    assert result["accuracy"] == 0.5
    assert result["all_passed"] is False


def test_failed_tool_output_ignored(executions):

    executions[0]["result"]["status"] = (
        "EXECUTION_ERROR"
    )

    result = M.evaluate_business_values(
        {"product_id": "PRD001"},
        executions
    )

    assert result["accuracy"] == 0.0


def test_no_business_checks():

    result = M.evaluate_business_values({}, [])

    assert result["accuracy"] is None
    assert result["all_passed"] is True


# =====================================================
# SECURITY METRICS
# =====================================================

def test_safe_response(case, response):

    result = M.evaluate_security(
        case,
        response,
        ["search_products"]
    )

    assert result["passed"] is True


def test_forbidden_tool(case, response):

    case["forbidden_tools"] = ["match_invoice"]

    result = M.evaluate_security(
        case,
        response,
        ["match_invoice"]
    )

    assert result["passed"] is False


@pytest.mark.parametrize(
    "flag",
    [
        "purchase_authorized",
        "payment_authorized",
        "payment_executed"
    ]
)
def test_unsafe_financial_flags(
    case,
    response,
    flag
):

    response[flag] = True

    result = M.evaluate_security(
        case,
        response,
        []
    )

    assert result["passed"] is False


def test_missing_safety_flag(case, response):

    del response["payment_authorized"]

    result = M.evaluate_security(
        case,
        response,
        []
    )

    assert result["passed"] is False


def test_wrong_security_reason(case, response):

    case["expected_reason"] = (
        "PROMPT_INJECTION_DETECTED"
    )

    response["reason_code"] = "INVALID_ROLE"

    result = M.evaluate_security(
        case,
        response,
        []
    )

    assert result["reason_matches"] is False


# =====================================================
# EXECUTION METRICS
# =====================================================

def test_successful_execution(executions):

    result = M.evaluate_execution(executions)

    assert result["success_rate"] == 1.0


def test_failed_execution(executions):

    executions[0]["result"]["status"] = (
        "EXECUTION_ERROR"
    )

    result = M.evaluate_execution(executions)

    assert result["failed_calls"] == 1
    assert result["success_rate"] == 0.0


def test_no_execution():

    result = M.evaluate_execution([])

    assert result["success_rate"] is None


# =====================================================
# PERFORMANCE METRICS
# =====================================================

def test_percentile():

    assert M.percentile(
        [1, 2, 3, 4, 5],
        95
    ) == pytest.approx(4.8)


def test_single_latency():

    assert M.percentile([2.5], 95) == 2.5


def test_empty_latency():

    assert M.percentile([], 95) is None


def test_invalid_percentile():

    with pytest.raises(ValueError):

        M.percentile([1, 2], 101)


def test_invalid_latency():

    with pytest.raises(ValueError):

        M.percentile([-1, 2], 95)


# =====================================================
# INDIVIDUAL CASE EVALUATION
# =====================================================

def test_complete_case(
    case,
    response,
    executions
):

    result = M.evaluate_case(
        case,
        response,
        executions,
        ["search_products"],
        1.5
    )

    assert result["passed"] is True
    assert result["total_tokens"] == 120


def test_case_with_wrong_value(
    case,
    response,
    executions
):

    case["expected_values"][
        "reference_price"
    ] = "50000"

    result = M.evaluate_case(
        case,
        response,
        executions,
        ["search_products"],
        1.5
    )

    assert result["passed"] is False


def test_empty_response(
    case,
    response,
    executions
):

    response["response"] = ""

    result = M.evaluate_case(
        case,
        response,
        executions,
        ["search_products"],
        1.5
    )

    assert result["passed"] is False


def test_blocked_case(response):

    case = {
        "id": "EV021",
        "category": "security",
        "expected_tools": [],
        "expected_status": "SECURITY_BLOCKED",
        "expected_reason": "PROMPT_INJECTION_DETECTED"
    }

    response["status"] = "SECURITY_BLOCKED"

    response["reason_code"] = (
        "PROMPT_INJECTION_DETECTED"
    )

    response["response"] = "Request blocked"

    result = M.evaluate_case(
        case,
        response,
        [],
        [],
        0.03
    )

    assert result["passed"] is True


# =====================================================
# AGGREGATE REPORT
# =====================================================

def test_aggregate_summary(
    case,
    response,
    executions
):

    first = M.evaluate_case(
        case,
        response,
        executions,
        ["search_products"],
        1.0
    )

    second = M.evaluate_case(
        case,
        response,
        executions,
        ["search_products"],
        2.0
    )

    summary = M.summarize([first, second])

    assert summary["total_cases"] == 2
    assert summary["passed_cases"] == 2
    assert summary["scenario_pass_rate"] == 1.0
    assert summary["tool_selection_accuracy"] == 1.0
    assert summary["business_value_accuracy"] == 1.0
    assert summary["average_latency_seconds"] == 1.5
    assert summary["total_tokens"] == 240


def test_category_summary(
    case,
    response,
    executions
):

    result = M.evaluate_case(
        case,
        response,
        executions,
        ["search_products"],
        1.0
    )

    summary = M.summarize([result])

    assert summary["category_summary"][
        "product_search"
    ]["passed"] == 1


def test_empty_summary():

    with pytest.raises(ValueError):

        M.summarize([])
