
"""
ProcureAI - Enterprise Procurement Management.

Product catalog, indicative cost estimation,
structured procurement requests and AI evaluation.
"""

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

import pandas as pd
import streamlit as st

from frontend.api_client import (
    ProcureAIAPIClient,
    APIClientError,
)

from frontend.components.cards import (
    page_header,
    hero_banner,
    metric_card,
    panel_header,
    security_panel,
    app_footer,
)

from frontend.components.charts import (
    product_category_chart,
    render_chart,
)

from frontend.utils.formatters import (
    format_currency,
    format_count,
)

from frontend.views.ai_copilot import (
    initialize_copilot_state,
    validate_assistant_result,
    store_monitoring_record,
    store_pending_review,
    render_assistant_result,
    REVIEW_KEY,
    MAX_PENDING_REVIEWS,
)
from frontend.components.response_renderer import render_ai_response

PAGE_VERSION = "1.0.0"

MAX_PRODUCTS = 50

TAX_RATE = Decimal("0.18")

MONEY_PRECISION = Decimal("0.01")

RESULT_KEY = "procureai_procurement_result"

MAX_QUANTITY = 1000000

MAX_BUDGET = Decimal("9999999999999.99")


# =========================================================
# 01. DECIMAL VALIDATION
# =========================================================

def parse_money(value) -> Decimal:

    if isinstance(value, bool):

        raise ValueError("Invalid monetary value.")

    try:

        amount = Decimal(str(value))

    except (InvalidOperation, ValueError, TypeError):

        raise ValueError("Invalid monetary value.")

    if not amount.is_finite():

        raise ValueError("Monetary value must be finite.")

    if amount < 0 or amount > MAX_BUDGET:

        raise ValueError("Monetary value is out of range.")

    rounded = amount.quantize(
        MONEY_PRECISION,
        rounding=ROUND_HALF_UP,
    )

    if amount != rounded:

        raise ValueError(
            "Monetary values support two decimal places."
        )

    return rounded


# =========================================================
# 02. PRODUCT SCHEMA VALIDATION
# =========================================================

def validate_product_record(product: dict) -> bool:

    if not isinstance(product, dict):
        return False

    for field in (
        "product_id",
        "product_name",
        "category",
    ):

        value = product.get(field)

        if not isinstance(value, str) or not value.strip():
            return False

    if product.get("currency") != "INR":
        return False

    stock = product.get("stock_quantity")

    if type(stock) is not int or stock < 0:
        return False

    try:

        price = parse_money(
            product.get("reference_price")
        )

        if price <= 0:
            return False

    except ValueError:

        return False

    return True


def validate_product_response(response: dict) -> bool:

    if not isinstance(response, dict):
        return False

    if response.get("data_type") != "synthetic":
        return False

    records = response.get("records")

    if not isinstance(records, list):
        return False

    count = response.get("returned_count")

    if type(count) is not int:
        return False

    if count != len(records):
        return False

    if count > MAX_PRODUCTS:
        return False

    if not all(
        validate_product_record(product)
        for product in records
    ):
        return False

    identifiers = [
        product["product_id"]
        for product in records
    ]

    return len(identifiers) == len(set(identifiers))


# =========================================================
# 03. PRODUCT FILTERING
# =========================================================

def filter_products(
    products: list[dict],
    search: str = "",
    category: str = "All categories",
    in_stock_only: bool = False,
) -> list[dict]:

    results = []

    query = search.strip().casefold()

    for product in products:

        searchable = (
            product["product_id"]
            + " "
            + product["product_name"]
        ).casefold()

        if query and query not in searchable:
            continue

        if category != "All categories":

            if product["category"] != category:
                continue

        if in_stock_only:

            if product["stock_quantity"] <= 0:
                continue

        results.append(product)

    return results


# =========================================================
# 04. PRODUCT CATALOG METRICS
# =========================================================

def calculate_product_metrics(
    products: list[dict],
) -> dict:

    prices = [
        parse_money(product["reference_price"])
        for product in products
    ]

    categories = {
        product["category"]
        for product in products
    }

    return {
        "total_products": len(products),

        "total_categories": len(categories),

        "total_stock": sum(
            product["stock_quantity"]
            for product in products
        ),

        "minimum_price": min(prices) if prices else None,

        "maximum_price": max(prices) if prices else None,

        "out_of_stock": sum(
            product["stock_quantity"] == 0
            for product in products
        ),
    }


# =========================================================
# 05. INDICATIVE COST CALCULATION
# =========================================================

def calculate_procurement_estimate(
    unit_price,
    quantity: int,
    budget,
) -> dict:

    price = parse_money(unit_price)

    budget_amount = parse_money(budget)

    if price <= 0:

        raise ValueError(
            "Reference price must be positive."
        )

    if budget_amount <= 0:

        raise ValueError(
            "Budget must be positive."
        )

    if (
        type(quantity) is not int
        or quantity < 1
        or quantity > MAX_QUANTITY
    ):

        raise ValueError("Invalid procurement quantity.")

    subtotal = (price * quantity).quantize(
        MONEY_PRECISION,
        rounding=ROUND_HALF_UP,
    )

    tax = (subtotal * TAX_RATE).quantize(
        MONEY_PRECISION,
        rounding=ROUND_HALF_UP,
    )

    total = subtotal + tax

    balance = budget_amount - total

    return {
        "unit_price": price,
        "quantity": quantity,
        "subtotal": subtotal,
        "tax_rate": TAX_RATE,
        "tax_amount": tax,
        "total_amount": total,
        "budget": budget_amount,
        "budget_balance": balance,
        "within_budget": total <= budget_amount,
        "currency": "INR",
        "estimate_only": True,
    }


# =========================================================
# 06. STRUCTURED REQUEST GENERATION
# =========================================================

def build_procurement_prompt(
    product: dict,
    quantity: int,
    budget,
    delivery_days: int,
    delivery_location: str,
    minimum_warranty_months: int = 0,
) -> str:

    if not validate_product_record(product):

        raise ValueError("Invalid product record.")

    budget_amount = parse_money(budget)

    if budget_amount <= 0:

        raise ValueError("Budget must be positive.")

    if (
        type(quantity) is not int
        or not 1 <= quantity <= MAX_QUANTITY
    ):

        raise ValueError("Invalid quantity.")

    if (
        type(delivery_days) is not int
        or not 1 <= delivery_days <= 365
    ):

        raise ValueError("Invalid delivery deadline.")

    if not isinstance(delivery_location, str):

        raise ValueError("Invalid delivery location.")

    location = delivery_location.strip()

    if (
        not location
        or len(location) > 100
        or not all(
            character.isalpha()
            or character in " -.,"
            for character in location
        )
    ):

        raise ValueError(
            "Enter a valid delivery city or location."
        )

    if (
        type(minimum_warranty_months) is not int
        or not 0 <= minimum_warranty_months <= 120
    ):

        raise ValueError("Invalid warranty requirement.")

    prompt = (
        f"Evaluate procurement quotations for "
        f"{quantity} units of {product['product_name']}. "
        f"The maximum total budget is INR "
        f"{budget_amount:.2f}, including applicable "
        f"simulated tax. "
        f"Delivery is required within {delivery_days} "
        f"days to {location}. "
        f"Use verified suppliers only and exclude "
        f"high-risk suppliers. "
        f"The minimum warranty requirement is "
        f"{minimum_warranty_months} months. "
        f"Evaluate available quotations using the "
        f"procurement screening tool. "
        f"Explain eligible and rejected quotations, "
        f"costs, delivery timelines and pending checks. "
        f"Do not assume delivery serviceability or "
        f"authorize any purchase."
    )

    return prompt


# =========================================================
# 07. PRODUCT TABLE
# =========================================================

def build_product_table(
    products: list[dict],
) -> pd.DataFrame:

    columns = [
        "Product ID",
        "Product Name",
        "Category",
        "Reference Price",
        "Currency",
        "Stock Quantity",
    ]

    rows = []

    for product in products:

        rows.append({
            "Product ID": product["product_id"],

            "Product Name": product["product_name"],

            "Category": product["category"],

            "Reference Price": float(
                parse_money(
                    product["reference_price"]
                )
            ),

            "Currency": product["currency"],

            "Stock Quantity": product["stock_quantity"],
        })

    return pd.DataFrame(
        rows,
        columns=columns,
    )


# =========================================================
# 08. PRODUCT CATALOG KPI CARDS
# =========================================================

def render_product_metrics(
    metrics: dict,
) -> None:

    columns = st.columns(4)

    with columns[0]:

        metric_card(
            label="Products",
            value=format_count(
                metrics["total_products"]
            ),
            description="Current catalog results",
            icon="package",
            variant="primary",
        )

    with columns[1]:

        metric_card(
            label="Categories",
            value=format_count(
                metrics["total_categories"]
            ),
            description="Product classifications",
            icon="database",
            variant="primary",
        )

    with columns[2]:

        metric_card(
            label="Inventory Units",
            value=format_count(
                metrics["total_stock"]
            ),
            description="Catalog stock quantity",
            icon="cart",
            variant="success",
        )

    with columns[3]:

        metric_card(
            label="Out of Stock",
            value=format_count(
                metrics["out_of_stock"]
            ),
            description="Products with zero stock",
            icon="alert",
            variant="warning",
        )


# =========================================================
# 09. PRODUCT CATALOG INTERFACE
# =========================================================

def render_product_catalog(
    products: list[dict],
) -> None:

    with st.container(border=True):

        panel_header(
            "Product Catalog",
            "Browse available procurement products",
        )

        categories = sorted({
            product["category"]
            for product in products
        })

        left, right = st.columns(2)

        with left:

            search = st.text_input(
                "Search product",
                placeholder="Product name or ID",
                key="procurement_product_search",
            )

        with right:

            category = st.selectbox(
                "Category",
                options=[
                    "All categories",
                    *categories,
                ],
                key="procurement_product_category",
            )

        in_stock_only = st.checkbox(
            "Show products with positive stock only",
            key="procurement_in_stock",
        )

        filtered = filter_products(
            products,
            search=search,
            category=category,
            in_stock_only=in_stock_only,
        )

        metrics = calculate_product_metrics(filtered)

        render_product_metrics(metrics)

        st.caption(
            f"{len(filtered)} matching products"
        )

        if not filtered:

            st.info(
                "No products match the current filters."
            )

            return

        st.dataframe(
            build_product_table(filtered),
            hide_index=True,
            width="stretch",
            column_config={
                "Reference Price":
                    st.column_config.NumberColumn(
                        "Reference Price (INR)",
                        format="₹ %.2f",
                    ),
            },
        )

        render_chart(
            product_category_chart(filtered),
            key="procurement_category_chart",
        )

        st.caption(
            "Catalog stock is not a guarantee of "
            "supplier quotation availability."
        )


# =========================================================
# 10. COST ESTIMATE INTERFACE
# =========================================================

def render_cost_estimate(
    estimate: dict,
) -> None:

    with st.container(border=True):

        panel_header(
            "Indicative Cost Estimate",
            "Based on catalog reference price",
        )

        left, right = st.columns(2)

        left.metric(
            "Subtotal",
            format_currency(
                estimate["subtotal"]
            ),
        )

        right.metric(
            "Simulated GST (18%)",
            format_currency(
                estimate["tax_amount"]
            ),
        )

        left, right = st.columns(2)

        left.metric(
            "Estimated Total",
            format_currency(
                estimate["total_amount"]
            ),
        )

        right.metric(
            "Budget Balance",
            format_currency(
                estimate["budget_balance"]
            ),
        )

        if estimate["within_budget"]:

            st.success(
                "The reference-price estimate "
                "is within the specified budget."
            )

        else:

            st.warning(
                "The reference-price estimate exceeds "
                "the budget. Supplier quotations may differ."
            )

        st.caption(
            "Indicative estimate only. The 18% tax rate "
            "is simulated. Actual quotation prices, "
            "taxes and shipping costs may differ."
        )


# =========================================================
# 11. AI PROCUREMENT EVALUATION
# =========================================================

def evaluate_procurement(
    api_client: ProcureAIAPIClient,
    prompt: str,
) -> None:

    pending_count = sum(
        review.get("approval_status") == "PENDING"
        for review in st.session_state[REVIEW_KEY].values()
    )

    if pending_count >= MAX_PENDING_REVIEWS:

        st.warning(
            "Resolve pending reviews before "
            "submitting another evaluation."
        )

        return

    st.session_state.pop(RESULT_KEY, None)

    try:

        with st.spinner(
            "AI agents are evaluating procurement quotations..."
        ):

            result = api_client.ask_assistant(prompt)

    except APIClientError:

        st.error(
            "The evaluation could not be confirmed. "
            "Check backend connectivity and review status "
            "before retrying. The request may already "
            "have been processed."
        )

        return

    if not validate_assistant_result(result):

        st.error(
            "The response failed safety validation."
        )

        return

    store_monitoring_record(result)

    store_pending_review(result)

    st.session_state[RESULT_KEY] = result


# =========================================================
# 12. PROCUREMENT REQUEST INTERFACE
# =========================================================

def render_procurement_request(
    api_client: ProcureAIAPIClient,
    products: list[dict],
) -> None:

    if not products:

        st.info("No products are available.")

        return

    with st.container(border=True):

        panel_header(
            "New Procurement Request",
            "Define purchasing requirements",
        )

        product_map = {
            product["product_id"]: product
            for product in products
        }

        selected_id = st.selectbox(
            "Select product",
            options=list(product_map),
            format_func=lambda identifier: (
                identifier
                + " — "
                + product_map[identifier]["product_name"]
            ),
            key="procurement_selected_product",
        )

        if selected_id not in product_map:
            return

        product = product_map[selected_id]

        st.caption(
            f"Reference price: "
            f"{format_currency(product['reference_price'])}"
            f" | Catalog stock: "
            f"{format_count(product['stock_quantity'])}"
        )

        left, right = st.columns(2)

        with left:

            quantity = st.number_input(
                "Required quantity",
                min_value=1,
                max_value=MAX_QUANTITY,
                value=10,
                step=1,
                key="procurement_quantity",
            )

        with right:

            budget_text = st.text_input(
                "Maximum total budget (INR)",
                value="500000.00",
                key="procurement_budget",
            )

        left, right = st.columns(2)

        with left:

            delivery_days = st.number_input(
                "Delivery deadline (days)",
                min_value=1,
                max_value=365,
                value=25,
                step=1,
                key="procurement_delivery_days",
            )

        with right:

            delivery_location = st.text_input(
                "Delivery location",
                value="Hyderabad",
                max_chars=100,
                key="procurement_delivery_location",
            )

        warranty = st.number_input(
            "Minimum warranty (months)",
            min_value=0,
            max_value=120,
            value=0,
            step=1,
            key="procurement_warranty",
        )

        st.checkbox(
            "Verified suppliers only",
            value=True,
            disabled=True,
            key="procurement_verified_only",
        )

        st.caption(
            "High-risk and unverified suppliers "
            "are excluded by baseline procurement rules."
        )

        try:

            estimate = calculate_procurement_estimate(
                unit_price=product["reference_price"],
                quantity=quantity,
                budget=budget_text,
            )

            prompt = build_procurement_prompt(
                product=product,
                quantity=quantity,
                budget=budget_text,
                delivery_days=delivery_days,
                delivery_location=delivery_location,
                minimum_warranty_months=warranty,
            )

        except ValueError as error:

            st.warning(str(error))

            return

        render_cost_estimate(estimate)

        with st.expander("Preview procurement request"):

            st.text(prompt)

        if st.button(
            "Evaluate Quotations with AI",
            type="primary",
            width="stretch",
            key="procurement_evaluate",
        ):

            evaluate_procurement(
                api_client,
                prompt,
            )


# =========================================================
# 13. AI EVALUATION RESULT
# =========================================================

def render_procurement_result() -> None:

    result = st.session_state.get(RESULT_KEY)

    if not isinstance(result, dict):
        return

    with st.container(border=True):

        panel_header(
            "Latest AI Evaluation",
            "Most recently submitted procurement request",
        )

        st.caption(
            "Changing the request form does not "
            "automatically refresh this result."
        )

        if result.get("route") != "procurement":

            st.warning(
                "The supervisor did not select the "
                "procurement route. Inspect the response."
            )

        render_ai_response(
            result.get("answer")
            or "No evaluation text was returned."
        )

        render_assistant_result(result)

        st.info(
            "This is an advisory AI evaluation. "
            "Verify quotation details and pending "
            "business checks before making decisions."
        )

        if st.button(
            "Clear displayed evaluation",
            key="procurement_clear_result",
        ):

            st.session_state.pop(RESULT_KEY, None)

            st.rerun()


# =========================================================
# 14. MAIN PROCUREMENT PAGE
# =========================================================

def render_procurement(
    api_client: ProcureAIAPIClient,
) -> None:

    initialize_copilot_state()

    page_header(
        title="Procurement Management",
        description=(
            "Explore products, estimate procurement costs "
            "and evaluate supplier quotations with AI."
        ),
        breadcrumb="Workspace / Procurement",
    )

    hero_banner(
        title="Procurement Command Center",
        description=(
            "Intelligent purchasing, cost visibility "
            "and human-supervised supplier evaluation."
        ),
        eyebrow="PROCUREMENT INTELLIGENCE",
    )

    st.caption(
        "Synthetic enterprise data | "
        "Live API integration | Advisory AI"
    )

    try:

        with st.spinner("Loading product catalog..."):

            response = api_client.get_products(
                limit=MAX_PRODUCTS
            )

    except APIClientError:

        st.error(
            "Product records are unavailable. "
            "Check backend connectivity and permissions."
        )

        return

    if not validate_product_response(response):

        st.error(
            "Product catalog failed schema validation."
        )

        return

    products = response["records"]

    if len(products) == MAX_PRODUCTS:

        st.warning(
            "The product retrieval limit was reached. "
            "Additional products may exist."
        )

    catalog_tab, request_tab = st.tabs([
        "Product Catalog",
        "Procurement Workspace",
    ])

    with catalog_tab:

        render_product_catalog(products)

    with request_tab:

        render_procurement_request(
            api_client,
            products,
        )

        render_procurement_result()

    security_panel(
        "ProcureAI does not authorize purchases "
        "or execute payments. Human oversight "
        "and additional business checks are mandatory."
    )

    app_footer()
