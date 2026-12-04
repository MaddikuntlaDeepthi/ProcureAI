import json
import re
import pymupdf

from pathlib import Path
from collections import Counter


# ==================================================
# CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parents[2]

DOCUMENT_DIR = BASE_DIR / "data" / "documents"

OUTPUT_DIR = BASE_DIR / "data" / "processed"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# ==================================================
# DOCUMENT TYPE MAPPING
# ==================================================

DOCUMENT_TYPES = {

    "quotations": "supplier_quotation",

    "purchase_orders": "purchase_order",

    "invoices": "supplier_invoice",

    "goods_receipts": "goods_receipt",

    "policies": "procurement_policy"
}


# ==================================================
# TEXT PREPROCESSING
# ==================================================

def clean_text(text):

    # Normalize line endings
    text = text.replace("\r\n", "\n")

    text = text.replace("\r", "\n")

    # Remove unnecessary horizontal whitespace
    text = re.sub(r"[ \t]+", " ", text)

    # Remove excessive blank lines
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


# ==================================================
# SINGLE PDF EXTRACTION
# ==================================================

def extract_pdf(filepath):

    filepath = Path(filepath)

    if not filepath.exists():

        raise FileNotFoundError(
            f"PDF not found: {filepath}"
        )

    document_type = DOCUMENT_TYPES.get(

        filepath.parent.name,

        "unknown"
    )

    pages = []

    with pymupdf.open(str(filepath)) as document:

        page_count = len(document)

        for page_number, page in enumerate(
            document,
            start=1
        ):

            raw_text = page.get_text(
                "text",
                sort=True
            )

            cleaned_text = clean_text(
                raw_text
            )

            pages.append({

                "page_number": page_number,

                "text": cleaned_text,

                "character_count": len(
                    cleaned_text
                ),

                "word_count": len(
                    cleaned_text.split()
                ),

                "requires_ocr": not bool(
                    cleaned_text
                )
            })

    full_text = "\n\n".join(

        page["text"]

        for page in pages
    )

    result = {

        "document_id": filepath.stem,

        "filename": filepath.name,

        "document_type": document_type,

        "source": filepath.relative_to(
            BASE_DIR
        ).as_posix(),

        "page_count": page_count,

        "character_count": len(full_text),

        "word_count": len(full_text.split()),

        "requires_ocr": any(

            page["requires_ocr"]

            for page in pages
        ),

        "pages": pages,

        "full_text": full_text
    }

    return result


# ==================================================
# PROCESS ALL PDF DOCUMENTS
# ==================================================

def process_all_documents():

    if not DOCUMENT_DIR.exists():

        raise FileNotFoundError(
            "Document directory not found"
        )

    pdf_files = sorted(
        DOCUMENT_DIR.rglob("*.pdf")
    )

    if not pdf_files:

        raise ValueError(
            "No PDF documents found"
        )

    extracted_documents = []

    failed_documents = []

    print(f"PDF documents found: {len(pdf_files)}")

    print("-" * 60)

    for filepath in pdf_files:

        try:

            result = extract_pdf(filepath)

            extracted_documents.append(
                result
            )

            print(

                f"[SUCCESS] {filepath.name} | "

                f"Pages: {result['page_count']} | "

                f"Words: {result['word_count']}"
            )

        except Exception as error:

            failed_documents.append({

                "filename": filepath.name,

                "source": str(filepath),

                "error": str(error)
            })

            print(

                f"[FAILED] {filepath.name}: "

                f"{error}"
            )

    return extracted_documents, failed_documents


# ==================================================
# SAVE EXTRACTION RESULTS
# ==================================================

def save_results(documents, failed_documents):

    output_file = (

        OUTPUT_DIR

        / "extracted_documents.json"
    )

    with open(

        output_file,

        "w",

        encoding="utf-8"

    ) as file:

        json.dump(

            documents,

            file,

            indent=4,

            ensure_ascii=False
        )

    error_file = (

        OUTPUT_DIR

        / "document_extraction_errors.json"
    )

    with open(

        error_file,

        "w",

        encoding="utf-8"

    ) as file:

        json.dump(

            failed_documents,

            file,

            indent=4,

            ensure_ascii=False
        )

    print(f"\nExtracted documents: {output_file}")

    print(f"Extraction errors: {error_file}")


# ==================================================
# MAIN EXECUTION
# ==================================================

if __name__ == "__main__":

    print("=" * 60)

    print("PROCUREAI - DOCUMENT EXTRACTION ENGINE")

    print("=" * 60)

    documents, failed_documents = (
        process_all_documents()
    )

    document_counts = Counter(

        document["document_type"]

        for document in documents
    )

    total_pages = sum(

        document["page_count"]

        for document in documents
    )

    total_words = sum(

        document["word_count"]

        for document in documents
    )

    ocr_required = sum(

        document["requires_ocr"]

        for document in documents
    )

    print("\n" + "=" * 60)

    print("DOCUMENT EXTRACTION SUMMARY")

    print("=" * 60)

    print(f"Successful extractions: {len(documents)}")

    print(f"Failed extractions: {len(failed_documents)}")

    print(f"Total pages: {total_pages}")

    print(f"Total words: {total_words}")

    print(f"Documents requiring OCR: {ocr_required}")

    print("\nDOCUMENT TYPE SUMMARY")

    for document_type, count in sorted(
        document_counts.items()
    ):

        print(f"{document_type}: {count}")

    save_results(

        documents,

        failed_documents
    )

    if documents:

        print("\n" + "=" * 60)

        print("SAMPLE EXTRACTED TEXT")

        print("=" * 60)

        print(documents[0]["full_text"][:1500])

    if failed_documents:

        print("\nExtraction completed with errors.")

    else:

        print("\nDocument extraction completed successfully!")

    raise SystemExit(
        1 if failed_documents else 0
    )