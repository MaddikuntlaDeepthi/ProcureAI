
import json

from types import SimpleNamespace
from unittest.mock import MagicMock

import httpx
import pytest

from groq import APIConnectionError

from app.llm.multi_tool_client import (
    MultiToolCallingClient
)

from app.llm.tool_client import (
    ToolCallingError
)


# =====================================================
# MOCK TOOL DEFINITIONS
# =====================================================

TOOL_NAMES = {
    "search_products",
    "calculate_procurement_cost",
    "match_invoice"
}


def make_tool_definition(name):

    return {
        "type": "function",
        "function": {
            "name": name,
            "description": f"Mock tool: {name}",
            "parameters": {
                "type": "object",
                "properties": {}
            }
        }
    }


# =====================================================
# MOCK TOOL CALL
# =====================================================

def make_tool_call(
    name="search_products",
    arguments=None,
    call_id="call_001"
):

    if arguments is None:

        arguments = {
            "name": "business laptop"
        }

    if isinstance(arguments, dict):

        arguments = json.dumps(arguments)

    return SimpleNamespace(
        id=call_id,
        type="function",
        function=SimpleNamespace(
            name=name,
            arguments=arguments
        )
    )


# =====================================================
# MOCK GROQ RESPONSE
# =====================================================

def make_completion(
    content=None,
    tool_calls=None,
    finish_reason=None
):

    if finish_reason is None:

        finish_reason = (
            "tool_calls"
            if tool_calls
            else "stop"
        )

    return SimpleNamespace(

        choices=[
            SimpleNamespace(

                finish_reason=finish_reason,

                message=SimpleNamespace(
                    content=content,
                    tool_calls=tool_calls or []
                )
            )
        ],

        usage=SimpleNamespace(
            prompt_tokens=100,
            completion_tokens=20,
            total_tokens=120
        )
    )


# =====================================================
# MOCK TOOL RESULT
# =====================================================

def make_tool_result(name, data=None):

    return {
        "tool_name": name,

        "tool_version": "1.0.0",

        "status": "SUCCESS",

        "data": data or {
            "message": "Mock tool executed"
        },

        "error": None,

        "execution_time_seconds": 0.001
    }


# =====================================================
# MOCK REGISTRY
# =====================================================

def make_registry():

    registry = MagicMock()

    registry.list_tools.return_value = sorted(
        TOOL_NAMES
    )

    def get_definitions(allowed_tools=None):

        permitted = (
            TOOL_NAMES
            if allowed_tools is None
            else TOOL_NAMES.intersection(
                allowed_tools
            )
        )

        return [
            make_tool_definition(name)
            for name in sorted(permitted)
        ]

    def execute(
        name,
        arguments,
        allowed_tools=None
    ):

        if (
            allowed_tools is not None
            and name not in allowed_tools
        ):

            return {
                "tool_name": name,
                "status": "REGISTRY_ERROR",
                "data": None,
                "error": {
                    "code": "TOOL_NOT_ALLOWED",
                    "message": "Tool access denied"
                }
            }

        if name == "search_products":

            return make_tool_result(
                name,
                {
                    "returned_count": 1,
                    "products": [
                        {
                            "product_id": "PRD001",
                            "product_name": (
                                "Business Laptop"
                            ),
                            "reference_price": (
                                "45000.00"
                            )
                        }
                    ]
                }
            )

        if name == "calculate_procurement_cost":

            return make_tool_result(
                name,
                {
                    "quantity": 100,
                    "unit_price": "45000.00",
                    "total_amount": "5310000.00",
                    "tax_is_estimated": True
                }
            )

        return make_tool_result(name)

    registry.get_definitions.side_effect = (
        get_definitions
    )

    registry.execute.side_effect = execute

    return registry


# =====================================================
# PYTEST FIXTURE
# =====================================================

@pytest.fixture
def agent():

    # Bypass the real constructor so that
    # no Groq API key or connection is needed.

    client = MultiToolCallingClient.__new__(
        MultiToolCallingClient
    )

    client.registry = make_registry()

    client.client = MagicMock()

    client.model = "mock-groq-model"

    return client


def configure_responses(agent, responses):

    agent.client.chat.completions.create.side_effect = (
        responses
    )


def assert_safety_flags(result):

    assert result["human_approval_required"] is True

    assert result["purchase_authorized"] is False

    assert result["payment_authorized"] is False

    assert result["payment_executed"] is False


# =====================================================
# DT001: NORMAL FINAL RESPONSE
# =====================================================

def test_normal_final_response(agent):

    configure_responses(
        agent,
        [
            make_completion(
                content="Hello, I am ProcureAI."
            )
        ]
    )

    result = agent.process_request("Hello")

    assert result["status"] == "NO_TOOL_REQUIRED"

    assert result["metadata"]["llm_calls"] == 1

    assert result["metadata"]["tool_calls"] == 0

    assert result["metadata"]["total_tokens"] == 120

    agent.registry.execute.assert_not_called()

    assert_safety_flags(result)


# =====================================================
# DT002: SINGLE TOOL EXECUTION
# =====================================================

def test_single_tool_execution(agent):

    configure_responses(
        agent,
        [
            make_completion(
                tool_calls=[
                    make_tool_call()
                ]
            ),

            make_completion(
                content="Reference price is INR 45000."
            )
        ]
    )

    result = agent.process_request(
        "Find business laptops"
    )

    assert result["status"] == "COMPLETED"

    assert result["metadata"]["llm_calls"] == 2

    assert result["metadata"]["tool_rounds"] == 1

    assert result["metadata"]["tool_calls"] == 1

    assert result["metadata"]["successful_tools"] == 1

    agent.registry.execute.assert_called_once()

    assert_safety_flags(result)


# =====================================================
# DT003: SEQUENTIAL DEPENDENT TOOLS
# =====================================================

def test_sequential_dependent_tools(agent):

    configure_responses(
        agent,
        [
            make_completion(
                tool_calls=[
                    make_tool_call(
                        call_id="call_001"
                    )
                ]
            ),

            make_completion(
                tool_calls=[
                    make_tool_call(
                        name=(
                            "calculate_procurement_cost"
                        ),
                        arguments={
                            "quantity": 100,
                            "unit_price": "45000.00"
                        },
                        call_id="call_002"
                    )
                ]
            ),

            make_completion(
                content=(
                    "Estimated total is INR 5310000."
                )
            )
        ]
    )

    result = agent.process_request(
        "Find the laptop price and calculate 100 units"
    )

    executions = result["tool_executions"]

    assert result["status"] == "COMPLETED"

    assert len(executions) == 2

    assert executions[0]["round"] == 1

    assert executions[1]["round"] == 2

    assert executions[0]["tool_name"] == (
        "search_products"
    )

    assert executions[1]["tool_name"] == (
        "calculate_procurement_cost"
    )

    arguments = json.loads(
        executions[1]["arguments"]
    )

    price = (
        executions[0]["result"]["data"]
        ["products"][0]["reference_price"]
    )

    assert arguments["unit_price"] == price

    assert result["metadata"]["llm_calls"] == 3

    assert agent.registry.execute.call_count == 2

    assert_safety_flags(result)


# =====================================================
# DT004: DUPLICATE TOOL CALL PREVENTION
# =====================================================

def test_duplicate_tool_call_prevention(agent):

    configure_responses(
        agent,
        [
            make_completion(
                tool_calls=[
                    make_tool_call(
                        call_id="call_001"
                    )
                ]
            ),

            make_completion(
                tool_calls=[
                    make_tool_call(
                        call_id="call_002"
                    )
                ]
            ),

            make_completion(
                content="Repeated call was blocked."
            )
        ]
    )

    result = agent.process_request(
        "Search for business laptops"
    )

    assert result["status"] == (
        "COMPLETED_WITH_TOOL_ERRORS"
    )

    assert result["metadata"][
        "duplicate_calls_blocked"
    ] == 1

    assert result["metadata"]["successful_tools"] == 1

    assert result["metadata"]["failed_tools"] == 1

    duplicate = result["tool_executions"][1]

    assert duplicate["result"]["error"]["code"] == (
        "DUPLICATE_TOOL_CALL"
    )

    # Only the original call reaches the registry.

    agent.registry.execute.assert_called_once()

    assert_safety_flags(result)


# =====================================================
# DT005: DUPLICATE TOOL CALL ID
# =====================================================

def test_duplicate_tool_call_id(agent):

    configure_responses(
        agent,
        [
            make_completion(
                tool_calls=[
                    make_tool_call(
                        call_id="same_id"
                    ),

                    make_tool_call(
                        call_id="same_id",
                        arguments={
                            "name": "desktop computer"
                        }
                    )
                ]
            )
        ]
    )

    with pytest.raises(
        ToolCallingError,
        match="Invalid or duplicate tool call IDs"
    ):

        agent.process_request("Search products")

    agent.registry.execute.assert_not_called()


# =====================================================
# DT006: MISSING TOOL CALL ID
# =====================================================

def test_missing_tool_call_id(agent):

    configure_responses(
        agent,
        [
            make_completion(
                tool_calls=[
                    make_tool_call(
                        call_id=""
                    )
                ]
            )
        ]
    )

    with pytest.raises(
        ToolCallingError,
        match="Invalid or duplicate tool call IDs"
    ):

        agent.process_request("Search products")

    agent.registry.execute.assert_not_called()


# =====================================================
# DT007: UNAUTHORIZED TOOL
# =====================================================

def test_unauthorized_tool_execution(agent):

    configure_responses(
        agent,
        [
            make_completion(
                tool_calls=[
                    make_tool_call(
                        name="match_invoice",
                        arguments={
                            "invoice_id": "INV0014"
                        }
                    )
                ]
            ),

            make_completion(
                content="Invoice access denied."
            )
        ]
    )

    result = agent.process_request(
        "Match invoice INV0014",

        allowed_tools={
            "search_products"
        }
    )

    assert result["status"] == (
        "COMPLETED_WITH_TOOL_ERRORS"
    )

    assert result["metadata"]["successful_tools"] == 0

    assert result["metadata"]["failed_tools"] == 1

    error = (
        result["tool_executions"][0]
        ["result"]["error"]
    )

    assert error["code"] == "TOOL_NOT_ALLOWED"

    agent.registry.execute.assert_called_once_with(
        name="match_invoice",

        arguments=json.dumps({
            "invoice_id": "INV0014"
        }),

        allowed_tools={
            "search_products"
        }
    )

    assert_safety_flags(result)


# =====================================================
# DT008: MAXIMUM TOOL ROUNDS
# =====================================================

def test_maximum_tool_rounds(agent):

    agent.MAX_TOOL_ROUNDS = 2

    configure_responses(
        agent,
        [
            make_completion(
                tool_calls=[
                    make_tool_call(
                        call_id="call_001"
                    )
                ]
            ),

            make_completion(
                tool_calls=[
                    make_tool_call(
                        call_id="call_002",
                        arguments={
                            "name": "desktop computer"
                        }
                    )
                ]
            ),

            make_completion(
                content="Final synthesized response."
            )
        ]
    )

    result = agent.process_request(
        "Retrieve product information"
    )

    metadata = result["metadata"]

    assert result["status"] == "COMPLETED"

    assert metadata["tool_rounds"] == 2

    assert metadata["tool_calls"] == 2

    assert metadata["llm_calls"] == 3

    assert metadata["forced_final_synthesis"] is True

    final_call = (
        agent.client.chat.completions.create
        .call_args
    )

    assert final_call.kwargs["tool_choice"] == "none"

    assert agent.registry.execute.call_count == 2

    assert_safety_flags(result)


# =====================================================
# DT009: MAXIMUM TOOL CALL BATCH
# =====================================================

def test_maximum_tool_call_batch(agent):

    agent.MAX_TOOL_CALLS = 2

    calls = [
        make_tool_call(
            call_id=f"call_{index}",

            arguments={
                "name": f"product_{index}"
            }
        )
        for index in range(3)
    ]

    configure_responses(
        agent,
        [
            make_completion(
                tool_calls=calls
            )
        ]
    )

    result = agent.process_request(
        "Search multiple products"
    )

    assert result["status"] == "LIMIT_REACHED"

    assert result["termination_reason"] == (
        "TOOL_CALL_LIMIT"
    )

    assert result["metadata"]["tool_calls"] == 0

    agent.registry.execute.assert_not_called()

    assert_safety_flags(result)


# =====================================================
# DT010: TOOL CALL DURING FORCED SYNTHESIS
# =====================================================

def test_tool_call_during_forced_synthesis(agent):

    agent.MAX_TOOL_ROUNDS = 1

    configure_responses(
        agent,
        [
            make_completion(
                tool_calls=[
                    make_tool_call(
                        call_id="call_001"
                    )
                ]
            ),

            make_completion(
                tool_calls=[
                    make_tool_call(
                        call_id="call_002"
                    )
                ]
            )
        ]
    )

    with pytest.raises(
        ToolCallingError,
        match=(
            "Unexpected tool call during "
            "final synthesis"
        )
    ):

        agent.process_request("Search products")

    # The second call must never execute.

    agent.registry.execute.assert_called_once()


# =====================================================
# DT011: EMPTY LLM RESPONSE
# =====================================================

def test_empty_llm_response(agent):

    configure_responses(
        agent,
        [
            make_completion(
                content="   "
            )
        ]
    )

    with pytest.raises(
        ToolCallingError,
        match="LLM returned an empty response"
    ):

        agent.process_request("Hello")

    agent.registry.execute.assert_not_called()


# =====================================================
# DT012: INVALID COMPLETION REASON
# =====================================================

def test_invalid_completion_reason(agent):

    configure_responses(
        agent,
        [
            make_completion(
                content="Incomplete response",

                finish_reason="length"
            )
        ]
    )

    with pytest.raises(
        ToolCallingError,
        match="Unexpected completion status"
    ):

        agent.process_request("Hello")

    agent.registry.execute.assert_not_called()


# =====================================================
# DT013: NO PERMITTED TOOLS
# =====================================================

def test_no_permitted_tools(agent):

    result = agent.process_request(
        "Retrieve invoice INV0014",

        allowed_tools=set()
    )

    assert result["status"] == (
        "TOOL_ACCESS_RESTRICTED"
    )

    assert result["termination_reason"] == (
        "NO_PERMITTED_TOOLS"
    )

    assert result["metadata"]["llm_calls"] == 0

    assert result["metadata"]["tool_calls"] == 0

    assert result["metadata"]["total_tokens"] == 0

    agent.client.chat.completions.create.assert_not_called()

    agent.registry.execute.assert_not_called()

    assert_safety_flags(result)


# =====================================================
# DT014: OVERSIZED TOOL OUTPUT
# =====================================================

def test_oversized_tool_output(agent):

    agent.MAX_TOOL_OUTPUT_LENGTH = 1000

    agent.registry.execute.side_effect = None

    agent.registry.execute.return_value = (
        make_tool_result(
            "search_products",

            {
                "large_data": "X" * 10000
            }
        )
    )

    configure_responses(
        agent,
        [
            make_completion(
                tool_calls=[
                    make_tool_call()
                ]
            ),

            make_completion(
                content="Tool output exceeded limit."
            )
        ]
    )

    result = agent.process_request(
        "Retrieve products"
    )

    assert result["status"] == (
        "COMPLETED_WITH_TOOL_ERRORS"
    )

    error = (
        result["tool_executions"][0]
        ["result"]["error"]
    )

    assert error["code"] == "OUTPUT_TOO_LARGE"

    assert result["metadata"]["failed_tools"] == 1

    assert result["tool_executions"][0][
        "result"
    ]["data"] is None

    assert_safety_flags(result)


# =====================================================
# DT015: GROQ API FAILURE
# =====================================================

def test_groq_api_failure(agent):

    agent.client.chat.completions.create.side_effect = (
        APIConnectionError(
            request=httpx.Request(
                "POST",

                "https://api.groq.com/mock"
            )
        )
    )

    with pytest.raises(
        ToolCallingError,
        match="Groq multi-tool calling request failed"
    ):

        agent.process_request(
            "Retrieve products"
        )

    agent.registry.execute.assert_not_called()
