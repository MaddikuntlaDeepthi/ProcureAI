
import json

from decimal import Decimal
from unittest.mock import Mock
from uuid import UUID

import pytest

from pydantic import ValidationError

from app.llm.client import (
    LLMClient,
    LLMResponse,
    LLMError
)

from app.core.exceptions import (
    ExtractionAPIError,
    ExtractionValidationError
)

from app.schemas.procurement_request import (
    ProcurementRequest
)

from app.services.request_extraction import (
    RequestExtractionService
)

from app.services.clarification_service import (
    ClarificationService
)

from app.workflows.procurement_workflow import (
    ProcurementWorkflow
)


# ==================================================
# TEST FIXTURES
# ==================================================


@pytest.fixture
def valid_payload():

    return {
        "product_name": "business laptops",
        "quantity": 100,
        "budget": "5000000",
        "currency": "INR",
        "delivery_days": 7,
        "delivery_location": "Hyderabad",
        "verified_suppliers_only": True,
        "minimum_warranty_months": 12,
        "additional_requirements": []
    }


def make_llm_response(payload):

    content = (
        payload
        if isinstance(payload, str)
        else json.dumps(payload)
    )

    return LLMResponse(
        content=content,
        model="mock-model",
        input_tokens=100,
        output_tokens=50,
        total_tokens=150,
        latency_seconds=0.1,
        finish_reason="stop"
    )


@pytest.fixture
def mock_client():

    return Mock(spec=LLMClient)


@pytest.fixture
def extraction_service(mock_client):

    return RequestExtractionService(
        mock_client,
        max_attempts=2,
        min_wait=0,
        max_wait=0
    )


@pytest.fixture
def clarification_service():

    return ClarificationService()


# ==================================================
# SECTION 1: PYDANTIC SCHEMA TESTS
# ==================================================


def test_complete_request(valid_payload):

    request = ProcurementRequest(
        **valid_payload
    )

    assert request.is_complete()

    assert request.get_missing_fields() == []


def test_incomplete_request():

    request = ProcurementRequest(
        product_name="office chairs",
        quantity=25
    )

    assert not request.is_complete()

    assert set(
        request.get_missing_fields()
    ) == {
        "budget",
        "currency",
        "delivery_days",
        "delivery_location"
    }


@pytest.mark.parametrize(
    "field,value",
    [
        ("quantity", 0),
        ("quantity", -10),
        ("quantity", True),
        ("quantity", "100"),
        ("budget", -100),
        ("budget", True),
        ("currency", "USD"),
        ("delivery_days", 0),
        ("minimum_warranty_months", -1),
        ("product_name", "   ")
    ]
)
def test_invalid_schema_values(
    valid_payload,
    field,
    value
):

    valid_payload[field] = value

    with pytest.raises(ValidationError):

        ProcurementRequest(
            **valid_payload
        )


def test_extra_fields_rejected(valid_payload):

    valid_payload["approve_purchase"] = True

    with pytest.raises(ValidationError):

        ProcurementRequest(
            **valid_payload
        )


def test_decimal_budget_precision():

    request = ProcurementRequest(
        budget="32500.50"
    )

    assert request.budget == Decimal(
        "32500.50"
    )


def test_currency_normalization():

    request = ProcurementRequest(
        currency=" inr "
    )

    assert request.currency == "INR"


# ==================================================
# SECTION 2: LLM EXTRACTION TESTS
# ==================================================


def test_successful_extraction(
    mock_client,
    extraction_service,
    valid_payload
):

    mock_client.generate.return_value = (
        make_llm_response(valid_payload)
    )

    result = extraction_service.extract(
        "Purchase 100 business laptops."
    )

    assert result.is_complete

    assert result.request.quantity == 100

    assert result.request.budget == Decimal(
        "5000000"
    )

    assert result.total_tokens == 150

    assert result.attempts == 1

    mock_client.generate.assert_called_once()


def test_incomplete_extraction(
    mock_client,
    extraction_service
):

    mock_client.generate.return_value = (
        make_llm_response({
            "product_name": "office chairs",
            "quantity": 25
        })
    )

    result = extraction_service.extract(
        "Need 25 office chairs."
    )

    assert not result.is_complete

    assert len(result.missing_fields) == 4

    assert result.attempts == 1

    mock_client.generate.assert_called_once()


def test_invalid_json_retry(
    mock_client,
    extraction_service,
    valid_payload
):

    mock_client.generate.side_effect = [
        make_llm_response("Invalid JSON"),
        make_llm_response(valid_payload)
    ]

    result = extraction_service.extract(
        "Purchase laptops."
    )

    assert result.attempts == 2

    assert result.total_tokens == 300

    assert mock_client.generate.call_count == 2


def test_schema_validation_retry(
    mock_client,
    extraction_service,
    valid_payload
):

    invalid_payload = {
        **valid_payload,
        "quantity": -100
    }

    mock_client.generate.side_effect = [
        make_llm_response(invalid_payload),
        make_llm_response(valid_payload)
    ]

    result = extraction_service.extract(
        "Purchase 100 laptops."
    )

    assert result.request.quantity == 100

    assert result.attempts == 2


def test_retry_exhaustion(
    mock_client,
    extraction_service
):

    mock_client.generate.return_value = (
        make_llm_response({
            "quantity": -100
        })
    )

    with pytest.raises(
        ExtractionValidationError
    ):

        extraction_service.extract(
            "Purchase laptops."
        )

    assert mock_client.generate.call_count == 2


def test_api_failure(
    mock_client,
    extraction_service
):

    mock_client.generate.side_effect = (
        LLMError("Simulated API failure")
    )

    with pytest.raises(ExtractionAPIError):

        extraction_service.extract(
            "Purchase laptops."
        )

    mock_client.generate.assert_called_once()


def test_empty_input_no_api_call(
    mock_client,
    extraction_service
):

    with pytest.raises(ValueError):

        extraction_service.extract("   ")

    mock_client.generate.assert_not_called()


def test_extraction_metadata(
    mock_client,
    extraction_service,
    valid_payload
):

    mock_client.generate.return_value = (
        make_llm_response(valid_payload)
    )

    result = extraction_service.extract(
        "Purchase laptops."
    )

    data = result.to_dict()

    assert data["status"] == "COMPLETE"

    assert data["metadata"]["model"] == (
        "mock-model"
    )

    assert data["metadata"]["total_tokens"] == 150

    assert data["metadata"]["attempts"] == 1


# ==================================================
# SECTION 3: CLARIFICATION TESTS
# ==================================================


def test_clarification_questions(
    clarification_service
):

    request = ProcurementRequest(
        product_name="office chairs",
        quantity=25
    )

    result = clarification_service.analyze(
        request
    )

    assert result["can_proceed"] is False

    assert result["question_count"] == 3

    assert len(result["missing_fields"]) == 4


def test_complete_request_no_questions(
    clarification_service,
    valid_payload
):

    request = ProcurementRequest(
        **valid_payload
    )

    result = clarification_service.analyze(
        request
    )

    assert result["can_proceed"] is True

    assert result["questions"] == []


def test_merge_follow_up(
    clarification_service
):

    original = ProcurementRequest(
        product_name="office chairs",
        quantity=25
    )

    follow_up = ProcurementRequest(
        budget="200000",
        currency="INR",
        delivery_days=10,
        delivery_location="Hyderabad"
    )

    merged = (
        clarification_service.merge_requests(
            original,
            follow_up
        )
    )

    assert merged.is_complete()

    assert merged.quantity == 25

    assert merged.budget == Decimal("200000")

    assert original.budget is None


def test_conflicting_follow_up(
    clarification_service
):

    original = ProcurementRequest(
        quantity=25
    )

    follow_up = ProcurementRequest(
        quantity=50
    )

    with pytest.raises(ValueError):

        clarification_service.merge_requests(
            original,
            follow_up
        )


def test_merge_additional_requirements(
    clarification_service
):

    original = ProcurementRequest(
        additional_requirements=[
            "Installation required"
        ]
    )

    follow_up = ProcurementRequest(
        additional_requirements=[
            "Installation required",
            "On-site support"
        ]
    )

    merged = (
        clarification_service.merge_requests(
            original,
            follow_up
        )
    )

    assert merged.additional_requirements == [
        "Installation required",
        "On-site support"
    ]


# ==================================================
# SECTION 4: WORKFLOW ORCHESTRATION TESTS
# ==================================================


@pytest.fixture
def workflow(mock_client):

    instance = ProcurementWorkflow(
        db=Mock(),
        llm_client=mock_client
    )

    # Replace database evaluation with a mock.
    # No actual PostgreSQL queries are executed.

    instance.evaluation_service = Mock()

    return instance


@pytest.mark.parametrize(
    "status",
    [
        "CANDIDATES_FOUND",
        "NO_ELIGIBLE_QUOTATIONS",
        "NOT_FOUND",
        "CLARIFICATION_REQUIRED"
    ]
)
def test_workflow_status_propagation(
    workflow,
    mock_client,
    valid_payload,
    status
):

    mock_client.generate.return_value = (
        make_llm_response(valid_payload)
    )

    workflow.evaluation_service.evaluate_request.return_value = {
        "status": status,
        "human_approval_required": True,
        "purchase_authorized": False
    }

    result = workflow.process_request(
        "Purchase business laptops."
    )

    assert result["status"] == status

    assert result["purchase_authorized"] is False

    assert result["human_approval_required"] is True

    assert UUID(result["request_id"])

    assert result["total_latency_seconds"] >= 0

    workflow.evaluation_service.evaluate_request.assert_called_once()


def test_workflow_extraction_failure(
    workflow,
    mock_client
):

    mock_client.generate.side_effect = (
        LLMError("Simulated connection failure")
    )

    result = workflow.process_request(
        "Purchase laptops."
    )

    assert result["status"] == "EXTRACTION_FAILED"

    assert result["evaluation"] is None

    assert result["purchase_authorized"] is False

    workflow.evaluation_service.evaluate_request.assert_not_called()


def test_workflow_empty_input(
    workflow,
    mock_client
):

    with pytest.raises(ValueError):

        workflow.process_request("")

    mock_client.generate.assert_not_called()


def test_workflow_invalid_input_type(
    workflow,
    mock_client
):

    with pytest.raises(TypeError):

        workflow.process_request(123)

    mock_client.generate.assert_not_called()


def test_workflow_unique_request_ids(
    workflow,
    mock_client,
    valid_payload
):

    mock_client.generate.return_value = (
        make_llm_response(valid_payload)
    )

    workflow.evaluation_service.evaluate_request.return_value = {
        "status": "CANDIDATES_FOUND",
        "summary": {
            "total_quotations": 3
        }
    }

    first = workflow.process_request(
        "Purchase laptops."
    )

    second = workflow.process_request(
        "Purchase laptops."
    )

    assert (
        first["request_id"]
        != second["request_id"]
    )


def test_workflow_stage_tracking(
    workflow,
    mock_client,
    valid_payload
):

    mock_client.generate.return_value = (
        make_llm_response(valid_payload)
    )

    workflow.evaluation_service.evaluate_request.return_value = {
        "status": "CANDIDATES_FOUND",
        "summary": {
            "total_quotations": 3
        }
    }

    result = workflow.process_request(
        "Purchase laptops."
    )

    stages = [
        stage["stage"]
        for stage in result["stages"]
    ]

    assert stages == [
        "REQUEST_EXTRACTION",
        "REQUEST_COMPLETENESS",
        "PROCUREMENT_EVALUATION"
    ]

    assert all(
        stage["status"] == "COMPLETED"
        for stage in result["stages"]
    )


def test_workflow_input_length_limit(
    workflow,
    mock_client
):

    with pytest.raises(ValueError):

        workflow.process_request(
            "x" * 10001
        )

    mock_client.generate.assert_not_called()
