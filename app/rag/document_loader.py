
from pathlib import Path
from dataclasses import dataclass, asdict
import hashlib
import re

import pymupdf as fitz


@dataclass(frozen=True)
class DocumentPage:

    document_id: str
    category: str
    filename: str
    source: str
    page_number: int
    text: str
    content_hash: str

    def to_dict(self):

        return asdict(self)


class DocumentLoader:

    VERSION = "1.0.0"

    DOCUMENT_CATEGORIES = {
        "policies",
        "quotations",
        "purchase_orders",
        "goods_receipts",
        "invoices"
    }

    def __init__(
        self,
        root_directory="data/documents"
    ):

        self.root_directory = Path(
            root_directory
        )

    @staticmethod
    def clean_text(text):

        text = text.replace("\x00", "")

        text = re.sub(
            r"\s+",
            " ",
            text
        )

        return text.strip()

    def load_document(self, file_path):

        file_path = Path(file_path)

        relative_path = file_path.relative_to(
            self.root_directory
        )

        category = relative_path.parts[0]

        if category not in self.DOCUMENT_CATEGORIES:

            raise ValueError(
                "Unsupported document category"
            )

        pages = []

        with fitz.open(file_path) as document:

            for index, page in enumerate(document):

                text = self.clean_text(
                    page.get_text(sort=True)
                )

                if not text:

                    continue

                content_hash = hashlib.sha256(
                    text.encode("utf-8")
                ).hexdigest()

                pages.append(
                    DocumentPage(
                        document_id=file_path.stem,
                        category=category,
                        filename=file_path.name,
                        source=relative_path.as_posix(),
                        page_number=index + 1,
                        text=text,
                        content_hash=content_hash
                    )
                )

        return pages

    def load_all_documents(self):

        if not self.root_directory.is_dir():

            raise FileNotFoundError(
                "Document directory not found"
            )

        pages = []
        failed_documents = []
        successful_documents = 0

        files = sorted(
            self.root_directory.rglob("*.pdf")
        )

        for file_path in files:

            try:

                document_pages = self.load_document(
                    file_path
                )

                if not document_pages:

                    raise ValueError(
                        "No extractable text"
                    )

                pages.extend(document_pages)

                successful_documents += 1

            except Exception as exc:

                failed_documents.append({
                    "filename": file_path.name,
                    "error_type": type(exc).__name__
                })

        return {
            "pages": pages,
            "total_documents": len(files),
            "successful_documents": successful_documents,
            "failed_documents": failed_documents,
            "total_pages": len(pages)
        }
