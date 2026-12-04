
import re

from app.rag.embeddings import EmbeddingService
from app.rag.vector_store import VectorStore
from app.rag.bm25_search import BM25Search


class HybridSearch:

    VERSION = "1.0.0"

    RRF_K = 60

    CANDIDATE_LIMIT = 10

    IDENTIFIER_PATTERN = re.compile(
        r"\b(?:POL|INV|PO|QT|GRN|SUP|PRD)\d{3,10}\b",
        re.IGNORECASE
    )

    ALLOWED_CATEGORIES = {
        "policies",
        "quotations",
        "purchase_orders",
        "goods_receipts",
        "invoices"
    }

    def __init__(self):

        self.embedding_service = EmbeddingService()

        self.bm25 = BM25Search()

        self.vector_store = VectorStore()

        self.vector_store.ensure_collection()

    def reciprocal_rank_fusion(
        self,
        dense_results,
        sparse_results
    ):

        combined = {}

        rankings = [
            ("dense", dense_results),
            ("sparse", sparse_results)
        ]

        for source, results in rankings:

            for rank, result in enumerate(
                results,
                start=1
            ):

                chunk_id = result["chunk_id"]

                if chunk_id not in combined:

                    combined[chunk_id] = {
                        "chunk_id": chunk_id,
                        "metadata": result["metadata"],
                        "rrf_score": 0.0,
                        "dense_rank": None,
                        "sparse_rank": None,
                        "dense_score": None,
                        "sparse_score": None
                    }

                item = combined[chunk_id]

                item["rrf_score"] += (
                    1 / (self.RRF_K + rank)
                )

                item[f"{source}_rank"] = rank

                item[f"{source}_score"] = (
                    result["score"]
                )

        return list(combined.values())

    def rerank(self, query, results):

        query_ids = {
            value.upper()
            for value in
            self.IDENTIFIER_PATTERN.findall(query)
        }

        for result in results:

            metadata = result["metadata"]

            document_text = (
                metadata["text"] + " " +
                metadata["filename"] + " " +
                metadata["document_id"]
            )

            document_ids = {
                value.upper()
                for value in
                self.IDENTIFIER_PATTERN.findall(
                    document_text
                )
            }

            matched_ids = sorted(
                query_ids.intersection(document_ids)
            )

            result["matched_identifiers"] = matched_ids

            result["identifier_match_count"] = (
                len(matched_ids)
            )

        results.sort(
            key=lambda item: (
                -item["identifier_match_count"],
                -item["rrf_score"],
                item["chunk_id"]
            )
        )

        return results

    def search(
        self,
        query,
        limit=5,
        category="policies"
    ):

        if (
            not isinstance(query, str)
            or not query.strip()
        ):

            raise ValueError("Invalid query")

        if len(query) > 2000:

            raise ValueError("Query is too long")

        if category not in self.ALLOWED_CATEGORIES:

            raise ValueError("Unsupported category")

        if not 1 <= limit <= 10:

            raise ValueError("Invalid result limit")

        query = query.strip()

        query_vector = (
            self.embedding_service.embed_query(query)
        )

        dense_results = self.vector_store.search(
            query_vector=query_vector,
            limit=self.CANDIDATE_LIMIT,
            category=category
        )

        sparse_results = self.bm25.search(
            query=query,
            limit=self.CANDIDATE_LIMIT,
            category=category
        )

        fused_results = self.reciprocal_rank_fusion(
            dense_results,
            sparse_results
        )

        reranked_results = self.rerank(
            query,
            fused_results
        )

        return reranked_results[:limit]

    def close(self):

        self.vector_store.close()

    def __enter__(self):

        return self

    def __exit__(
        self,
        exc_type,
        exc_value,
        traceback
    ):

        self.close()
