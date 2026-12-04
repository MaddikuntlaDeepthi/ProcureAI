"""
ProcureAI - FastAPI Application.

Centralized API configuration and secure error handling.
"""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.routes import router


logger = logging.getLogger(__name__)


# ==================================================
# 1. APPLICATION CONFIGURATION
# ==================================================

app = FastAPI(
    title="ProcureAI",
    description=(
        "Agentic AI-Powered Procurement Intelligence "
        "Platform with RAG, LangGraph, MCP, "
        "PostgreSQL and secure business tools."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    debug=False
)


# ==================================================
# 2. SECURE VALIDATION ERROR HANDLER
# ==================================================

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError
):

    logger.warning(
        "API request validation failed."
    )

    # Never return raw input, request body,
    # validation context or sensitive values.

    return JSONResponse(
        status_code=422,
        content={
            "status": "ERROR",
            "error_code": "REQUEST_VALIDATION_ERROR",
            "message": (
                "Invalid request. Please check the "
                "required fields and accepted values."
            ),
            "detail": "Request validation failed."
        },
        headers={
            "Cache-Control": "no-store"
        }
    )


# ==================================================
# 3. UNEXPECTED ERROR HANDLER
# ==================================================

@app.exception_handler(Exception)
async def unexpected_exception_handler(
    request: Request,
    exc: Exception
):

    logger.error(
        "Unhandled API exception: %s",
        type(exc).__name__
    )

    return JSONResponse(
        status_code=500,
        content={
            "status": "ERROR",
            "error_code": "INTERNAL_SERVER_ERROR",
            "message": (
                "The request could not be "
                "processed safely."
            ),
            "detail": "Internal server error."
        },
        headers={
            "Cache-Control": "no-store"
        }
    )


# ==================================================
# 4. REGISTER API ROUTES
# ==================================================

app.include_router(router)


# ==================================================
# 5. ROOT ENDPOINT
# ==================================================

@app.get("/", tags=["System"])
def root():

    return {
        "project": "ProcureAI",
        "description": (
            "Agentic AI-Powered Procurement "
            "Intelligence Platform"
        ),
        "version": "1.0.0",
        "status": "running",
        "data_type": "synthetic",
        "documentation": "/docs",
        "api_prefix": "/api/v1",
        "financial_execution_enabled": False
    }


# ==================================================
# 6. HEALTH ENDPOINT
# ==================================================

@app.get("/health", tags=["System"])
def health():

    return {
        "status": "healthy"
    }