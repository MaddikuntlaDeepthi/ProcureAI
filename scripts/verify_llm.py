
import os
from groq import Groq


def main():

    print("=" * 65)
    print("PROCUREAI LLM CONNECTIVITY VERIFICATION")
    print("=" * 65)

    api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        raise RuntimeError(
            "GROQ_API_KEY is not configured"
        )

    print("API key configured: Yes")

    with Groq(
        api_key=api_key,
        timeout=30.0,
        max_retries=0
    ) as client:

        models = client.models.list()

        print("\nGroq API connection: SUCCESS")

        print("\nAVAILABLE MODELS")
        print("-" * 65)

        for model in sorted(
            models.data,
            key=lambda item: item.id
        ):
            print(model.id)

        print("-" * 65)
        print("Total models:", len(models.data))

    print("\nLLM CONNECTIVITY VERIFICATION COMPLETED")


if __name__ == "__main__":
    main()
