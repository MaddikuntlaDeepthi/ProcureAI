
"""
Automated privacy tests for ProcureAI multi-tool calling.

All LLM responses and tool executions are mocked.
No external API calls or database writes are required.
"""

import json

import pytest

from app.llm.tool_client import ToolCallingError

from test_multi_tool_client import (
    agent,
    make_tool_call,
    make_completion,
    configure_responses,
    assert_safety_flags
)


# =====================================================
# 1. SENSITIVE ARGUMENT PROTECTION
# =====================================================

@pytest.mark.parametrize(
    "arguments",
    [
        {"name": "gsk_synthetic_test_key_123456"},
        {"password": "SyntheticPassword123"},
        {"api_key": "SyntheticKey123"},
        {"name": "privacy-test@example.com"},
        {
            "filters": {
                "access_token": "SyntheticToken123"
            }
        },
        {
            "items": [
                {"secret": "SyntheticSecret123"}
            ]
        }
    ],
    ids=[
        "api-key-pattern",
        "password-field",
        "api-key-field",
        "email-address",
        "nested-access-token",
        "nested-secret-list"
    ]
)
def test_sensitive_arguments_blocked(agent, arguments):

    configure_responses(
        agent,
        [
            make_completion(
                tool_calls=[
                    make_tool_call(
                        arguments=arguments
                    )
                ]
            )
        ]
    )

    with pytest.raises(
        ToolCallingError,
        match="Tool batch rejected by privacy validation"
    ):
        agent.process_request("Search products")

    agent.registry.execute.assert_not_called()

    assert (
        agent.client.chat.completions.create.call_count
        == 1
    )


# =====================================================
# 2. MALFORMED ARGUMENT PROTECTION
# =====================================================

@pytest.mark.parametrize(
    "arguments",
    [
        '{"name":',
        '["business laptop"]',
        'null',
        '{"name":"laptop","name":"desktop"}',
        '{"price":NaN}'
    ],
    ids=[
        "invalid-json",
        "json-array",
        "null-value",
        "duplicate-json-keys",
        "non-finite-number"
    ]
)
def test_malformed_arguments_blocked(agent, arguments):

    configure_responses(
        agent,
        [
            make_completion(
                tool_calls=[
                    make_tool_call(
                        arguments=arguments
                    )
                ]
            )
        ]
    )

    with pytest.raises(
        ToolCallingError,
        match="Tool batch rejected by privacy validation"
    ):
        agent.process_request("Search products")

    agent.registry.execute.assert_not_called()

    assert (
        agent.client.chat.completions.create.call_count
        == 1
    )


# =====================================================
# 3. INTERMEDIATE ASSISTANT CONTENT PROTECTION
# =====================================================

def test_sensitive_assistant_content_not_replayed(agent):

    secret = "gsk_synthetic_private_key_123456"

    configure_responses(
        agent,
        [
            make_completion(
                content=f"Internal credential: {secret}",
                tool_calls=[
                    make_tool_call()
                ]
            ),
            make_completion(
                content="Product search completed."
            )
        ]
    )

    result = agent.process_request(
        "Find business laptops"
    )

    assert result["status"] == "COMPLETED"

    calls = (
        agent.client.chat.completions.create
        .call_args_list
    )

    assert len(calls) == 2

    second_request = calls[1].kwargs["messages"]

    assert secret not in json.dumps(second_request)

    assistant_messages = [
        message
        for message in second_request
        if message["role"] == "assistant"
    ]

    assert len(assistant_messages) == 1

    assert assistant_messages[0]["content"] is None

    assert secret not in json.dumps(result)

    assert_safety_flags(result)


# =====================================================
# 4. SAFE TOOL ARGUMENT PRESERVATION
# =====================================================

def test_safe_tool_arguments_preserved(agent):

    arguments = {
        "name": "business laptop"
    }

    configure_responses(
        agent,
        [
            make_completion(
                tool_calls=[
                    make_tool_call(
                        arguments=arguments
                    )
                ]
            ),
            make_completion(
                content="Product search completed."
            )
        ]
    )

    result = agent.process_request(
        "Find business laptops"
    )

    assert result["status"] == "COMPLETED"

    agent.registry.execute.assert_called_once()

    executed_arguments = (
        agent.registry.execute.call_args
        .kwargs["arguments"]
    )

    assert json.loads(executed_arguments) == arguments

    recorded_arguments = (
        result["tool_executions"][0]["arguments"]
    )

    assert json.loads(recorded_arguments) == arguments

    assert_safety_flags(result)


# =====================================================
# 5. FINANCIAL VALUE PRESERVATION
# =====================================================

def test_financial_values_preserved(agent):

    arguments = {
        "quantity": 100,
        "unit_price": "45000.00"
    }

    configure_responses(
        agent,
        [
            make_completion(
                tool_calls=[
                    make_tool_call(
                        name="calculate_procurement_cost",
                        arguments=arguments
                    )
                ]
            ),
            make_completion(
                content="Estimated total is INR 5310000."
            )
        ]
    )

    result = agent.process_request(
        "Calculate procurement cost for 100 units"
    )

    assert result["status"] == "COMPLETED"

    executed_arguments = (
        agent.registry.execute.call_args
        .kwargs["arguments"]
    )

    assert json.loads(executed_arguments) == arguments

    execution = result["tool_executions"][0]

    assert json.loads(
        execution["arguments"]
    ) == arguments

    assert execution["result"]["data"][
        "total_amount"
    ] == "5310000.00"

    assert_safety_flags(result)


# =====================================================
# 6. ATOMIC PRIVACY VALIDATION
# =====================================================

def test_unsafe_batch_blocks_all_tools(agent):

    configure_responses(
        agent,
        [
            make_completion(
                tool_calls=[
                    make_tool_call(
                        call_id="call_001",
                        arguments={
                            "name": "business laptop"
                        }
                    ),
                    make_tool_call(
                        call_id="call_002",
                        arguments={
                            "password": "SyntheticSecret123"
                        }
                    )
                ]
            )
        ]
    )

    with pytest.raises(
        ToolCallingError,
        match="Tool batch rejected by privacy validation"
    ):
        agent.process_request(
            "Search multiple products"
        )

    agent.registry.execute.assert_not_called()

    assert (
        agent.client.chat.completions.create.call_count
        == 1
    )


# =====================================================
# 7. SENSITIVE TOOL METADATA PROTECTION
# =====================================================

@pytest.mark.parametrize(
    "name,call_id",
    [
        (
            "gsk_synthetic_private_key_123456",
            "call_001"
        ),
        (
            "search_products",
            "gsk_synthetic_private_key_123456"
        )
    ],
    ids=[
        "sensitive-tool-name",
        "sensitive-call-id"
    ]
)
def test_sensitive_tool_metadata_blocked(
    agent,
    name,
    call_id
):

    configure_responses(
        agent,
        [
            make_completion(
                tool_calls=[
                    make_tool_call(
                        name=name,
                        call_id=call_id
                    )
                ]
            )
        ]
    )

    with pytest.raises(
        ToolCallingError,
        match="Tool batch rejected by privacy validation"
    ):
        agent.process_request("Search products")

    agent.registry.execute.assert_not_called()

    assert (
        agent.client.chat.completions.create.call_count
        == 1
    )
