
import argparse
import csv
import json
import time

from pathlib import Path
from datetime import datetime, timezone

from app.llm.client import LLMClient

from app.core.exceptions import ExtractionError

from app.services.request_extraction import (
    RequestExtractionService
)

from app.prompts.procurement_prompt import (
    PROMPT_VERSION
)

from evaluation.metrics import (
    evaluate_prediction,
    calculate_summary
)


BASE_DIR = Path(__file__).resolve().parents[1]

DATASET_PATH = (
    BASE_DIR
    / "evaluation"
    / "procurement_eval_dataset.json"
)

OUTPUT_DIR = (
    BASE_DIR
    / "data"
    / "processed"
    / "evaluation"
)


def load_dataset():

    with DATASET_PATH.open(
        "r",
        encoding="utf-8"
    ) as file:

        return json.load(file)


def save_results(results, summary):

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    run_id = datetime.now(
        timezone.utc
    ).strftime("%Y%m%d_%H%M%S_%f")

    report = {
        "run_id": run_id,
        "prompt_version": PROMPT_VERSION,
        "summary": summary,
        "results": results
    }

    json_path = (
        OUTPUT_DIR
        / f"evaluation_{run_id}.json"
    )

    csv_path = (
        OUTPUT_DIR
        / f"evaluation_{run_id}.csv"
    )

    with json_path.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            report,
            file,
            indent=4,
            ensure_ascii=False,
            default=str
        )

    columns = [
        "id",
        "category",
        "success",
        "field_accuracy",
        "exact_match",
        "latency_seconds",
        "total_tokens",
        "attempts",
        "error"
    ]

    with csv_path.open(
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=columns
        )

        writer.writeheader()

        for result in results:

            metrics = result.get("metrics", {})
            metadata = result.get("metadata", {})

            writer.writerow({
                "id": result["id"],
                "category": result["category"],
                "success": result["success"],
                "field_accuracy": metrics.get(
                    "field_accuracy"
                ),
                "exact_match": metrics.get(
                    "exact_match"
                ),
                "latency_seconds": metadata.get(
                    "latency_seconds"
                ),
                "total_tokens": metadata.get(
                    "total_tokens"
                ),
                "attempts": metadata.get(
                    "attempts"
                ),
                "error": result.get("error", "")
            })

    print("\nJSON report:", json_path)
    print("CSV report:", csv_path)


def run_evaluation(limit=None, delay=15):

    dataset = load_dataset()

    if limit is not None:
        dataset = dataset[:limit]

    results = []

    print("=" * 65)
    print("PROCUREAI - LLM EXTRACTION EVALUATION")
    print("=" * 65)

    print("Evaluation cases:", len(dataset))
    print("Prompt version:", PROMPT_VERSION)
    print("Delay between cases:", delay, "seconds")

    with LLMClient() as llm:

        service = RequestExtractionService(llm)

        print("Configured model:", llm.model)

        for index, case in enumerate(
            dataset,
            start=1
        ):

            print(
                f"\n[{index}/{len(dataset)}] "
                f"{case['id']} | "
                f"{case['category']}"
            )

            try:

                extraction = service.extract(
                    case["input"]
                )

                metrics = evaluate_prediction(
                    case,
                    extraction.request
                )

                metadata = extraction.to_dict()[
                    "metadata"
                ]

                result = {
                    "id": case["id"],
                    "category": case["category"],
                    "input": case["input"],
                    "expected": case["expected"],
                    "predicted": (
                        extraction.request.model_dump(
                            mode="json"
                        )
                    ),
                    "success": True,
                    "metrics": metrics,
                    "metadata": metadata
                }

                print(
                    "Field accuracy:",
                    f"{metrics['field_accuracy']:.2%}"
                )

                print(
                    "Exact match:",
                    metrics["exact_match"]
                )

                print(
                    "Latency:",
                    metadata["latency_seconds"]
                )

                print(
                    "Tokens:",
                    metadata["total_tokens"]
                )

                for field, comparison in (
                    metrics["field_results"].items()
                ):

                    if not comparison["correct"]:

                        print(
                            f"Mismatch: {field} | "
                            f"Expected: "
                            f"{comparison['expected']} | "
                            f"Predicted: "
                            f"{comparison['predicted']}"
                        )

            except ExtractionError as exc:

                result = {
                    "id": case["id"],
                    "category": case["category"],
                    "success": False,
                    "error": type(exc).__name__
                }

                print(
                    "Extraction failed:",
                    type(exc).__name__
                )

            results.append(result)

            if index < len(dataset):
                time.sleep(delay)

    summary = calculate_summary(results)

    print("\n" + "=" * 65)
    print("EVALUATION SUMMARY")
    print("=" * 65)

    print(
        json.dumps(
            summary,
            indent=4
        )
    )

    save_results(results, summary)


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--limit",
        type=int,
        default=None
    )

    parser.add_argument(
        "--delay",
        type=float,
        default=15
    )

    args = parser.parse_args()

    if args.limit is not None and args.limit <= 0:
        parser.error("--limit must be positive")

    if args.delay < 0:
        parser.error("--delay cannot be negative")

    run_evaluation(
        limit=args.limit,
        delay=args.delay
    )
