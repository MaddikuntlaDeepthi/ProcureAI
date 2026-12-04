
import json
import re

from pathlib import Path

from rank_bm25 import BM25Okapi


class BM25Search:

    VERSION = "1.0.0"

    def __init__(
        self,
        chunks_path="data/processed/rag/document_chunks.json"
    ):

        path = Path(chunks_path)

        self.chunks = json.loads(
            path.read_text(encoding="utf-8")
        )

        if not self.chunks:

            raise ValueError("No document chunks found")

        self.indexes = {}

        categories = {
            chunk["category"]
            for chunk in self.chunks
        }

        for category in categories:

            chunks = [
                chunk
                for chunk in self.chunks
                if chunk["category"] == category
            ]

            corpus = [
                self.tokenize(
                    chunk["text"] + " " +
                    chunk["filename"].replace("_", " ")
                )
                for chunk in chunks
            ]

            self.indexes[category] = (
                BM25Okapi(corpus),
                chunks
            )

    @staticmethod
    def tokenize(text):

        return re.findall(
            r"[a-z0-9]+",
            text.casefold()
        )

    def search(
        self,
        query,
        limit=10,
        category="policies"
    ):

        if not 1 <= limit <= 50:

            raise ValueError("Invalid search limit")

        if category not in self.indexes:

            raise ValueError("Invalid document category")

        tokens = self.tokenize(query)

        if not tokens:

            return []

        index, chunks = self.indexes[category]

        scores = index.get_scores(tokens)

        results = []

        for chunk, score in zip(chunks, scores):

            if score <= 0:

                continue

            results.append({
                "chunk_id": chunk["chunk_id"],
                "score": float(score),
                "metadata": chunk
            })

        results.sort(
            key=lambda item: (
                -item["score"],
                item["chunk_id"]
            )
        )

        return results[:limit]
