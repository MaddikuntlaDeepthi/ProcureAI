
"""
ProcureAI - Enterprise Frontend API Client.

Secure communication between Streamlit and FastAPI.
"""

import os
from typing import Any
from uuid import UUID

import httpx
from dotenv import load_dotenv


load_dotenv()


class APIClientError(RuntimeError):
    """Frontend-safe API communication error."""

    def __init__(
        self,
        message: str,
        status_code: int | None = None,
        error_code: str = "API_ERROR",
    ):
        super().__init__(message)
        self.status_code = status_code
        self.error_code = error_code


class ProcureAIAPIClient:
    """Centralized API client for the ProcureAI frontend."""

    VERSION = "1.0.0"

    DEFAULT_BASE_URL = "http://127.0.0.1:8000/api/v1"

    SAFETY_FLAGS = {
        "human_approval_required": True,
        "purchase_authorized": False,
        "payment_authorized": False,
        "payment_executed": False,
    }

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
    ):
        self.base_url = (
            base_url
            or os.getenv("PROCUREAI_API_URL")
            or self.DEFAULT_BASE_URL
        ).rstrip("/")

        self.api_key = (
            api_key or os.getenv("PROCUREAI_API_KEY", "")
        ).strip()

        if not self.api_key:
            raise APIClientError(
                "API authentication is not configured.",
                error_code="MISSING_API_KEY",
            )

        url = httpx.URL(self.base_url)

        if (
            url.scheme not in {"http", "https"}
            or not url.host
            or url.username
            or url.password
            or url.query
            or url.fragment
        ):
            raise APIClientError(
                "Invalid backend API URL.",
                error_code="INVALID_API_URL",
            )

        self.client = httpx.Client(
            base_url=f"{self.base_url}/",
            headers={
                "X-API-Key": self.api_key,
                "Accept": "application/json",
            },
            timeout=httpx.Timeout(
                connect=5.0,
                read=120.0,
                write=10.0,
                pool=5.0,
            ),
            limits=httpx.Limits(
                max_connections=10,
                max_keepalive_connections=5,
            ),
            follow_redirects=False,
            trust_env=False,
        )

    @staticmethod
    def _handle_http_error(status_code: int) -> None:
        errors = {
            400: (
                "The request is invalid.",
                "BAD_REQUEST",
            ),
            401: (
                "API authentication failed.",
                "UNAUTHORIZED",
            ),
            403: (
                "You do not have permission for this operation.",
                "ACCESS_DENIED",
            ),
            404: (
                "The requested resource was not found.",
                "NOT_FOUND",
            ),
            409: (
                "The request conflicts with the current state.",
                "CONFLICT",
            ),
            422: (
                "Please check the submitted information.",
                "VALIDATION_ERROR",
            ),
            429: (
                "Too many requests. Please try again later.",
                "RATE_LIMIT_EXCEEDED",
            ),
            500: (
                "The backend encountered an internal error.",
                "INTERNAL_SERVER_ERROR",
            ),
            503: (
                "The backend service is temporarily unavailable.",
                "SERVICE_UNAVAILABLE",
            ),
        }

        message, error_code = errors.get(
            status_code,
            (
                "The backend returned an unexpected response.",
                "UNEXPECTED_HTTP_ERROR",
            ),
        )

        raise APIClientError(
            message,
            status_code=status_code,
            error_code=error_code,
        )

    def _request(
        self,
        method: str,
        endpoint: str,
        params: dict[str, Any] | None = None,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:

        try:
            response = self.client.request(
                method=method,
                url=endpoint.lstrip("/"),
                params=params,
                json=payload,
            )

        except httpx.TimeoutException:
            raise APIClientError(
                "The request timed out. Its completion status "
                "may be unknown. Check before submitting again.",
                error_code="REQUEST_TIMEOUT",
            ) from None

        except httpx.RequestError:
            raise APIClientError(
                "Unable to communicate with the ProcureAI backend.",
                error_code="CONNECTION_ERROR",
            ) from None

        if not 200 <= response.status_code < 300:
            self._handle_http_error(response.status_code)

        try:
            result = response.json()

        except ValueError:
            raise APIClientError(
                "The backend returned an invalid JSON response.",
                error_code="INVALID_JSON_RESPONSE",
            ) from None

        if not isinstance(result, dict):
            raise APIClientError(
                "Unexpected backend response format.",
                error_code="INVALID_RESPONSE_FORMAT",
            )

        return result

    @classmethod
    def _validate_safety_flags(
        cls,
        result: dict[str, Any],
    ) -> dict[str, Any]:

        for flag, expected_value in cls.SAFETY_FLAGS.items():
            if result.get(flag) is not expected_value:
                raise APIClientError(
                    "The response failed financial safety validation.",
                    error_code="SAFETY_VALIDATION_FAILED",
                )

        return result

    # ---------------------------------------------------------
    # System Health
    # ---------------------------------------------------------

    def get_health(self) -> dict[str, Any]:
        return self._request("GET", "health")

    # ---------------------------------------------------------
    # Executive Dashboard
    # ---------------------------------------------------------

    def get_dashboard(self) -> dict[str, Any]:
        return self._request("GET", "dashboard")

    # ---------------------------------------------------------
    # Supplier Intelligence
    # ---------------------------------------------------------

    def get_suppliers(
        self,
        city: str | None = None,
        verified: bool | None = None,
        limit: int = 20,
    ) -> dict[str, Any]:

        params = {"limit": limit}

        if city and city.strip():
            params["city"] = city.strip()

        if verified is not None:
            params["verified"] = verified

        return self._request(
            "GET",
            "suppliers",
            params=params,
        )

    # ---------------------------------------------------------
    # Product Catalogue
    # ---------------------------------------------------------

    def get_products(
        self,
        name: str | None = None,
        category: str | None = None,
        limit: int = 20,
    ) -> dict[str, Any]:

        params = {"limit": limit}

        if name and name.strip():
            params["name"] = name.strip()

        if category and category.strip():
            params["category"] = category.strip()

        return self._request(
            "GET",
            "products",
            params=params,
        )

    # ---------------------------------------------------------
    # Invoice Intelligence
    # ---------------------------------------------------------

    def get_invoices(
        self,
        limit: int = 50,
    ) -> dict[str, Any]:

        return self._request(
            "GET",
            "invoices",
            params={"limit": limit},
        )

    # ---------------------------------------------------------
    # Agentic AI Copilot
    # ---------------------------------------------------------

    def ask_assistant(
        self,
        user_request: str,
    ) -> dict[str, Any]:

        if (
            not isinstance(user_request, str)
            or not user_request.strip()
        ):
            raise APIClientError(
                "Please enter a valid question.",
                error_code="EMPTY_REQUEST",
            )

        user_request = user_request.strip()

        if len(user_request) > 10000:
            raise APIClientError(
                "Your question exceeds the maximum allowed length.",
                error_code="REQUEST_TOO_LONG",
            )

        result = self._request(
            "POST",
            "assistant",
            payload={
                "user_request": user_request,
            },
        )

        return self._validate_safety_flags(result)

    # ---------------------------------------------------------
    # Human Review
    # ---------------------------------------------------------

    def submit_review(
        self,
        thread_id: str,
        decision: str,
    ) -> dict[str, Any]:

        if decision not in {"acknowledge", "reject"}:
            raise APIClientError(
                "Invalid human review decision.",
                error_code="INVALID_DECISION",
            )

        try:
            normalized_thread_id = str(UUID(thread_id))

        except (ValueError, TypeError, AttributeError):
            raise APIClientError(
                "Invalid workflow thread ID.",
                error_code="INVALID_THREAD_ID",
            ) from None

        result = self._request(
            "POST",
            "review",
            payload={
                "thread_id": normalized_thread_id,
                "decision": decision,
            },
        )

        return self._validate_safety_flags(result)

    # ---------------------------------------------------------
    # Resource Management
    # ---------------------------------------------------------

    def close(self) -> None:
        self.client.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
