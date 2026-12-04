
import json

from pathlib import Path
from collections import Counter

from app.rag.document_loader import DocumentLoader
from app.rag.chunker import DocumentChunker


def main():

    print("=" * 65)
    print("PROCUREAI DOCUMENT INGESTION AND CHUNKING")
    print("=" * 65)

    loader = DocumentLoader()

    result = loader.load_all_documents()

    print(
        "Total documents:",
        result["total_documents"]
    )

    print(
        "Successfully loaded:",
        result["successful_documents"]
    )

    print(
        "Failed documents:",
        len(result["failed_documents"])
    )

    print(
        "Total pages:",
        result["total_pages"]
    )

    if result["failed_documents"]:

        print(result["failed_documents"])

        raise RuntimeError(
            "Document ingestion failed"
        )

    if not result["pages"]:

        raise RuntimeError(
            "No document pages loaded"
        )

    chunker = DocumentChunker(
        chunk_size=200,
        chunk_overlap=40
    )

    chunks = chunker.chunk_documents(
        result["pages"]
    )

    if not chunks:

        raise RuntimeError(
            "No chunks generated"
        )

    print("\nCHUNKING RESULTS")

    print("Total chunks:", len(chunks))

    print(
        "Minimum tokens:",
        min(c.token_count for c in chunks)
    )

    print(
        "Maximum tokens:",
        max(c.token_count for c in chunks)
    )

    print(
        "Average tokens:",
        round(
            sum(c.token_count for c in chunks)
            / len(chunks),
            2
        )
    )

    print("\nCATEGORY-WISE CHUNKS")

    categories = Counter(
        c.category for c in chunks
    )

    for category, count in sorted(
        categories.items()
    ):

        print(f"{category}: {count}")

    chunk_ids = [
        c.chunk_id for c in chunks
    ]

    assert len(chunk_ids) == len(set(chunk_ids)), (
        "Duplicate chunk IDs"
    )

    assert all(
        0 < c.token_count <= 200
        for c in chunks
    ), "Invalid chunk size"

    assert all(
        c.text.strip()
        for c in chunks
    ), "Empty chunk detected"

    assert all(
        c.page_number >= 1
        for c in chunks
    ), "Invalid page number"

    assert all(
        len(
            chunker.tokenizer.encode(
                c.text,
                add_special_tokens=True
            )
        ) <= 256
        for c in chunks
    ), "Embedding token limit exceeded"

    output_directory = Path(
        "data/processed/rag"
    )

    output_directory.mkdir(
        parents=True,
        exist_ok=True
    )

    output_path = (
        output_directory / "document_chunks.json"
    )

    output_path.write_text(
        json.dumps(
            [c.to_dict() for c in chunks],
            indent=2,
            ensure_ascii=False
        ),
        encoding="utf-8"
    )

    print("\nSAMPLE CHUNK")

    sample = next(
        (
            c for c in chunks
            if c.category == "policies"
        ),
        chunks[0]
    )

    print(
        json.dumps(
            sample.to_dict(),
            indent=2,
            ensure_ascii=False
        )
    )

    print("\nAll chunk validation checks passed")

    print("Output file:", output_path)


if __name__ == "__main__":

    main()
