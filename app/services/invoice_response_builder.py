
from decimal import Decimal, InvalidOperation


class InvoiceResponseBuilder:

    VERSION = "1.0.0"

    STATUS_RECOMMENDATIONS = {
        "MATCHED": "READY_FOR_HUMAN_APPROVAL",
        "ON_HOLD": "WAIT_FOR_DELIVERY",
        "MISMATCH": "DO_NOT_PAY",
        "NOT_FOUND": "DO_NOT_PAY",
    }

    @staticmethod
    def format_money(value, currency):

        amount = Decimal(str(value))

        if not amount.is_finite():
            raise ValueError("Invalid financial amount")

        if not isinstance(currency, str):
            raise ValueError("Invalid currency")

        if (
            len(currency) != 3
            or not currency.isascii()
            or not currency.isalpha()
            or currency != currency.upper()
        ):
            raise ValueError("Invalid currency code")

        if currency == "INR":
            return f"₹{amount:,.2f}"

        return f"{currency} {amount:,.2f}"

    @classmethod
    def build(cls, data: dict) -> str:

        if not isinstance(data, dict):
            raise ValueError("Invalid invoice result")

        status = data.get("status")

        if status not in cls.STATUS_RECOMMENDATIONS:
            raise ValueError("Invalid invoice status")

        recommendation = data.get(
            "payment_recommendation"
        )

        if recommendation != cls.STATUS_RECOMMENDATIONS[status]:
            raise ValueError(
                "Inconsistent payment recommendation"
            )

        required_flags = {
            "human_approval_required": True,
            "payment_authorized": False,
            "payment_executed": False,
        }

        for flag, expected in required_flags.items():

            if data.get(flag) is not expected:
                raise ValueError(
                    "Invalid financial safety flags"
                )

        if data.get("purchase_authorized", False) is not False:
            raise ValueError("Invalid purchase authorization")

        invoice_id = data["invoice_id"]

        if status == "NOT_FOUND":

            return (
                f"## Invoice {invoice_id}\n\n"
                "The invoice was not found in the "
                "procurement database.\n\n"
                "**Payment recommendation:** DO_NOT_PAY\n\n"
                "No financial action is authorized."
            )

        currency = data["currency"]

        invoice_amount = cls.format_money(
            data["invoice_amount"],
            currency
        )

        mismatches = data.get("mismatches", [])
        hold_reasons = data.get("hold_reasons", [])

        for reasons in (mismatches, hold_reasons):

            if not isinstance(reasons, list):
                raise ValueError("Invalid reason list")

            if not all(
                isinstance(reason, str)
                for reason in reasons
            ):
                raise ValueError("Invalid reason value")

        expected_status = (
            "MISMATCH"
            if mismatches
            else "ON_HOLD"
            if hold_reasons
            else "MATCHED"
        )

        if status != expected_status:
            raise ValueError("Inconsistent matching status")

        rows = [
            ("Invoice ID", invoice_id),
            ("Purchase order", data["po_id"]),
            ("Supplier ID", data["supplier_id"]),
            ("Currency", currency),
            ("Invoice amount", invoice_amount),
        ]

        if "invoice_unit_price" in data:

            rows.append((
                "Invoice unit price",
                cls.format_money(
                    data["invoice_unit_price"],
                    currency
                )
            ))

        quantity_fields = {
            "ordered_quantity": "Ordered quantity",
            "invoice_quantity": "Invoiced quantity",
            "received_quantity": "Accepted quantity",
        }

        for field, label in quantity_fields.items():

            if field in data:

                value = data[field]

                if type(value) is not int:
                    raise ValueError("Invalid quantity")

                rows.append((label, value))

        rows.append(("Matching status", status))

        rows.append((
            "Payment recommendation",
            recommendation
        ))

        lines = [
            f"## Three-Way Invoice Matching - {invoice_id}",
            "",
            "| Parameter | Verified value |",
            "|---|---|",
        ]

        for label, value in rows:

            lines.append(
                f"| {label} | {value} |"
            )

        lines.extend([
            "",
            "### Mismatch reasons",
            "",
        ])

        if mismatches:

            lines.extend(
                f"- {reason}"
                for reason in mismatches
            )

        else:

            lines.append(
                "No mismatches identified."
            )

        lines.extend([
            "",
            "### Hold reasons",
            "",
        ])

        if hold_reasons:

            lines.extend(
                f"- {reason}"
                for reason in hold_reasons
            )

        else:

            lines.append(
                "No hold reasons identified."
            )

        lines.extend([
            "",
            "### Financial safety controls",
            "",
            "- Human review is mandatory.",
            "- Purchase authorization is disabled.",
            "- Payment authorization is disabled.",
            "- Payment execution is disabled.",
            "- Human acknowledgement does not "
            "constitute financial approval.",
            "",
            "*Source: Validated three-way invoice "
            "matching results from PostgreSQL.*",
        ])

        return "\n".join(lines)
