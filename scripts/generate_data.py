import csv
import random
from pathlib import Path
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from faker import Faker


# ==================================================
# CONFIGURATION
# ==================================================

fake = Faker("en_IN")

Faker.seed(42)
random.seed(42)

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data" / "synthetic"

DATA_DIR.mkdir(parents=True, exist_ok=True)


# ==================================================
# REUSABLE FUNCTIONS
# ==================================================

def money(value):

    return Decimal(str(value)).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )


def save_csv(filename, records):

    if not records:
        print(f"No records generated: {filename}")
        return

    filepath = DATA_DIR / filename

    with open(
        filepath,
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=records[0].keys()
        )

        writer.writeheader()
        writer.writerows(records)

    print(f"Generated {len(records)} records: {filename}")


# ==================================================
# 1. SUPPLIER DATA GENERATION
# ==================================================

def generate_suppliers(n=10):

    suppliers = []

    cities = [
        "Hyderabad",
        "Bengaluru",
        "Chennai",
        "Mumbai",
        "Pune",
        "Delhi"
    ]

    for i in range(1, n + 1):

        quality_score = random.randint(70, 100)
        delivery_score = random.randint(70, 100)

        if quality_score >= 90:
            risk_level = "Low"

        elif quality_score >= 80:
            risk_level = "Medium"

        else:
            risk_level = "High"

        suppliers.append({

            "supplier_id": f"SUP{i:03d}",

            "supplier_name": fake.company(),

            "city": random.choice(cities),

            "email": f"supplier{i}@example.com",

            "quality_score": quality_score,

            "delivery_score": delivery_score,

            "risk_level": risk_level,

            "verified": random.choice(
                [True, True, True, False]
            ),

            "payment_terms_days": random.choice(
                [15, 30, 45, 60]
            )
        })

    save_csv("suppliers.csv", suppliers)

    return suppliers


# ==================================================
# 2. PRODUCT DATA GENERATION
# ==================================================

def generate_products():

    products = [
        ("Business Laptop", "IT", 45000),
        ("Desktop Computer", "IT", 35000),
        ("Monitor", "IT", 12000),
        ("Keyboard", "IT", 1000),
        ("Mouse", "IT", 600),
        ("Network Router", "Networking", 12000),
        ("Network Switch", "Networking", 18000),
        ("Printer", "IT", 15000),
        ("External SSD", "IT", 7000),
        ("UPS", "Electronics", 5000),
        ("Office Chair", "Furniture", 8000),
        ("Office Desk", "Furniture", 12000),
        ("Projector", "Electronics", 35000),
        ("Webcam", "IT", 3000),
        ("Headset", "IT", 2500),
        ("Industrial Sensor", "Electronics", 5000),
        ("CCTV Camera", "Security", 4500),
        ("Access Control System", "Security", 20000),
        ("Air Conditioner", "Facilities", 40000),
        ("Server", "IT", 150000)
    ]

    records = []

    for i, product in enumerate(products, start=1):

        name, category, price = product

        records.append({

            "product_id": f"PRD{i:03d}",

            "product_name": name,

            "category": category,

            "reference_price": price,

            "currency": "INR",

            "stock_quantity": random.randint(10, 500)
        })

    save_csv("products.csv", records)

    return records


# ==================================================
# 3. SUPPLIER QUOTATION GENERATION
# ==================================================

def generate_quotations(suppliers, products):

    quotations = []

    quotation_number = 1

    for product in products:

        selected_suppliers = random.sample(
            suppliers, 3
        )

        for supplier in selected_suppliers:

            price_multiplier = Decimal(
                str(random.uniform(0.85, 1.15))
            )

            unit_price = money(
                Decimal(str(product["reference_price"]))
                * price_multiplier
            )

            quotations.append({

                "quotation_id": f"QT{quotation_number:04d}",

                "supplier_id": supplier["supplier_id"],

                "product_id": product["product_id"],

                "unit_price": unit_price,

                "currency": "INR",

                "available_quantity": random.randint(
                    50, 1000
                ),

                "delivery_days": random.randint(3, 20),

                "payment_terms_days":
                    supplier["payment_terms_days"],

                "warranty_months": random.choice(
                    [6, 12, 24, 36]
                ),

                "validity_days": 30
            })

            quotation_number += 1

    save_csv("quotations.csv", quotations)

    return quotations


# ==================================================
# 4. PURCHASE ORDER GENERATION
# ==================================================

def generate_purchase_orders(
    quotations,
    suppliers,
    n=50
):

    purchase_orders = []

    supplier_lookup = {
        supplier["supplier_id"]: supplier
        for supplier in suppliers
    }

    # Select verified suppliers without high risk
    eligible_quotations = [

        quotation

        for quotation in quotations

        if supplier_lookup[
            quotation["supplier_id"]
        ]["verified"]

        and supplier_lookup[
            quotation["supplier_id"]
        ]["risk_level"] != "High"
    ]

    if not eligible_quotations:

        raise ValueError(
            "No eligible supplier quotations found."
        )

    for i in range(1, n + 1):

        quotation = random.choice(
            eligible_quotations
        )

        quantity = random.randint(
            1,
            min(
                100,
                quotation["available_quantity"]
            )
        )

        # Correct financial calculations using Decimal
        unit_price = money(
            quotation["unit_price"]
        )

        subtotal = money(
            quantity * unit_price
        )

        tax_rate = Decimal("0.18")

        tax_amount = money(
            subtotal * tax_rate
        )

        total_amount = money(
            subtotal + tax_amount
        )

        purchase_orders.append({

            "po_id": f"PO{i:04d}",

            "quotation_id":
                quotation["quotation_id"],

            "supplier_id":
                quotation["supplier_id"],

            "product_id":
                quotation["product_id"],

            "quantity": quantity,

            "unit_price": unit_price,

            "subtotal": subtotal,

            "tax_rate": tax_rate,

            "tax_amount": tax_amount,

            "total_amount": total_amount,

            "currency": "INR",

            "order_date": fake.date_between(
                start_date="-1y",
                end_date="-30d"
            ).isoformat(),

            "delivery_days":
                quotation["delivery_days"],

            "status": random.choice([
                "Approved",
                "Delivered",
                "Shipped",
                "Pending"
            ])
        })

    save_csv(
        "purchase_orders.csv",
        purchase_orders
    )

    return purchase_orders


# ==================================================
# 5. GOODS RECEIPT GENERATION
# ==================================================

def generate_goods_receipts(purchase_orders):

    goods_receipts = []

    for po in purchase_orders:

        # Generate receipts only for delivered orders
        if po["status"] != "Delivered":
            continue

        ordered_quantity = po["quantity"]

        received_quantity = ordered_quantity

        # Simulate partial deliveries
        if random.random() < 0.20:

            received_quantity = max(
                1,
                ordered_quantity - random.randint(1, 5)
            )

        receipt_status = (

            "Complete"

            if received_quantity == ordered_quantity

            else "Partial"
        )

        order_date = date.fromisoformat(
            po["order_date"]
        )

        receipt_date = order_date + timedelta(
            days=po["delivery_days"]
        )

        goods_receipts.append({

            "grn_id":
                f"GRN{len(goods_receipts) + 1:04d}",

            "po_id": po["po_id"],

            "supplier_id": po["supplier_id"],

            "product_id": po["product_id"],

            "ordered_quantity": ordered_quantity,

            "received_quantity": received_quantity,

            "receipt_date": receipt_date.isoformat(),

            "receipt_status": receipt_status,

            "quality_check": random.choice([
                "Passed",
                "Passed",
                "Passed",
                "Failed"
            ])
        })

    save_csv(
        "goods_receipts.csv",
        goods_receipts
    )

    return goods_receipts


# ==================================================
# 6. SUPPLIER INVOICE GENERATION
# ==================================================

def generate_invoices(purchase_orders):

    invoices = []

    for po in purchase_orders:

        # Pending purchase orders do not have invoices
        if po["status"] == "Pending":
            continue

        quantity = po["quantity"]

        unit_price = money(
            po["unit_price"]
        )

        # Introduce controlled test discrepancies
        scenario = random.choices(

            [
                "Normal",
                "Price Mismatch",
                "Quantity Mismatch"
            ],

            weights=[80, 10, 10],

            k=1

        )[0]

        # Simulate invoice price mismatch
        if scenario == "Price Mismatch":

            unit_price *= Decimal("1.10")

        # Simulate invoice quantity mismatch
        elif scenario == "Quantity Mismatch":

            quantity += random.randint(1, 5)

        unit_price = money(unit_price)

        subtotal = money(
            unit_price * quantity
        )

        tax_rate = Decimal(
            str(po["tax_rate"])
        )

        tax_amount = money(
            subtotal * tax_rate
        )

        total_amount = money(
            subtotal + tax_amount
        )

        order_date = date.fromisoformat(
            po["order_date"]
        )

        invoice_date = order_date + timedelta(
            days=random.randint(1, 10)
        )

        invoices.append({

            "invoice_id":
                f"INV{len(invoices) + 1:04d}",

            "po_id": po["po_id"],

            "supplier_id": po["supplier_id"],

            "product_id": po["product_id"],

            "invoice_date": invoice_date.isoformat(),

            "quantity": quantity,

            "unit_price": unit_price,

            "subtotal": subtotal,

            "tax_amount": tax_amount,

            "total_amount": total_amount,

            "currency": "INR",

            "payment_status": "Pending",

            "ground_truth_scenario": scenario
        })

    save_csv("invoices.csv", invoices)

    return invoices


# ==================================================
# 7. SUPPLIER PERFORMANCE GENERATION
# ==================================================

def generate_supplier_performance(suppliers):

    performance_records = []

    record_number = 1

    for supplier in suppliers:

        for month in range(1, 11):

            total_orders = random.randint(10, 50)

            # Historical delivery performance
            delivery_probability = min(

                1.0,

                max(
                    0.0,
                    supplier["delivery_score"] / 100
                    + random.uniform(-0.05, 0.05)
                )
            )

            on_time_deliveries = sum(

                random.random() < delivery_probability

                for _ in range(total_orders)
            )

            late_deliveries = (
                total_orders - on_time_deliveries
            )

            # Historical product quality
            units_received = random.randint(
                100, 1000
            )

            defect_probability = (
                1 - supplier["quality_score"] / 100
            )

            defective_units = sum(

                random.random() < defect_probability

                for _ in range(units_received)
            )

            accepted_units = (
                units_received - defective_units
            )

            on_time_delivery_rate = round(

                on_time_deliveries
                / total_orders * 100,

                2
            )

            quality_acceptance_rate = round(

                accepted_units
                / units_received * 100,

                2
            )

            # Compliance score
            if supplier["verified"]:

                compliance_score = random.randint(
                    85, 100
                )

            else:

                compliance_score = random.randint(
                    50, 75
                )

            # Weighted supplier performance score
            performance_score = round(

                0.40 * on_time_delivery_rate

                + 0.40 * quality_acceptance_rate

                + 0.20 * compliance_score,

                2
            )

            # Risk classification
            if not supplier["verified"]:

                risk_level = "High"

            elif performance_score >= 90:

                risk_level = "Low"

            elif performance_score >= 75:

                risk_level = "Medium"

            else:

                risk_level = "High"

            performance_records.append({

                "performance_id":
                    f"PERF{record_number:04d}",

                "supplier_id":
                    supplier["supplier_id"],

                "month": f"2026-{month:02d}",

                "total_orders": total_orders,

                "on_time_deliveries":
                    on_time_deliveries,

                "late_deliveries":
                    late_deliveries,

                "units_received":
                    units_received,

                "defective_units":
                    defective_units,

                "on_time_delivery_rate":
                    on_time_delivery_rate,

                "quality_acceptance_rate":
                    quality_acceptance_rate,

                "compliance_score":
                    compliance_score,

                "performance_score":
                    performance_score,

                "risk_level":
                    risk_level
            })

            record_number += 1

    save_csv(
        "supplier_performance.csv",
        performance_records
    )

    return performance_records


# ==================================================
# MAIN EXECUTION
# ==================================================

if __name__ == "__main__":

    print("=" * 50)
    print("PROCUREAI - SYNTHETIC DATA GENERATION")
    print("=" * 50)

    # Generate all datasets
    suppliers = generate_suppliers()

    products = generate_products()

    quotations = generate_quotations(
        suppliers,
        products
    )

    purchase_orders = generate_purchase_orders(
        quotations,
        suppliers
    )

    goods_receipts = generate_goods_receipts(
        purchase_orders
    )

    invoices = generate_invoices(
        purchase_orders
    )

    supplier_performance = generate_supplier_performance(
        suppliers
    )

    # Display sample records
    print("\nSupplier Preview:")
    print(suppliers[0])

    print("\nProduct Preview:")
    print(products[0])

    print("\nQuotation Preview:")
    print(quotations[0])

    print("\nPurchase Order Preview:")
    print(purchase_orders[0])

    print("\nGoods Receipt Preview:")

    if goods_receipts:
        print(goods_receipts[0])

    print("\nInvoice Preview:")

    if invoices:
        print(invoices[0])

    print("\nSupplier Performance Preview:")

    if supplier_performance:
        print(supplier_performance[0])

    # Data generation summary
    print("\n" + "=" * 50)
    print("DATA GENERATION SUMMARY")
    print("=" * 50)

    print(f"Suppliers: {len(suppliers)}")

    print(f"Products: {len(products)}")

    print(f"Quotations: {len(quotations)}")

    print(f"Purchase Orders: {len(purchase_orders)}")

    print(f"Goods Receipts: {len(goods_receipts)}")

    print(f"Invoices: {len(invoices)}")

    print(
        f"Supplier Performance: {len(supplier_performance)}"
    )

    total_records = (

        len(suppliers)

        + len(products)

        + len(quotations)

        + len(purchase_orders)

        + len(goods_receipts)

        + len(invoices)

        + len(supplier_performance)
    )

    print(f"Total Records: {total_records}")

    print("\nData generation completed successfully!")

    print(f"Data location: {DATA_DIR}")