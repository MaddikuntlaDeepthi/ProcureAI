
"""
ProcureAI - Automated Project Initialization.

Run inside the backend Docker container:
    python -m scripts.initialize_project
"""

import subprocess
import sys
import time
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]

DATA_DIR = PROJECT_ROOT / "data" / "synthetic"
DOCUMENT_DIR = PROJECT_ROOT / "data" / "documents"

EXPECTED_DATASETS = (
    "suppliers.csv",
    "products.csv",
    "quotations.csv",
    "purchase_orders.csv",
    "goods_receipts.csv",
    "invoices.csv",
    "supplier_performance.csv",
)


def print_header(message):
    print("\n" + "=" * 65, flush=True)
    print(message, flush=True)
    print("=" * 65, flush=True)


def run_step(name, arguments):
    print_header(name)

    start = time.perf_counter()

    subprocess.run(
        [sys.executable, *arguments],
        cwd=PROJECT_ROOT,
        check=True,
    )

    elapsed = time.perf_counter() - start

    print(
        f"\n[PASS] {name} ({elapsed:.2f} seconds)",
        flush=True,
    )


def prepare_directories():
    directories = [
        "data/raw",
        "data/processed",
        "data/processed/rag",
        "data/synthetic",
        "data/logs",
        "data/documents/quotations",
        "data/documents/purchase_orders",
        "data/documents/invoices",
        "data/documents/goods_receipts",
        "data/documents/policies",
    ]

    for directory in directories:
        (PROJECT_ROOT / directory).mkdir(
            parents=True,
            exist_ok=True,
        )

    print("[PASS] Project directories prepared")


def prepare_datasets():
    existing = [
        filename
        for filename in EXPECTED_DATASETS
        if (DATA_DIR / filename).is_file()
    ]

    if len(existing) == len(EXPECTED_DATASETS):
        print(
            "[SKIP] Existing synthetic datasets preserved",
            flush=True,
        )
        return

    if existing or any(DATA_DIR.iterdir()):
        raise RuntimeError(
            "Partial dataset directory detected. "
            "Initialization stopped to prevent "
            "overwriting existing data."
        )

    run_step(
        "Generate synthetic datasets",
        ["-m", "scripts.generate_data"],
    )

    if not all(
        (DATA_DIR / filename).is_file()
        for filename in EXPECTED_DATASETS
    ):
        raise RuntimeError(
            "Expected datasets were not generated."
        )


def prepare_documents():
    existing_documents = list(
        DOCUMENT_DIR.rglob("*.pdf")
    )

    if existing_documents:
        print(
            f"[SKIP] Preserving "
            f"{len(existing_documents)} existing PDFs",
            flush=True,
        )
        return

    run_step(
        "Generate procurement documents",
        ["-m", "scripts.generate_documents"],
    )


def main():
    start = time.perf_counter()

    print_header(
        "PROCUREAI PROJECT INITIALIZATION"
    )

    print("Data type: Synthetic procurement data")
    print("Financial execution: Disabled")

    try:
        prepare_directories()

        prepare_datasets()

        run_step(
            "Validate dataset integrity",
            ["-m", "scripts.validate_data"],
        )

        run_step(
            "Validate business rules",
            ["-m", "scripts.validate_business_rules"],
        )

        run_step(
            "Apply database migrations",
            ["-m", "alembic", "upgrade", "head"],
        )

        run_step(
            "Import PostgreSQL records",
            ["-m", "scripts.import_data"],
        )

        prepare_documents()

        run_step(
            "Validate procurement documents",
            ["-m", "scripts.validate_documents"],
        )

        # Generate document chunks before vector indexing.
        run_step(
            "Ingest and chunk procurement documents",
            ["-m", "scripts.verify_document_chunking"],
        )

        chunks_path = (
            PROJECT_ROOT
            / "data"
            / "processed"
            / "rag"
            / "document_chunks.json"
        )

        if (
            not chunks_path.is_file()
            or chunks_path.stat().st_size == 0
        ):
            raise RuntimeError(
                "Document chunk generation failed."
            )

        run_step(
            "Index documents in Qdrant",
            ["-m", "scripts.index_documents"],
        )

        run_step(
            "Initialize LangGraph checkpoints",
            ["-m", "app.workflows.checkpoint_manager"],
        )

    except subprocess.CalledProcessError as error:
        print_header("INITIALIZATION FAILED")

        print(
            f"A subprocess failed with exit code "
            f"{error.returncode}."
        )

        print(
            "Review the failed step above before retrying."
        )

        return 1

    except Exception as error:
        print_header("INITIALIZATION FAILED")

        print(f"Error type: {type(error).__name__}")

        if isinstance(error, RuntimeError):
            print(str(error))

        return 1

    elapsed = time.perf_counter() - start

    print_header(
        "PROCUREAI INITIALIZATION COMPLETED"
    )

    print(f"Total execution time: {elapsed:.2f} seconds")

    print("\nApplication URLs:")
    print("Dashboard: http://localhost:8501")
    print("API documentation: http://localhost:8000/docs")
    print("Health check: http://localhost:8000/api/v1/health")

    print(
        "\nExisting source datasets and PDFs "
        "have been preserved when present."
    )

    return 0


if __name__ == "__main__":
    sys.exit(main())
