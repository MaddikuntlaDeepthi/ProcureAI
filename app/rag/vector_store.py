
import os

from qdrant_client import QdrantClient
from qdrant_client import models


class VectorStore:

    VERSION = "1.0.0"

    VECTOR_SIZE = 384

    BATCH_SIZE = 32

    def __init__(self):

        self.url = os.getenv(
            "QDRANT_URL",
            "http://qdrant:6333"
        )

        self.collection_name = os.getenv(
            "QDRANT_COLLECTION",
            "procureai_documents"
        )

        self.client = QdrantClient(
            url=self.url,
            timeout=30
        )

    def ensure_collection(self):

        if self.client.collection_exists(
            self.collection_name
        ):

            info = self.client.get_collection(
                self.collection_name
            )

            config = info.config.params.vectors

            if (
                not isinstance(
                    config,
                    models.VectorParams
                )
                or config.size != self.VECTOR_SIZE
                or config.distance != models.Distance.COSINE
            ):

                raise ValueError(
                    "Existing collection has incompatible "
                    "vector configuration"
                )

            print("Existing collection verified")

            return

        self.client.create_collection(
            collection_name=self.collection_name,
            vectors_config=models.VectorParams(
                size=self.VECTOR_SIZE,
                distance=models.Distance.COSINE
            )
        )

        print("Qdrant collection created")

    def upsert_chunks(
        self,
        chunks,
        embeddings,
        model_name
    ):

        if len(chunks) != len(embeddings):

            raise ValueError(
                "Chunk and embedding count mismatch"
            )

        points = []

        for chunk, embedding in zip(
            chunks,
            embeddings
        ):

            if len(embedding) != self.VECTOR_SIZE:

                raise ValueError(
                    "Invalid vector dimensions"
                )

            payload = dict(chunk)

            payload["embedding_model"] = model_name

            payload["data_type"] = "synthetic"

            points.append(
                models.PointStruct(
                    id=chunk["chunk_id"],
                    vector=embedding.tolist(),
                    payload=payload
                )
            )

        for start in range(
            0,
            len(points),
            self.BATCH_SIZE
        ):

            batch = points[
                start:start + self.BATCH_SIZE
            ]

            self.client.upsert(
                collection_name=self.collection_name,
                points=batch,
                wait=True
            )

        return len(points)

    def count(self):

        result = self.client.count(
            collection_name=self.collection_name,
            exact=True
        )

        return result.count

    def search(
        self,
        query_vector,
        limit=5,
        category=None
    ):

        if not 1 <= limit <= 50:

            raise ValueError(
                "Invalid search limit"
            )

        if len(query_vector) != self.VECTOR_SIZE:

            raise ValueError(
                "Invalid query vector dimensions"
            )

        query_filter = None

        if category is not None:

            query_filter = models.Filter(
                must=[
                    models.FieldCondition(
                        key="category",
                        match=models.MatchValue(
                            value=category
                        )
                    )
                ]
            )

        response = self.client.query_points(
            collection_name=self.collection_name,
            query=query_vector,
            query_filter=query_filter,
            limit=limit,
            with_payload=True,
            with_vectors=False
        )

        return [
            {
                "chunk_id": str(point.id),
                "score": float(point.score),
                "metadata": point.payload
            }
            for point in response.points
        ]

    def close(self):

        self.client.close()

    def __enter__(self):

        return self

    def __exit__(
        self,
        exc_type,
        exc_value,
        traceback
    ):

        self.close()
