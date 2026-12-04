
from decimal import Decimal
from collections import Counter

import pytest

from sqlalchemy import text, inspect

from app.database.connection import (
    SessionLocal,
    engine,
)

from app.database.repositories import (
    SupplierRepository,
    ProductRepository,
    QuotationRepository,
    PurchaseOrderRepository,
    GoodsReceiptRepository,
    InvoiceRepository,
    PerformanceRepository,
)

from app.services.database_invoice_matching import (
    DatabaseInvoiceMatchingService,
)


# Database session fixture

@pytest.fixture
def db():

    with SessionLocal() as session:

        # Prevent accidental database modifications
        session.execute(
            text("SET TRANSACTION READ ONLY")
        )

        yield session


# Database connectivity

def test_database_connection(db):

    result = db.execute(
        text("SELECT 1")
    ).scalar_one()

    assert result == 1


def test_database_tables():

    expected_tables = {
        "suppliers",
        "products",
        "quotations",
        "purchase_orders",
        "goods_receipts",
        "invoices",
        "supplier_performance",
        "alembic_version",
    }

    actual_tables = set(
        inspect(engine).get_table_names()
    )

    assert expected_tables.issubset(actual_tables)


# Supplier repository tests

def test_supplier_count(db):

    repository = SupplierRepository(db)

    assert repository.count() == 10


def test_supplier_lookup(db):

    repository = SupplierRepository(db)

    supplier = repository.get_by_id("SUP001")

    assert supplier is not None
    assert supplier.supplier_id == "SUP001"
    assert supplier.verified is True


def test_supplier_eligibility(db):

    repository = SupplierRepository(db)

    suppliers = repository.get_eligible_suppliers()

    assert len(suppliers) == 5

    assert all(
        supplier.verified
        and supplier.risk_level in ("Low", "Medium")
        for supplier in suppliers
    )


def test_supplier_missing_record(db):

    repository = SupplierRepository(db)

    assert repository.get_by_id("INVALID") is None


# Product repository tests

def test_product_count(db):

    repository = ProductRepository(db)

    assert repository.count() == 20


def test_product_search(db):

    repository = ProductRepository(db)

    products = repository.search(name="laptop")

    assert len(products) == 1

    assert products[0].product_id == "PRD001"

    assert products[0].product_name == "Business Laptop"


def test_product_price_filter(db):

    repository = ProductRepository(db)

    products = repository.search(
        category="IT",
        max_price=Decimal("50000")
    )

    assert len(products) == 9

    assert all(
        product.category == "IT"
        and product.reference_price <= Decimal("50000")
        for product in products
    )


# Quotation repository tests

def test_quotation_count(db):

    repository = QuotationRepository(db)

    assert repository.count() == 60


def test_quotation_relationships(db):

    repository = QuotationRepository(db)

    quotations = repository.get_by_product("PRD001")

    assert len(quotations) == 3

    for quotation in quotations:

        assert quotation.product.product_id == "PRD001"

        assert (
            quotation.supplier.supplier_id
            == quotation.supplier_id
        )


def test_quotation_cost_calculation(db):

    repository = QuotationRepository(db)

    quotation = repository.get_by_id("QT0002")

    result = repository.calculate_cost(
        quotation,
        quantity=100
    )

    assert Decimal(result["subtotal"]) == Decimal(
        "4324744.00"
    )

    assert Decimal(result["tax_amount"]) == Decimal(
        "778453.92"
    )

    assert Decimal(result["total_amount"]) == Decimal(
        "5103197.92"
    )


def test_no_eligible_laptop_quotations(db):

    repository = QuotationRepository(db)

    results = repository.get_eligible_quotations(
        product_id="PRD001",
        quantity=100,
        max_delivery_days=7
    )

    assert results == []


# Transaction repository tests

def test_purchase_order_count(db):

    repository = PurchaseOrderRepository(db)

    assert repository.count() == 50


def test_goods_receipt_count(db):

    repository = GoodsReceiptRepository(db)

    assert repository.count() == 18


def test_accepted_goods_quantity(db):

    repository = GoodsReceiptRepository(db)

    assert repository.get_accepted_quantity(
        "PO0002"
    ) == 71


def test_invoice_count(db):

    repository = InvoiceRepository(db)

    assert repository.count() == 39


def test_pending_invoices(db):

    repository = InvoiceRepository(db)

    invoices = repository.get_pending_invoices()

    assert len(invoices) == 39

    assert all(
        invoice.payment_status == "Pending"
        for invoice in invoices
    )


# Supplier performance tests

def test_supplier_performance_count(db):

    repository = PerformanceRepository(db)

    assert repository.count() == 100


def test_supplier_performance_summary(db):

    repository = PerformanceRepository(db)

    result = repository.get_summary("SUP001")

    assert result["months_analyzed"] == 10

    assert result["total_orders"] == 323

    assert Decimal(
        result["on_time_delivery_rate"]
    ) == Decimal("71.52")

    assert Decimal(
        result["quality_acceptance_rate"]
    ) == Decimal("90.18")


# Invoice matching service tests

def test_database_invoice_on_hold(db):

    service = DatabaseInvoiceMatchingService(db)

    result = service.match_single_invoice("INV0001")

    assert result["status"] == "ON_HOLD"

    assert (
        result["payment_recommendation"]
        == "WAIT_FOR_DELIVERY"
    )


def test_database_invoice_matched(db):

    service = DatabaseInvoiceMatchingService(db)

    result = service.match_single_invoice("INV0002")

    assert result["status"] == "MATCHED"

    assert (
        result["payment_recommendation"]
        == "READY_FOR_HUMAN_APPROVAL"
    )


def test_database_invoice_mismatch(db):

    service = DatabaseInvoiceMatchingService(db)

    result = service.match_single_invoice("INV0007")

    assert result["status"] == "MISMATCH"

    assert (
        result["payment_recommendation"]
        == "DO_NOT_PAY"
    )


def test_database_invoice_missing(db):

    service = DatabaseInvoiceMatchingService(db)

    with pytest.raises(LookupError):

        service.match_single_invoice("INVALID_ID")


def test_batch_invoice_matching(db):

    service = DatabaseInvoiceMatchingService(db)

    results = service.match_all_invoices()

    assert len(results) == 39

    counts = Counter(
        result["status"]
        for result in results
    )

    assert counts["MATCHED"] == 8
    assert counts["ON_HOLD"] == 20
    assert counts["MISMATCH"] == 11


def test_single_and_batch_equivalence(db):

    service = DatabaseInvoiceMatchingService(db)

    batch_results = service.match_all_invoices()

    for batch_result in batch_results:

        single_result = service.match_single_invoice(
            batch_result["invoice_id"]
        )

        assert single_result == batch_result


def test_matching_summary(db):

    service = DatabaseInvoiceMatchingService(db)

    results = service.match_all_invoices()

    summary = service.generate_summary(results)

    assert summary["total_invoices"] == 39
    assert summary["matched"] == 8
    assert summary["on_hold"] == 20
    assert summary["mismatch"] == 11
    assert summary["requires_attention"] == 31
    assert summary["matched_percentage"] == 20.51
    assert summary["attention_percentage"] == 79.49
