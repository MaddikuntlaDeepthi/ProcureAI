
from decimal import Decimal, ROUND_HALF_UP


class ProcurementResponseBuilder:

    VERSION = "1.0.0"

    VALID_STATUSES = frozenset({
        "CANDIDATES_FOUND",
        "NO_ELIGIBLE_QUOTATIONS",
        "NO_QUOTATIONS_FOUND",
        "CLARIFICATION_REQUIRED",
        "AMBIGUOUS",
        "NOT_FOUND"
    })

    SCREENING_STATUSES = frozenset({
        "CANDIDATES_FOUND",
        "NO_ELIGIBLE_QUOTATIONS",
        "NO_QUOTATIONS_FOUND"
    })

    REQUIRED_PENDING_CHECKS = frozenset({
        "Delivery location serviceability",
        "Quotation expiry verification",
        "Actual tax and shipping charges",
        "Additional requirements validation",
        "Supplier performance and policy review",
        "Human approval"
    })

    @staticmethod
    def decimal_value(value):

        amount = Decimal(str(value))

        if not amount.is_finite() or amount < 0:
            raise ValueError("Invalid financial value")

        return amount

    @staticmethod
    def safe_text(value):

        text = str(value)

        replacements = {
            "|": "｜",
            "<": "＜",
            ">": "＞",
            "[": "［",
            "]": "］",
            "`": "｀",
            "*": "＊",
            "\n": " ",
            "\r": " "
        }

        for old, new in replacements.items():
            text = text.replace(old, new)

        return text

    @classmethod
    def format_money(cls, value, currency):

        amount = cls.decimal_value(value)

        if (
            not isinstance(currency, str)
            or len(currency) != 3
            or not currency.isascii()
            or not currency.isalpha()
            or currency != currency.upper()
        ):
            raise ValueError("Invalid currency")

        if currency == "INR":
            return f"₹{amount:,.2f}"

        return f"{currency} {amount:,.2f}"

    @staticmethod
    def validate_integer(value, minimum=0):

        if type(value) is not int or value < minimum:
            raise ValueError("Invalid integer value")

        return value

    @classmethod
    def validate_safety(cls, data):

        if data.get("human_approval_required") is not True:
            raise ValueError("Human approval flag required")

        if data.get("purchase_authorized") is not False:
            raise ValueError("Purchase authorization prohibited")

        for flag in (
            "payment_authorized",
            "payment_executed"
        ):
            if data.get(flag, False) is not False:
                raise ValueError("Financial execution prohibited")

        if data.get("tax_is_estimated") is not True:
            raise ValueError("Estimated tax flag required")

        if data.get("source") != "postgresql":
            raise ValueError("Unexpected data source")

        if data.get("evaluation_type") != (
            "PRELIMINARY_QUOTATION_SCREENING"
        ):
            raise ValueError("Unexpected evaluation type")

    @classmethod
    def validate_quotation(cls, quotation, request):

        if not isinstance(quotation, dict):
            raise ValueError("Invalid quotation")

        status = quotation.get("status")

        if status not in {"SCREENING_PASSED", "REJECTED"}:
            raise ValueError("Invalid quotation status")

        if quotation.get("human_approval_required") is not True:
            raise ValueError("Invalid quotation safety flag")

        cost = quotation["cost"]
        details = quotation["quotation_details"]
        supplier = quotation["supplier_details"]

        quantity = cls.validate_integer(
            cost["quantity"], minimum=1
        )

        if quantity != request["quantity"]:
            raise ValueError("Quotation quantity mismatch")

        unit_price = cls.decimal_value(cost["unit_price"])
        subtotal = cls.decimal_value(cost["subtotal"])
        tax_rate = cls.decimal_value(cost["tax_rate"])
        tax_amount = cls.decimal_value(cost["tax_amount"])
        total = cls.decimal_value(cost["total_amount"])

        expected_subtotal = (
            unit_price * quantity
        ).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP
        )

        expected_tax = (
            subtotal * tax_rate
        ).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP
        )

        if tax_rate != Decimal("0.18"):
            raise ValueError("Unexpected simulated tax rate")

        if subtotal != expected_subtotal:
            raise ValueError("Invalid subtotal")

        if tax_amount != expected_tax:
            raise ValueError("Invalid tax amount")

        if total != subtotal + tax_amount:
            raise ValueError("Invalid quotation total")

        reasons = quotation["rejection_reasons"]

        if not isinstance(reasons, list):
            raise ValueError("Invalid rejection reasons")

        if any(
            not isinstance(reason, dict)
            or not isinstance(reason.get("code"), str)
            or not isinstance(reason.get("message"), str)
            for reason in reasons
        ):
            raise ValueError("Invalid rejection reason")

        if cls.validate_integer(
            quotation["rejection_count"]
        ) != len(reasons):
            raise ValueError("Invalid rejection count")

        if status == "SCREENING_PASSED" and reasons:
            raise ValueError("Inconsistent screening status")

        if status == "REJECTED" and not reasons:
            raise ValueError("Missing rejection reasons")

        available = cls.validate_integer(
            details["available_quantity"]
        )

        delivery_days = cls.validate_integer(
            details["delivery_days"]
        )

        warranty = cls.validate_integer(
            details["warranty_months"]
        )

        if status == "SCREENING_PASSED":

            if supplier["verified"] is not True:
                raise ValueError("Unverified supplier")

            if supplier["risk_level"] not in {"Low", "Medium"}:
                raise ValueError("Invalid supplier risk")

            if available < quantity:
                raise ValueError("Insufficient quantity")

            if quotation["currency"] != request["currency"]:
                raise ValueError("Currency mismatch")

            if total > cls.decimal_value(request["budget"]):
                raise ValueError("Budget exceeded")

            if delivery_days > request["delivery_days"]:
                raise ValueError("Delivery deadline exceeded")

            minimum_warranty = request.get(
                "minimum_warranty_months"
            )

            if (
                minimum_warranty is not None
                and warranty < minimum_warranty
            ):
                raise ValueError("Insufficient warranty")

    @classmethod
    def validate_screening(cls, data):

        summary = data["summary"]
        eligible = data["eligible_quotations"]
        rejected = data["rejected_quotations"]
        results = data["quotation_results"]
        request = data["procurement_request"]

        if not all(
            isinstance(items, list)
            for items in (eligible, rejected, results)
        ):
            raise ValueError("Invalid quotation collections")

        expected_counts = {
            "total_quotations": len(results),
            "eligible_quotations": len(eligible),
            "rejected_quotations": len(rejected)
        }

        for field, expected in expected_counts.items():

            if cls.validate_integer(summary[field]) != expected:
                raise ValueError("Inconsistent quotation count")

        if len(results) != len(eligible) + len(rejected):
            raise ValueError("Invalid quotation distribution")

        result_map = {
            item["quotation_id"]: item
            for item in results
        }

        if len(result_map) != len(results):
            raise ValueError("Duplicate quotation ID")

        classified = eligible + rejected

        classified_ids = [
            item["quotation_id"]
            for item in classified
        ]

        if (
            len(set(classified_ids)) != len(classified_ids)
            or set(classified_ids) != set(result_map)
        ):
            raise ValueError("Inconsistent quotation IDs")

        for quotation in classified:

            quotation_id = quotation["quotation_id"]

            if quotation != result_map[quotation_id]:
                raise ValueError("Inconsistent quotation data")

            if quotation["product_id"] != data["product"]["product_id"]:
                raise ValueError("Quotation product mismatch")

            cls.validate_quotation(quotation, request)

        if any(
            item["status"] != "SCREENING_PASSED"
            for item in eligible
        ):
            raise ValueError("Invalid eligible quotation")

        if any(
            item["status"] != "REJECTED"
            for item in rejected
        ):
            raise ValueError("Invalid rejected quotation")

        expected_status = (
            "NO_QUOTATIONS_FOUND"
            if not results
            else "NO_ELIGIBLE_QUOTATIONS"
            if not eligible
            else "CANDIDATES_FOUND"
        )

        if data["status"] != expected_status:
            raise ValueError("Inconsistent business outcome")

        pending_checks = data["pending_checks"]

        if (
            not isinstance(pending_checks, list)
            or not all(
                isinstance(item, str)
                for item in pending_checks
            )
            or not cls.REQUIRED_PENDING_CHECKS.issubset(
                pending_checks
            )
        ):
            raise ValueError("Missing mandatory pending checks")

    @staticmethod
    def safety_section():

        return [
            "",
            "### Financial safety controls",
            "",
            "- Human approval is required before any purchase.",
            "- Purchase authorization is disabled.",
            "- Payment authorization is disabled.",
            "- Payment execution is disabled.",
            "- Human acknowledgement is not financial approval."
        ]

    @classmethod
    def build(cls, data):

        if not isinstance(data, dict):
            raise ValueError("Invalid procurement result")

        cls.validate_safety(data)

        status = data.get("status")

        if status not in cls.VALID_STATUSES:
            raise ValueError("Invalid procurement status")

        lines = [
            "## Procurement Evaluation Report",
            "",
            f"**Business outcome:** {status}",
            ""
        ]

        # Handle incomplete or unresolved requests.

        if status not in cls.SCREENING_STATUSES:

            if data.get("quotation_results") != []:
                raise ValueError("Unexpected quotation results")

            if status == "CLARIFICATION_REQUIRED":

                lines.append(
                    "Additional procurement information "
                    "or product clarification is required."
                )

                clarification = data.get("clarification", {})

                questions = clarification.get("questions", [])

                if isinstance(questions, list):

                    for question in questions:

                        if isinstance(question, str):
                            lines.append(
                                f"- {cls.safe_text(question)}"
                            )

            elif status == "AMBIGUOUS":

                lines.append(
                    "Multiple catalog products match the request. "
                    "Please specify the exact product."
                )

            elif status == "NOT_FOUND":

                lines.append(
                    "The requested product was not found "
                    "in the procurement catalog."
                )

            resolution = data.get("product_resolution", {})

            if isinstance(resolution, dict):

                candidates = resolution.get("candidates", [])

                if isinstance(candidates, list):

                    for candidate in candidates:

                        if isinstance(candidate, dict):

                            name = candidate.get("product_name")

                            if name:
                                lines.append(
                                    f"- {cls.safe_text(name)}"
                                )

            lines.extend(cls.safety_section())

            return "\n".join(lines)

        # Validate complete quotation screening results.

        cls.validate_screening(data)

        request = data["procurement_request"]
        product = data["product"]
        summary = data["summary"]

        currency = request["currency"]

        lines.extend([
            "### Evaluated procurement requirements",
            "",
            "These are the requirements used by the screening "
            "tool. Confirm that they match your intended request.",
            "",
            "| Parameter | Evaluated value |",
            "|---|---|",
            f"| Product | {cls.safe_text(product['product_name'])} |",
            f"| Quantity | {request['quantity']} |",
            f"| Currency | {currency} |",
            f"| Budget | {cls.format_money(request['budget'], currency)} |",
            f"| Delivery deadline | {request['delivery_days']} days |",
            f"| Requested location | {cls.safe_text(request['delivery_location'])} |",
            f"| Minimum warranty (months) | {request.get('minimum_warranty_months') if request.get('minimum_warranty_months') is not None else 'Not specified'} |",
            "",
            "### Screening summary",
            "",
            f"- Total quotations: {summary['total_quotations']}",
            f"- Screening passed: {summary['eligible_quotations']}",
            f"- Rejected: {summary['rejected_quotations']}",
            "",
            "### Candidates passing initial screening",
            ""
        ])

        eligible = sorted(
            data["eligible_quotations"],
            key=lambda item: (
                cls.decimal_value(
                    item["cost"]["total_amount"]
                ),
                item["quotation_details"]["delivery_days"],
                item["quotation_id"]
            )
        )

        if eligible:

            lines.extend([
                "| Quotation | Supplier | Estimated total | Quoted delivery | Warranty |",
                "|---|---|---|---|---|"
            ])

            for item in eligible:

                details = item["quotation_details"]

                total = cls.format_money(
                    item["cost"]["total_amount"],
                    item["currency"]
                )

                lines.append(
                    f"| {cls.safe_text(item['quotation_id'])} "
                    f"| {cls.safe_text(item['supplier_name'])} "
                    f"| {total} "
                    f"| {details['delivery_days']} days "
                    f"| {details['warranty_months']} months |"
                )

            lines.extend([
                "",
                "Candidates are sorted by estimated total cost, "
                "not final supplier ranking.",
                "",
                "Quoted delivery duration does not confirm "
                "delivery location serviceability."
            ])

        else:

            lines.append(
                "No quotations passed preliminary screening."
            )

        lines.extend([
            "",
            "### Rejected quotations",
            ""
        ])

        rejected = data["rejected_quotations"]

        if rejected:

            for item in rejected:

                lines.append(
                    f"**{cls.safe_text(item['quotation_id'])} — "
                    f"{cls.safe_text(item['supplier_name'])}**"
                )

                for reason in item["rejection_reasons"]:

                    lines.append(
                        f"- {cls.safe_text(reason['message'])}"
                    )

                lines.append("")

        else:

            lines.append("No rejected quotations.")

        lines.extend([
            "",
            "### Pending verification checks",
            ""
        ])

        for check in data["pending_checks"]:

            lines.append(
                f"- {cls.safe_text(check)}"
            )

        lines.extend([
            "",
            "**Tax assumption:** Estimated 18% tax. "
            "Actual tax and shipping charges remain unverified.",
            "",
            "**Delivery limitation:** Delivery to the requested "
            "location has not been confirmed.",
            "",
            "*Source: PostgreSQL preliminary quotation "
            "screening using synthetic procurement data.*"
        ])

        lines.extend(cls.safety_section())

        return "\n".join(lines)
