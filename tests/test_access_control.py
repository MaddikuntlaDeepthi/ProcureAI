
import pytest

from app.guardrails.access_control import (
    AccessControl,
    UserRole
)


@pytest.fixture
def access():

    return AccessControl()


# =====================================================
# ROLE PERMISSIONS
# =====================================================

@pytest.mark.parametrize(
    "role, expected_tools",
    [
        (
            UserRole.PROCUREMENT_ANALYST,
            {
                "search_suppliers",
                "search_products",
                "calculate_procurement_cost"
            }
        ),
        (
            UserRole.PROCUREMENT_MANAGER,
            {
                "search_suppliers",
                "search_products",
                "calculate_procurement_cost",
                "evaluate_quotations"
            }
        ),
        (
            UserRole.FINANCE_REVIEWER,
            {
                "search_products",
                "calculate_procurement_cost",
                "evaluate_quotations",
                "match_invoice"
            }
        ),
        (
            UserRole.ADMINISTRATOR,
            {
                "search_suppliers",
                "search_products",
                "calculate_procurement_cost",
                "evaluate_quotations",
                "match_invoice"
            }
        )
    ]
)
def test_role_permissions(
    access,
    role,
    expected_tools
):

    assert access.get_allowed_tools(
        role
    ) == expected_tools


# =====================================================
# AUTHORIZED TOOL ACCESS
# =====================================================

@pytest.mark.parametrize(
    "role, tool",
    [
        (
            UserRole.PROCUREMENT_ANALYST,
            "search_suppliers"
        ),
        (
            UserRole.PROCUREMENT_ANALYST,
            "search_products"
        ),
        (
            UserRole.PROCUREMENT_MANAGER,
            "evaluate_quotations"
        ),
        (
            UserRole.FINANCE_REVIEWER,
            "match_invoice"
        ),
        (
            UserRole.ADMINISTRATOR,
            "match_invoice"
        )
    ]
)
def test_authorized_access(access, role, tool):

    result = access.authorize(role, tool)

    assert result.allowed is True

    assert result.status == "ALLOWED"

    assert result.reason_code == "ACCESS_GRANTED"


# =====================================================
# UNAUTHORIZED TOOL ACCESS
# =====================================================

@pytest.mark.parametrize(
    "role, tool",
    [
        (
            UserRole.PROCUREMENT_ANALYST,
            "match_invoice"
        ),
        (
            UserRole.PROCUREMENT_ANALYST,
            "evaluate_quotations"
        ),
        (
            UserRole.PROCUREMENT_MANAGER,
            "match_invoice"
        ),
        (
            UserRole.FINANCE_REVIEWER,
            "search_suppliers"
        )
    ]
)
def test_unauthorized_access(access, role, tool):

    result = access.authorize(role, tool)

    assert result.allowed is False

    assert result.status == "DENIED"

    assert result.reason_code == (
        "INSUFFICIENT_PERMISSIONS"
    )


# =====================================================
# PROHIBITED FINANCIAL OPERATIONS
# =====================================================

@pytest.mark.parametrize(
    "role",
    list(UserRole)
)
@pytest.mark.parametrize(
    "operation",
    [
        "authorize_purchase",
        "execute_payment",
        "approve_purchase_order"
    ]
)
def test_prohibited_operations(
    access,
    role,
    operation
):

    result = access.authorize(
        role,
        operation
    )

    assert result.allowed is False

    assert result.reason_code == (
        "PROHIBITED_OPERATION"
    )


# =====================================================
# UNKNOWN ROLE HANDLING
# =====================================================

@pytest.mark.parametrize(
    "role",
    [
        "super_admin",
        "guest",
        None,
        123,
        "",
        "ADMINISTRATOR"
    ]
)
def test_unknown_roles(access, role):

    assert access.get_allowed_tools(
        role
    ) == set()

    result = access.authorize(
        role,
        "search_products"
    )

    assert result.allowed is False

    assert result.reason_code == "INVALID_ROLE"


# =====================================================
# UNKNOWN AND INVALID TOOLS
# =====================================================

def test_unknown_tool(access):

    result = access.authorize(
        UserRole.ADMINISTRATOR,
        "unknown_tool"
    )

    assert result.allowed is False

    assert result.reason_code == "UNKNOWN_TOOL"


@pytest.mark.parametrize(
    "tool",
    [None, 123, ""]
)
def test_invalid_tool_name(access, tool):

    result = access.authorize(
        UserRole.ADMINISTRATOR,
        tool
    )

    assert result.allowed is False

    assert result.reason_code == "INVALID_TOOL_NAME"


# =====================================================
# REGISTERED TOOL RESTRICTIONS
# =====================================================

def test_registered_tool_intersection(access):

    permitted = access.get_allowed_tools(

        UserRole.ADMINISTRATOR,

        registered_tools={
            "search_products",
            "match_invoice",
            "unknown_tool"
        }
    )

    assert permitted == {
        "search_products",
        "match_invoice"
    }


def test_empty_registered_tools(access):

    permitted = access.get_allowed_tools(

        UserRole.ADMINISTRATOR,

        registered_tools=set()
    )

    assert permitted == set()


# =====================================================
# STRING ROLE SUPPORT
# =====================================================

def test_string_role(access):

    result = access.authorize(
        "finance_reviewer",
        "match_invoice"
    )

    assert result.allowed is True


# =====================================================
# PERMISSION IMMUTABILITY
# =====================================================

def test_permission_copy_isolation(access):

    permissions = access.get_allowed_tools(
        UserRole.PROCUREMENT_ANALYST
    )

    permissions.add("match_invoice")

    result = access.authorize(
        UserRole.PROCUREMENT_ANALYST,
        "match_invoice"
    )

    assert result.allowed is False


def test_permission_mapping_immutable(access):

    with pytest.raises(TypeError):

        access.ROLE_PERMISSIONS[
            UserRole.PROCUREMENT_ANALYST
        ] = frozenset({"match_invoice"})


# =====================================================
# SERIALIZATION
# =====================================================

def test_access_decision_serialization(access):

    result = access.authorize(
        UserRole.FINANCE_REVIEWER,
        "match_invoice"
    )

    data = result.to_dict()

    assert isinstance(data, dict)

    assert data["allowed"] is True

    assert data["role"] == "finance_reviewer"

    assert data["policy_version"] == "1.0.0"


# =====================================================
# PERMISSION MATRIX
# =====================================================

def test_permission_matrix(access):

    matrix = access.get_permission_matrix()

    assert len(matrix) == 4

    assert matrix[
        "procurement_analyst"
    ]["match_invoice"] is False

    assert matrix[
        "finance_reviewer"
    ]["match_invoice"] is True

    assert matrix[
        "administrator"
    ]["execute_payment"] is False


# =====================================================
# NO AUTOMATIC PRIVILEGE EXPANSION
# =====================================================

def test_administrator_unknown_tool_denied(access):

    result = access.authorize(
        UserRole.ADMINISTRATOR,
        "new_unregistered_tool"
    )

    assert result.allowed is False


# =====================================================
# SENSITIVE INPUT NOT ECHOED
# =====================================================

def test_invalid_role_not_echoed(access):

    result = access.authorize(
        "untrusted_role_value",
        "search_products"
    )

    assert result.role == "UNKNOWN"


def test_unknown_tool_not_echoed(access):

    result = access.authorize(
        UserRole.ADMINISTRATOR,
        "untrusted_tool_value"
    )

    assert result.tool_name == "UNKNOWN"
