
from dataclasses import dataclass, asdict
from uuid import uuid5, NAMESPACE_URL

from transformers import AutoTokenizer

from app.rag.document_loader import DocumentPage


@dataclass(frozen=True)
class DocumentChunk:

    chunk_id: str
    document_id: str
    category: str
    filename: str
    source: str
    page_number: int
    chunk_index: int
    text: str
    token_count: int
    content_hash: str

    def to_dict(self):

        return asdict(self)


class DocumentChunker:

    VERSION = "1.0.0"

    def __init__(
        self,
        model_name="sentence-transformers/all-MiniLM-L6-v2",
        chunk_size=200,
        chunk_overlap=40
    ):

        if not 0 < chunk_size <= 240:

            raise ValueError(
                "Invalid chunk size"
            )

        if not 0 <= chunk_overlap < chunk_size:

            raise ValueError(
                "Invalid chunk overlap"
            )

        self.chunk_size = chunk_size

        self.chunk_overlap = chunk_overlap

        self.tokenizer = AutoTokenizer.from_pretrained(
            model_name
        )

    def chunk_page(self, page: DocumentPage):

        encoded = self.tokenizer(
            page.text,
            add_special_tokens=False,
            return_offsets_mapping=True,
            truncation=False,
            verbose=False
        )

        offsets = encoded["offset_mapping"]

        chunks = []

        start = 0

        chunk_index = 0

        while start < len(offsets):

            end = min(
                start + self.chunk_size,
                len(offsets)
            )

            char_start = offsets[start][0]

            char_end = offsets[end - 1][1]

            chunk_text = page.text[
                char_start:char_end
            ].strip()

            identifier = (
                f"{self.VERSION}:"
                f"{self.chunk_size}:"
                f"{self.chunk_overlap}:"
                f"{page.source}:"
                f"{page.page_number}:"
                f"{page.content_hash}:"
                f"{chunk_index}"
            )

            chunk_id = str(
                uuid5(
                    NAMESPACE_URL,
                    identifier
                )
            )

            if chunk_text:

                chunks.append(
                    DocumentChunk(
                        chunk_id=chunk_id,
                        document_id=page.document_id,
                        category=page.category,
                        filename=page.filename,
                        source=page.source,
                        page_number=page.page_number,
                        chunk_index=chunk_index,
                        text=chunk_text,
                        token_count=end - start,
                        content_hash=page.content_hash
                    )
                )

            if end == len(offsets):

                break

            start = end - self.chunk_overlap

            chunk_index += 1

        return chunks

    def chunk_documents(self, pages):

        chunks = []

        for page in pages:

            chunks.extend(
                self.chunk_page(page)
            )

        return chunks
