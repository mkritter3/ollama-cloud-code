"""Main FastAPI application for Anthropic ↔ OpenAI proxy server"""
import logging
import sys
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, Request, Depends
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError

from proxy.config import settings
from proxy.models.anthropic import MessagesRequest, MessagesResponse
from proxy.clients.ollama import OllamaCloudClient
from proxy.handlers.messages import handle_messages_request
from proxy.monitoring.metrics import (
    get_metrics,
    get_content_type,
    RequestMetrics,
)


# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    stream=sys.stdout,
)
logger = logging.getLogger(__name__)


# Global Ollama client (shared across requests)
ollama_client: OllamaCloudClient | None = None


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """FastAPI lifespan context manager

    Handles startup and shutdown:
    - Startup: Initialize Ollama Cloud client
    - Shutdown: Cleanup resources
    """
    global ollama_client

    # Startup
    logger.info("Starting Anthropic-OpenAI Proxy Server")
    logger.info(f"Ollama Base URL: {settings.OLLAMA_BASE_URL}")
    logger.info(f"Request Timeout: {settings.REQUEST_TIMEOUT}s")
    logger.info(f"Environment: {settings.ENVIRONMENT}")

    ollama_client = OllamaCloudClient(
        api_key=settings.OLLAMA_API_KEY,
        base_url=settings.OLLAMA_BASE_URL,
        timeout=settings.REQUEST_TIMEOUT,
    )

    logger.info("Ollama Cloud client initialized successfully")

    yield

    # Shutdown
    logger.info("Shutting down proxy server")
    if ollama_client:
        await ollama_client.close()
        logger.info("Ollama Cloud client closed")


# Create FastAPI app
app = FastAPI(
    title="Anthropic-OpenAI Proxy",
    description="Production-ready proxy translating Anthropic Messages API to OpenAI Chat Completions",
    version="3.0.0",
    lifespan=lifespan,
)


def get_ollama_client() -> OllamaCloudClient:
    """Dependency injection for Ollama Cloud client"""
    if ollama_client is None:
        raise RuntimeError("Ollama client not initialized")
    return ollama_client


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Handle Pydantic validation errors with detailed messages"""
    logger.warning(f"Validation error: {exc}")
    return JSONResponse(
        status_code=400,
        content={
            "error": {
                "type": "invalid_request_error",
                "message": "Invalid request format",
                "details": exc.errors(),
            }
        }
    )


@app.get("/health")
async def health_check():
    """Health check endpoint

    Returns:
        200 OK if server is running and Ollama client is initialized
        503 Service Unavailable if dependencies not ready
    """
    if ollama_client is None:
        logger.error("Health check failed: Ollama client not initialized")
        return JSONResponse(
            status_code=503,
            content={
                "status": "unhealthy",
                "reason": "Ollama client not initialized"
            }
        )

    return {
        "status": "healthy",
        "version": "3.0.0",
        "phase": "3 (tool calling with validation)",
        "ollama_base_url": settings.OLLAMA_BASE_URL,
    }


@app.post("/v1/messages")
async def create_message(
    request: MessagesRequest,
    client: OllamaCloudClient = Depends(get_ollama_client),
):
    """Anthropic Messages API endpoint (streaming and non-streaming)

    Accepts Anthropic-format requests and returns Anthropic-format responses,
    proxying through Ollama Cloud's OpenAI-compatible API.

    Supports both streaming and non-streaming modes:
    - stream=false: Returns JSON MessagesResponse
    - stream=true: Returns SSE (Server-Sent Events) stream

    Args:
        request: Anthropic MessagesRequest (validated by Pydantic)
        client: Injected Ollama Cloud client

    Returns:
        MessagesResponse (JSON) or StreamingResponse (SSE)

    Raises:
        400: Invalid request format
        429: Rate limit exceeded
        502: Ollama Cloud API error
        504: Request timeout
    """
    return await handle_messages_request(request, client)


@app.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint

    Returns metrics in Prometheus exposition format for scraping.
    Tracks requests, latency, errors, circuit breaker state, and more.
    """
    from fastapi.responses import Response
    return Response(
        content=get_metrics(),
        media_type=get_content_type()
    )


@app.get("/health/circuit-breaker")
async def circuit_breaker_health(
    client: OllamaCloudClient = Depends(get_ollama_client),
):
    """Circuit breaker health status

    Returns detailed circuit breaker state, statistics, and configuration.
    Useful for monitoring and alerting.
    """
    return client.circuit_breaker.get_health()


@app.get("/")
async def root():
    """Root endpoint with API info"""
    return {
        "name": "Anthropic-OpenAI Proxy",
        "version": "4.0.0",
        "phase": "4 (production hardening)",
        "endpoints": {
            "messages": "/v1/messages",
            "health": "/health",
            "circuit_breaker": "/health/circuit-breaker",
            "metrics": "/metrics",
        },
        "documentation": "/docs",
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "proxy.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.ENVIRONMENT == "development",
        log_level=settings.LOG_LEVEL.lower(),
    )
