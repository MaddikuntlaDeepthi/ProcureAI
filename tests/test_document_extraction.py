import pytest
import pymupdf

from app.services import document_extraction

from app.services.document_extraction import (
    clean_text,
    extract_pdf
)


# ==================================================
# TEST FIXTURE
# ==================================================

@pytest.fixture
def sample_pdf(tmp_path, monkeypatch):

    # Use a temporary directory during testing
    monkeypatch.setattr(
        document_extraction,
        "BASE_DIR",
        tmp_path
    )

    folder = tmp_path / "quotations"

    folder.mkdir()

    filepath = folder / "QT_TEST001.pdf"

    with pymupdf.open() as document:

        page = document.new_page()

        page.insert_text(
            (72, 72),
            "Supplier Quotation"
        )

        page.insert_text(
            (72, 100),
            "Quotation ID QT_TEST001"
        )

        page.insert_text(
            (72, 128),
            "Unit Price INR 45,000.00"
        )

        document.save(str(filepath))

    return filepath


# ==================================================
# TEST 1: WHITESPACE NORMALIZATION
# ==================================================

def test_whitespace_normalization():

    text = "Supplier     Quotation"

    result = clean_text(text)

    assert result == "Supplier Quotation"


# ==================================================
# TEST 2: LINE ENDING NORMALIZATION
# ==================================================

def test_line_ending_normalization():

    text = "Supplier\r\nQuotation\rPrice"

    result = clean_text(text)

    assert result == "Supplier\nQuotation\nPrice"


# ==================================================
# TEST 3: EMPTY TEXT
# ==================================================

def test_empty_text():

    assert clean_text("") == ""

    assert clean_text("   ") == ""


# ==================================================
# TEST 4: VALID PDF EXTRACTION
# ==================================================

def test_valid_pdf_extraction(sample_pdf):

    result = extract_pdf(sample_pdf)

    assert "Supplier Quotation" in result["full_text"]

    assert "QT_TEST001" in result["full_text"]

    assert "45,000.00" in result["full_text"]

    assert result["requires_ocr"] is False


# ==================================================
# TEST 5: DOCUMENT CLASSIFICATION
# ==================================================

def test_document_classification(sample_pdf):

    result = extract_pdf(sample_pdf)

    assert result["document_type"] == (
        "supplier_quotation"
    )

    assert result["document_id"] == "QT_TEST001"

    assert result["filename"] == "QT_TEST001.pdf"


# ==================================================
# TEST 6: PAGE METADATA
# ==================================================

def test_page_metadata(sample_pdf):

    result = extract_pdf(sample_pdf)

    assert result["page_count"] == 1

    assert len(result["pages"]) == 1

    page = result["pages"][0]

    assert page["page_number"] == 1

    assert page["word_count"] > 0

    assert page["character_count"] == len(
        page["text"]
    )

    assert result["source"] == (
        "quotations/QT_TEST001.pdf"
    )


# ==================================================
# TEST 7: MISSING PDF
# ==================================================

def test_missing_pdf(tmp_path):

    filepath = tmp_path / "missing.pdf"

    with pytest.raises(FileNotFoundError):

        extract_pdf(filepath)


# ==================================================
# TEST 8: BLANK PDF
# ==================================================

def test_blank_pdf(tmp_path, monkeypatch):

    monkeypatch.setattr(
        document_extraction,
        "BASE_DIR",
        tmp_path
    )

    filepath = tmp_path / "blank.pdf"

    with pymupdf.open() as document:

        document.new_page()

        document.save(str(filepath))

    result = extract_pdf(filepath)

    assert result["requires_ocr"] is True

    assert result["full_text"] == ""

    assert result["pages"][0]["requires_ocr"] is True


# ==================================================
# TEST 9: MULTIPLE PAGE EXTRACTION
# ==================================================

def test_multiple_pages(tmp_path, monkeypatch):

    monkeypatch.setattr(
        document_extraction,
        "BASE_DIR",
        tmp_path
    )

    filepath = tmp_path / "multiple_pages.pdf"

    with pymupdf.open() as document:

        page1 = document.new_page()

        page1.insert_text(
            (72, 72),
            "Purchase Order Details"
        )

        page2 = document.new_page()

        page2.insert_text(
            (72, 72),
            "Payment Terms and Conditions"
        )

        document.save(str(filepath))

    result = extract_pdf(filepath)

    assert result["page_count"] == 2

    assert len(result["pages"]) == 2

    assert result["pages"][0]["page_number"] == 1

    assert result["pages"][1]["page_number"] == 2

    assert "Purchase Order Details" in (
        result["full_text"]
    )

    assert "Payment Terms and Conditions" in (
        result["full_text"]
    )


# ==================================================
# TEST 10: CORRUPTED PDF
# ==================================================

def test_corrupted_pdf(tmp_path):

    filepath = tmp_path / "corrupted.pdf"

    filepath.write_bytes(
        b"This is not a valid PDF document."
    )

    with pytest.raises(pymupdf.FileDataError):

        extract_pdf(filepath)