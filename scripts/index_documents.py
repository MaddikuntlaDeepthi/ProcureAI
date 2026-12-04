
import json
import time

from pathlib import Path

from app.rag.embeddings import EmbeddingService
from app.rag.vector_store import VectorStore


CHUNKS_PATH = Path(
    "data/processed/rag/document_chunks.json"
)


def main():

    start = time.perf_counter()

    print("=" * 65)
    print("PROCUREAI VECTOR INDEXING PIPELINE")
    print("=" * 65)

    if not CHUNKS_PATH.exists():

        raise FileNotFoundError(
            "Document chunks file not found"
        )

    chunks = json.loads(
        CHUNKS_PATH.read_text(
            encoding="utf-8"
        )
    )

    if not chunks:

        raise ValueError(
            "No chunks available for indexing"
        )

    chunk_ids = [
        chunk["chunk_id"]
        for chunk in chunks
    ]

    if len(chunk_ids) != len(set(chunk_ids)):

        raise ValueError(
            "Duplicate chunk IDs detected"
        )

    print("Loaded chunks:", len(chunks))

    print("\nLoading embedding model...")

    embedding_service = EmbeddingService()

    print(
        "Model:",
        embedding_service.model_name
    )

    print(
        "Device:",
        embedding_service.device
    )

    texts = [
        chunk["text"]
        for chunk in chunks
    ]

    print("\nGenerating embeddings...")

    embeddings = (
        embedding_service.embed_documents(texts)
    )

    print(
        "Embedding matrix shape:",
        embeddings.shape
    )

    with VectorStore() as vector_store:

        print("\nConnecting to Qdrant...")

        vector_store.ensure_collection()

        before_count = vector_store.count()

        print(
            "Points before indexing:",
            before_count
        )

        indexed = vector_store.upsert_chunks(
            chunks=chunks,
            embeddings=embeddings,
            model_name=embedding_service.model_name
        )

        after_count = vector_store.count()

        print(
            "Successfully upserted:",
            indexed
        )

        print(
            "Points after indexing:",
            after_count
        )

        if after_count != len(chunks):

            raise RuntimeError(
                "Collection count mismatch. "
                "Check for stale or unrelated points."
            )

        print("\nSEMANTIC SEARCH VERIFICATION")

        queries = [
            "Who approves procurement above five lakh rupees?",
            "What is the supplier eligibility policy?",
            "What happens when goods receipt is missing?"
        ]

        for query in queries:

            print("\nQuery:", query)

            vector = embedding_service.embed_query(
                query
            )

            results = vector_store.search(
                query_vector=vector,
                limit=3,
                category="policies"
            )

            if not results:

                raise RuntimeError(
                    "No search results returned"
                )

            for index, result in enumerate(
                results,
                start=1
            ):

                metadata = result["metadata"]

                print(
                    f'{index}. '
                    f'{metadata["filename"]} | '
                    f'Page {metadata["page_number"]} | '
                    f'Score: {result["score"]:.4f}'
                )

    elapsed = round(
        time.perf_counter() - start,
        4
    )

    print("\n" + "=" * 65)

    print("INDEXING COMPLETED SUCCESSFULLY")

    print("Total chunks:", len(chunks))

    print("Total indexed vectors:", after_count)

    print(
        "Vector dimensions:",
        embedding_service.VECTOR_SIZE
    )

    print(
        "Execution time:",
        elapsed,
        "seconds"
    )

    print("=" * 65)


if __name__ == "__main__":

    main()
