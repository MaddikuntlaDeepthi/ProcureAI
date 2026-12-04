
import os
import json

from decimal import Decimal, ROUND_HALF_UP

from groq import Groq

from pydantic import BaseModel, ConfigDict, Field


# ==========================================
# STEP 1: ARGUMENT VALIDATION
# ==========================================

class CostArguments(BaseModel):

    model_config = ConfigDict(extra="forbid")

    unit_price: Decimal = Field(
        gt=0,
        le=100000000,
        decimal_places=2,
        allow_inf_nan=False
    )

    quantity: int = Field(
        gt=0,
        le=1000000,
        strict=True
    )


# ==========================================
# STEP 2: DEFINE THE PYTHON FUNCTION
# ==========================================

def calculate_procurement_cost(
    unit_price: Decimal,
    quantity: int
):

    tax_rate = Decimal("0.18")

    subtotal = (
        unit_price * quantity
    ).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )

    tax_amount = (
        subtotal * tax_rate
    ).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )

    total_amount = subtotal + tax_amount

    return {
        "unit_price": str(unit_price),
        "quantity": quantity,
        "subtotal": str(subtotal),
        "tax_rate": str(tax_rate),
        "tax_amount": str(tax_amount),
        "total_amount": str(total_amount),
        "currency": "INR",
        "tax_is_estimated": True,
        "purchase_authorized": False
    }


# ==========================================
# STEP 3: DEFINE THE TOOL SCHEMA
# ==========================================

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "calculate_procurement_cost",

            "description": (
                "Calculate the estimated total "
                "procurement cost in INR using "
                "a simulated 18 percent tax rate."
            ),

            "parameters": {
                "type": "object",

                "properties": {
                    "unit_price": {
                        "type": "number",
                        "description": (
                            "Price of one unit in INR"
                        )
                    },

                    "quantity": {
                        "type": "integer",
                        "description": (
                            "Number of units required"
                        )
                    }
                },

                "required": [
                    "unit_price",
                    "quantity"
                ],

                "additionalProperties": False
            }
        }
    }
]


# ==========================================
# STEP 4: REGISTER ALLOWED FUNCTIONS
# ==========================================

AVAILABLE_FUNCTIONS = {
    "calculate_procurement_cost":
        calculate_procurement_cost
}


# ==========================================
# STEP 5: MAIN FUNCTION
# ==========================================

def main():

    client = Groq(
        api_key=os.environ["GROQ_API_KEY"],
        timeout=30,
        max_retries=2
    )

    model = os.getenv(
        "GROQ_MODEL",
        "openai/gpt-oss-20b"
    )

    messages = [
        {
            "role": "system",
            "content": (
                "You are ProcureAI, a procurement "
                "intelligence assistant. "
                "Use the available calculator tool "
                "for procurement cost calculations. "
                "Never invent tool results. "
                "Clearly state that the tax is "
                "simulated and the purchase is "
                "not authorized."
            )
        },
        {
            "role": "user",
            "content": (
                "Calculate the total procurement "
                "cost for 100 laptops, each costing "
                "INR 43247.44, including tax."
            )
        }
    ]

    print("=" * 65)
    print("PROCUREAI - FIRST TOOL CALLING DEMO")
    print("=" * 65)

    try:

        # FIRST LLM CALL

        response = client.chat.completions.create(
            model=model,
            messages=messages,
            tools=TOOLS,
            tool_choice="auto",
            temperature=0.1,
            max_completion_tokens=2048
        )

        assistant_message = (
            response.choices[0].message
        )

        tool_calls = assistant_message.tool_calls

        if not tool_calls:

            raise RuntimeError(
                "The model did not request a tool."
            )

        print("\nSTAGE 1: LLM TOOL SELECTION")

        print("Tool calls:", len(tool_calls))

        # Preserve the assistant's tool-call message.

        messages.append({
            "role": "assistant",
            "content": assistant_message.content,
            "tool_calls": [
                {
                    "id": call.id,
                    "type": "function",
                    "function": {
                        "name": call.function.name,
                        "arguments":
                            call.function.arguments
                    }
                }
                for call in tool_calls
            ]
        })

        # EXECUTE REQUESTED TOOLS

        for tool_call in tool_calls:

            function_name = (
                tool_call.function.name
            )

            print("\nSelected function:")
            print(function_name)

            print("\nRaw arguments:")
            print(tool_call.function.arguments)

            if function_name not in AVAILABLE_FUNCTIONS:

                raise ValueError(
                    "Unauthorized function requested"
                )

            # Validate untrusted LLM arguments.

            arguments = (
                CostArguments.model_validate_json(
                    tool_call.function.arguments
                )
            )

            function = AVAILABLE_FUNCTIONS[
                function_name
            ]

            print("\nSTAGE 2: PYTHON EXECUTION")

            function_result = function(
                **arguments.model_dump()
            )

            print(
                json.dumps(
                    function_result,
                    indent=4
                )
            )

            # Send actual tool result to the LLM.

            messages.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": json.dumps(
                    function_result
                )
            })

        # SECOND LLM CALL

        print("\nSTAGE 3: FINAL LLM RESPONSE")

        final_response = (
            client.chat.completions.create(
                model=model,
                messages=messages,
                tools=TOOLS,
                tool_choice="none",
                temperature=0.1,
                max_completion_tokens=2048
            )
        )

        final_message = (
            final_response.choices[0].message
        )

        if not final_message.content:

            raise RuntimeError(
                "Empty final LLM response"
            )

        print(final_message.content)

        print("\n" + "=" * 65)
        print("TOOL CALLING DEMO COMPLETED")
        print("=" * 65)

    finally:

        client.close()


if __name__ == "__main__":

    main()
