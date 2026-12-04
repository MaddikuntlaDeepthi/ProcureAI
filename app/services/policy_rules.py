
"""
ProcureAI deterministic procurement policy rules.

Source: POL002 - Purchase Approval Policy.
All financial decisions require human approval.
"""

from decimal import Decimal, InvalidOperation


class PolicyRules:

    VERSION = "1.0.0"

    POLICY_ID = "POL002"

    POLICY_FILENAME = "purchase_approval_policy.pdf"

    DEPARTMENT_MANAGER_LIMIT = Decimal("50000.00")

    PROCUREMENT_MANAGER_LIMIT = Decimal("500000.00")

    # =================================================
    # 1. VALIDATE PROCUREMENT AMOUNT
    # =================================================

    @staticmethod
    def validate_amount(amount):

        if isinstance(amount, bool):
            raise ValueError(
                "Boolean amounts are not permitted."
            )

        if not isinstance(
            amount,
            (str, int, Decimal)
        ):
            raise ValueError(
                "Use a string, integer or Decimal amount."
            )

        try:

            value = Decimal(str(amount))

        except (InvalidOperation, ValueError):

            raise ValueError(
                "Invalid procurement amount."
            ) from None

        if not value.is_finite():

            raise ValueError(
                "Amount must be finite."
            )

        if value <= 0:

            raise ValueError(
                "Amount must be greater than zero."
            )

        if value.as_tuple().exponent < -2:

            raise ValueError(
                "Amount cannot exceed two decimal places."
            )

        return value

    # =================================================
    # 2. DETERMINE APPROVAL AUTHORITY
    # =================================================

    @classmethod
    def get_approval_authority(
        cls,
        total_amount,
        currency="INR"
    ):

        if currency != "INR":

            raise ValueError(
                "POL002 supports INR amounts only."
            )

        amount = cls.validate_amount(total_amount)

        if amount <= cls.DEPARTMENT_MANAGER_LIMIT:

            authority = "Department Manager"

            approval_level = "DEPARTMENT_MANAGER"

        elif amount <= cls.PROCUREMENT_MANAGER_LIMIT:

            authority = "Procurement Manager"

            approval_level = "PROCUREMENT_MANAGER"

        else:

            authority = "Finance Director"

            approval_level = "FINANCE_DIRECTOR"

        return {
            "policy_id": cls.POLICY_ID,
            "policy_version": cls.VERSION,
            "policy_filename": cls.POLICY_FILENAME,
            "total_amount": format(amount, ".2f"),
            "currency": currency,
            "approval_authority": authority,
            "approval_level": approval_level,
            "amount_basis": (
                "Total procurement cost including "
                "applicable taxes"
            ),
            "budget_compliance_required": True,
            "audit_trail_required": True,
            "human_approval_required": True,
            "purchase_authorized": False,
            "payment_authorized": False,
            "payment_executed": False
        }

    # =================================================
    # 3. EXACT POLICY THRESHOLDS
    # =================================================

    @classmethod
    def get_approval_thresholds(cls):

        return {
            "policy_id": cls.POLICY_ID,
            "policy_version": cls.VERSION,
            "policy_filename": cls.POLICY_FILENAME,
            "currency": "INR",
            "thresholds": [
                {
                    "minimum_exclusive": "0.00",
                    "maximum_inclusive": "50000.00",
                    "approval_authority": (
                        "Department Manager"
                    )
                },
                {
                    "minimum_exclusive": "50000.00",
                    "maximum_inclusive": "500000.00",
                    "approval_authority": (
                        "Procurement Manager"
                    )
                },
                {
                    "minimum_exclusive": "500000.00",
                    "maximum_inclusive": None,
                    "approval_authority": (
                        "Finance Director"
                    )
                }
            ],
            "budget_compliance_required": True,
            "audit_trail_required": True,
            "human_approval_required": True,
            "purchase_authorized": False,
            "payment_authorized": False,
            "payment_executed": False
        }

    # =================================================
    # 4. DETERMINISTIC POLICY SUMMARY
    # =================================================

    @classmethod
    def build_threshold_summary(cls):

        return (
            "**Purchase Approval Policy (POL002)**\n\n"
            "The required approval authority depends on "
            "the total procurement cost, including "
            "applicable taxes.\n\n"
            "- Up to INR 50,000: Department Manager.\n"
            "- Above INR 50,000 and up to INR 500,000: "
            "Procurement Manager.\n"
            "- Above INR 500,000: Finance Director.\n\n"
            "**Additional requirements**\n\n"
            "- Total procurement cost must not exceed "
            "the approved budget.\n"
            "- Purchase orders require human approval "
            "before issuance.\n"
            "- Approvals and procurement decisions must "
            "be recorded in an audit trail.\n\n"
            "This information identifies the required "
            "approval authority. It does not authorize "
            "a purchase or payment."
        )

    # =================================================
    # 5. AMOUNT-SPECIFIC RESPONSE
    # =================================================

    @classmethod
    def build_amount_response(
        cls,
        total_amount,
        currency="INR"
    ):

        result = cls.get_approval_authority(
            total_amount,
            currency
        )

        amount = Decimal(result["total_amount"])

        authority = result["approval_authority"]

        return (
            "**Purchase Approval Assessment (POL002)**\n\n"
            f"- Total procurement cost: INR {amount:,.2f}\n"
            f"- Required approval authority: {authority}\n"
            "- Budget compliance: Must be verified.\n"
            "- Human approval required: Yes.\n"
            "- Audit trail required: Yes.\n"
            "- Purchase authorized: No.\n"
            "- Payment authorized: No.\n\n"
            "This assessment assumes the supplied amount "
            "includes applicable taxes. It identifies "
            "the required approval authority only."
        )
