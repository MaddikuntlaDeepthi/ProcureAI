import pytest

from app.services.invoice_matching import match_invoice


# ==================================================
# TEST FIXTURES
# ==================================================

@pytest.fixture
def purchase_order():

    return {
        "po_id": "PO0001",
        "supplier_id": "SUP001",
        "product_id": "PRD001",
        "quantity": 10,
        "unit_price": "1000.00",
        "tax_rate": "0.18",
        "currency": "INR",
        "status": "Delivered"
    }


@pytest.fixture
def invoice():

    return {
        "invoice_id": "INV0001",
        "po_id": "PO0001",
        "supplier_id": "SUP001",
        "product_id": "PRD001",
        "quantity": 10,
        "unit_price": "1000.00",
        "subtotal": "10000.00",
        "tax_amount": "1800.00",
        "total_amount": "11800.00",
        "currency": "INR"
    }


@pytest.fixture
def goods_receipt():

    return {
        "grn_id": "GRN0001",
        "po_id": "PO0001",
        "supplier_id": "SUP001",
        "product_id": "PRD001",
        "received_quantity": 10,
        "quality_check": "Passed"
    }


# ==================================================
# TEST 1: PERFECT INVOICE MATCH
# ==================================================

def test_perfect_match(
    invoice,
    purchase_order,
    goods_receipt
):

    result = match_invoice(
        invoice,
        purchase_order,
        [goods_receipt]
    )

    assert result["status"] == "MATCHED"

    assert result["payment_recommendation"] == (
        "READY_FOR_HUMAN_APPROVAL"
    )

    assert result["mismatches"] == []

    assert result["hold_reasons"] == []


# ==================================================
# TEST 2: PRICE MISMATCH
# ==================================================

def test_price_mismatch(
    invoice,
    purchase_order,
    goods_receipt
):

    invoice["unit_price"] = "1100.00"

    invoice["subtotal"] = "11000.00"

    invoice["tax_amount"] = "1980.00"

    invoice["total_amount"] = "12980.00"

    result = match_invoice(
        invoice,
        purchase_order,
        [goods_receipt]
    )

    assert result["status"] == "MISMATCH"

    assert result["payment_recommendation"] == (
        "DO_NOT_PAY"
    )

    assert any(
        "Unit price mismatch" in reason
        for reason in result["mismatches"]
    )


# ==================================================
# TEST 3: EXCESS INVOICE QUANTITY
# ==================================================

def test_quantity_mismatch(
    invoice,
    purchase_order,
    goods_receipt
):

    invoice["quantity"] = 12

    invoice["subtotal"] = "12000.00"

    invoice["tax_amount"] = "2160.00"

    invoice["total_amount"] = "14160.00"

    result = match_invoice(
        invoice,
        purchase_order,
        [goods_receipt]
    )

    assert result["status"] == "MISMATCH"

    assert any(
        "Invoice quantity exceeds PO quantity" in reason
        for reason in result["mismatches"]
    )


# ==================================================
# TEST 4: MISSING GOODS RECEIPT
# ==================================================

def test_missing_goods_receipt(
    invoice,
    purchase_order
):

    result = match_invoice(
        invoice,
        purchase_order,
        []
    )

    assert result["status"] == "ON_HOLD"

    assert result["payment_recommendation"] == (
        "WAIT_FOR_DELIVERY"
    )

    assert (
        "Goods receipt not available"
        in result["hold_reasons"]
    )


# ==================================================
# TEST 5: PARTIAL DELIVERY
# ==================================================

def test_partial_delivery(
    invoice,
    purchase_order,
    goods_receipt
):

    goods_receipt["received_quantity"] = 7

    result = match_invoice(
        invoice,
        purchase_order,
        [goods_receipt]
    )

    assert result["status"] == "ON_HOLD"

    assert any(
        "Insufficient accepted goods" in reason
        for reason in result["hold_reasons"]
    )


# ==================================================
# TEST 6: QUALITY INSPECTION FAILURE
# ==================================================

def test_quality_failure(
    invoice,
    purchase_order,
    goods_receipt
):

    goods_receipt["quality_check"] = "Failed"

    result = match_invoice(
        invoice,
        purchase_order,
        [goods_receipt]
    )

    assert result["status"] == "MISMATCH"

    assert any(
        "Quality inspection failed" in reason
        for reason in result["mismatches"]
    )


# ==================================================
# TEST 7: MISSING PURCHASE ORDER
# ==================================================

def test_missing_purchase_order(invoice):

    result = match_invoice(
        invoice,
        None,
        []
    )

    assert result["status"] == "MISMATCH"

    assert (
        "Purchase order not found"
        in result["mismatches"]
    )


# ==================================================
# TEST 8: SUPPLIER MISMATCH
# ==================================================

def test_supplier_mismatch(
    invoice,
    purchase_order,
    goods_receipt
):

    invoice["supplier_id"] = "SUP999"

    result = match_invoice(
        invoice,
        purchase_order,
        [goods_receipt]
    )

    assert result["status"] == "MISMATCH"

    assert (
        "Supplier ID mismatch"
        in result["mismatches"]
    )


# ==================================================
# TEST 9: INCORRECT TAX CALCULATION
# ==================================================

def test_incorrect_tax(
    invoice,
    purchase_order,
    goods_receipt
):

    invoice["tax_amount"] = "2000.00"

    invoice["total_amount"] = "12000.00"

    result = match_invoice(
        invoice,
        purchase_order,
        [goods_receipt]
    )

    assert result["status"] == "MISMATCH"

    assert (
        "Incorrect invoice tax amount"
        in result["mismatches"]
    )


# ==================================================
# TEST 10: INCORRECT TOTAL AMOUNT
# ==================================================

def test_incorrect_total(
    invoice,
    purchase_order,
    goods_receipt
):

    invoice["total_amount"] = "15000.00"

    result = match_invoice(
        invoice,
        purchase_order,
        [goods_receipt]
    )

    assert result["status"] == "MISMATCH"

    assert (
        "Incorrect invoice total"
        in result["mismatches"]
    )


# ==================================================
# TEST 11: CURRENCY MISMATCH
# ==================================================

def test_currency_mismatch(
    invoice,
    purchase_order,
    goods_receipt
):

    invoice["currency"] = "USD"

    result = match_invoice(
        invoice,
        purchase_order,
        [goods_receipt]
    )

    assert result["status"] == "MISMATCH"

    assert (
        "Currency mismatch"
        in result["mismatches"]
    )


# ==================================================
# TEST 12: UNAPPROVED PURCHASE ORDER
# ==================================================

def test_unapproved_purchase_order(
    invoice,
    purchase_order,
    goods_receipt
):

    purchase_order["status"] = "Pending"

    result = match_invoice(
        invoice,
        purchase_order,
        [goods_receipt]
    )

    assert result["status"] == "MISMATCH"

    assert (
        "Purchase order is not approved"
        in result["mismatches"]
    )