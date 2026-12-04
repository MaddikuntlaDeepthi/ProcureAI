
import os

import numpy as np

from sentence_transformers import SentenceTransformer


class EmbeddingService:

    VERSION = "1.0.0"

    VECTOR_SIZE = 384

    BATCH_SIZE = 16

    def __init__(self):

        self.model_name = os.getenv(
            "EMBEDDING_MODEL",
            "sentence-transformers/all-MiniLM-L6-v2"
        )

        self.device = os.getenv(
            "EMBEDDING_DEVICE",
            "cpu"
        )

        self.model = SentenceTransformer(
            self.model_name,
            device=self.device
        )

        dimension = (
            self.model.get_embedding_dimension()
        )

        if dimension != self.VECTOR_SIZE:

            raise ValueError(
                "Unexpected embedding dimension"
            )

    def embed_documents(self, texts):

        if not isinstance(texts, list) or not texts:

            raise ValueError(
                "A non-empty list of texts is required"
            )

        if any(
            not isinstance(text, str)
            or not text.strip()
            for text in texts
        ):

            raise ValueError(
                "Invalid document text"
            )

        embeddings = self.model.encode(
            texts,
            batch_size=self.BATCH_SIZE,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=True
        )

        expected_shape = (
            len(texts),
            self.VECTOR_SIZE
        )

        if embeddings.shape != expected_shape:

            raise ValueError(
                "Invalid embedding shape"
            )

        if not np.isfinite(embeddings).all():

            raise ValueError(
                "Non-finite embedding values"
            )

        return embeddings

    def embed_query(self, query):

        if not isinstance(query, str):

            raise TypeError(
                "Query must be a string"
            )

        if not query.strip():

            raise ValueError(
                "Query cannot be empty"
            )

        vector = self.model.encode(
            query.strip(),
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False
        )

        if vector.shape != (self.VECTOR_SIZE,):

            raise ValueError(
                "Invalid query embedding shape"
            )

        if not np.isfinite(vector).all():

            raise ValueError(
                "Invalid query embedding values"
            )

        return vector.tolist()
