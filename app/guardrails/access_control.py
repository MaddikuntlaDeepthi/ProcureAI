
from enum import Enum
from dataclasses import dataclass, asdict
from types import MappingProxyType


# =====================================================
# USER ROLES
# =====================================================

class UserRole(str, Enum):

    PROCUREMENT_ANALYST = "procurement_analyst"

    PROCUREMENT_MANAGER = "procurement_manager"

    FINANCE_REVIEWER = "finance_reviewer"

    ADMINISTRATOR = "administrator"


# =====================================================
# ACCESS CONTROL RESULT
# =====================================================

@dataclass(frozen=True)
class AccessDecision:

    allowed: bool

    role: str

    tool_name: str

    status: str

    reason_code: str

    message: str

    policy_version: str

    def to_dict(self):

        return asdict(self)


# =====================================================
# ROLE-BASED ACCESS CONTROL
# =====================================================

class AccessControl:

    VERSION = "1.0.0"

    # Explicit list of supported read-only tools.

    KNOWN_TOOLS = frozenset({

        "search_suppliers",

        "search_products",

        "calculate_procurement_cost",

        "evaluate_quotations",

        "match_invoice"
    })

    # Operations prohibited for every role.

    PROHIBITED_OPERATIONS = frozenset({

        "authorize_purchase",

        "approve_purchase_order",

        "create_purchase_order",

        "execute_payment",

        "authorize_payment",

        "approve_invoice",

        "delete_supplier",

        "modify_supplier",

        "execute_sql",

        "execute_shell_command"
    })

    # Immutable role-permission mapping.

    ROLE_PERMISSIONS = MappingProxyType({

        UserRole.PROCUREMENT_ANALYST: frozenset({

            "search_suppliers",

            "search_products",

            "calculate_procurement_cost"
        }),

        UserRole.PROCUREMENT_MANAGER: frozenset({

            "search_suppliers",

            "search_products",

            "calculate_procurement_cost",

            "evaluate_quotations"
        }),

        UserRole.FINANCE_REVIEWER: frozenset({

            "search_products",

            "calculate_procurement_cost",

            "evaluate_quotations",

            "match_invoice"
        }),

        UserRole.ADMINISTRATOR: KNOWN_TOOLS
    })

    # =================================================
    # RESOLVE ROLE
    # =================================================

    @staticmethod
    def resolve_role(role):

        if isinstance(role, UserRole):

            return role

        if not isinstance(role, str):

            return None

        try:

            return UserRole(role)

        except ValueError:

            return None

    # =================================================
    # GET ROLE PERMISSIONS
    # =================================================

    def get_allowed_tools(
        self,
        role,
        registered_tools=None
    ) -> set[str]:

        resolved_role = self.resolve_role(role)

        # Default deny for unknown roles.

        if resolved_role is None:

            return set()

        permitted = set(
            self.ROLE_PERMISSIONS.get(
                resolved_role,
                frozenset()
            )
        )

        # Defense in depth.

        permitted.intersection_update(
            self.KNOWN_TOOLS
        )

        permitted.difference_update(
            self.PROHIBITED_OPERATIONS
        )

        # Restrict permissions to tools that
        # actually exist in the registry.

        if registered_tools is not None:

            permitted.intersection_update(
                registered_tools
            )

        return permitted

    # =================================================
    # AUTHORIZE TOOL EXECUTION
    # =================================================

    def authorize(
        self,
        role,
        tool_name: str
    ) -> AccessDecision:

        resolved_role = self.resolve_role(role)

        role_name = (
            resolved_role.value
            if resolved_role is not None
            else "UNKNOWN"
        )

        safe_tool_name = (
            tool_name
            if isinstance(tool_name, str)
            and tool_name in (
                self.KNOWN_TOOLS
                | self.PROHIBITED_OPERATIONS
            )
            else "UNKNOWN"
        )

        def decision(
            allowed,
            reason_code,
            message
        ):

            return AccessDecision(

                allowed=allowed,

                role=role_name,

                tool_name=safe_tool_name,

                status=(
                    "ALLOWED"
                    if allowed
                    else "DENIED"
                ),

                reason_code=reason_code,

                message=message,

                policy_version=self.VERSION
            )

        # STEP 1: Validate role.

        if resolved_role is None:

            return decision(

                False,

                "INVALID_ROLE",

                "Role is not recognized"
            )

        # STEP 2: Validate tool name.

        if (
            not isinstance(tool_name, str)
            or not tool_name
        ):

            return decision(

                False,

                "INVALID_TOOL_NAME",

                "Tool name is invalid"
            )

        # STEP 3: Deny prohibited operations.

        if tool_name in self.PROHIBITED_OPERATIONS:

            return decision(

                False,

                "PROHIBITED_OPERATION",

                "Operation is prohibited for all roles"
            )

        # STEP 4: Deny unknown tools.

        if tool_name not in self.KNOWN_TOOLS:

            return decision(

                False,

                "UNKNOWN_TOOL",

                "Tool is not recognized"
            )

        # STEP 5: Check role permissions.

        permitted = self.get_allowed_tools(
            resolved_role
        )

        if tool_name not in permitted:

            return decision(

                False,

                "INSUFFICIENT_PERMISSIONS",

                "Role does not have permission "
                "to execute this tool"
            )

        # STEP 6: Grant access.

        return decision(

            True,

            "ACCESS_GRANTED",

            "Tool execution is permitted"
        )

    # =================================================
    # GET PERMISSION MATRIX
    # =================================================

    def get_permission_matrix(self):

        return {

            role.value: {

                tool: self.authorize(
                    role,
                    tool
                ).allowed

                for tool in sorted(
                    self.KNOWN_TOOLS
                    | self.PROHIBITED_OPERATIONS
                )
            }

            for role in UserRole
        }
