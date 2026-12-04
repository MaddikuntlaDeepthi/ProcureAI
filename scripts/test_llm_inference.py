
import os
import time

from groq import Groq


def main():

    print("=" * 65)
    print("PROCUREAI - FIRST LLM INFERENCE")
    print("=" * 65)

    api_key = os.environ["GROQ_API_KEY"]
    model = os.environ["GROQ_MODEL"]

    print(f"Selected model: {model}")

    messages = [
        {
            "role": "system",
            "content": (
                "You are an enterprise procurement assistant. "
                "Provide accurate, concise and professional "
                "responses. Do not invent information."
            )
        },
        {
            "role": "user",
            "content": (
                "Explain three-way invoice matching "
                "in procurement in three sentences."
            )
        }
    ]

    with Groq(
        api_key=api_key,
        timeout=float(os.getenv("GROQ_TIMEOUT", "30")),
        max_retries=int(os.getenv("GROQ_MAX_RETRIES", "2"))
    ) as client:

        start_time = time.perf_counter()

        response = client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=0.2,
            max_completion_tokens=1024
        )

        latency = time.perf_counter() - start_time

    answer = response.choices[0].message.content

    print("\nLLM RESPONSE")
    print("-" * 65)
    print(answer)

    print("\nINFERENCE METRICS")
    print("-" * 65)

    print(f"Model: {response.model}")
    print(f"Latency: {latency:.2f} seconds")
    print(
        "Finish reason:",
        response.choices[0].finish_reason
    )

    if response.usage:
        print(
            "Input tokens:",
            response.usage.prompt_tokens
        )
        print(
            "Output tokens:",
            response.usage.completion_tokens
        )
        print(
            "Total tokens:",
            response.usage.total_tokens
        )

    if not answer or not answer.strip():
        raise RuntimeError("Model returned an empty response")

    print("\nLLM INFERENCE COMPLETED SUCCESSFULLY")


if __name__ == "__main__":
    main()
