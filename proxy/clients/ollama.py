"""HTTP client for Ollama Cloud API with error handling and retry logic"""
import json
import httpx
import logging
from typing import Optional, AsyncIterator
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
)

from proxy.config import settings
from proxy.models.openai import (
    ChatCompletionRequest,
    ChatCompletionResponse,
    ChatCompletionChunk,
)
from proxy.resilience.circuit_breaker import (
    CircuitBreaker,
    CircuitBreakerConfig,
    CircuitBreakerError,
)

logger = logging.getLogger(__name__)


class OllamaCloudError(Exception):
    """Base exception for Ollama Cloud API errors"""
    pass


class OllamaCloudRateLimitError(OllamaCloudError):
    """Raised when rate limit is exceeded"""
    pass


class OllamaCloudTimeoutError(OllamaCloudError):
    """Raised when request times out"""
    pass


class OllamaCloudClient:
    """Async HTTP client for Ollama Cloud API

    Features:
    - Automatic retries with exponential backoff
    - Timeout configuration
    - Rate limit detection
    - Structured logging
    - Support for streaming and non-streaming
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout: Optional[float] = None,
        max_retries: int = 3,
    ):
        """Initialize Ollama Cloud client

        Args:
            api_key: API key (defaults to settings.OLLAMA_API_KEY)
            base_url: Base URL (defaults to settings.OLLAMA_BASE_URL)
            timeout: Request timeout in seconds (defaults to settings.REQUEST_TIMEOUT)
            max_retries: Maximum retry attempts for transient failures
        """
        self.api_key = api_key or settings.OLLAMA_API_KEY
        self.base_url = (base_url or settings.OLLAMA_BASE_URL).rstrip("/")
        self.timeout = timeout or settings.REQUEST_TIMEOUT
        self.max_retries = max_retries

        # Initialize httpx client with connection pooling
        # Timeout strategy:
        # - total: None (no overall timeout - streams can run indefinitely if active)
        # - connect: 10s to establish connection
        # - read: 60s between chunks (inactivity timeout)
        # - write: 10s to send request
        # - pool: 5s to get connection from pool
        self.client = httpx.AsyncClient(
            timeout=httpx.Timeout(
                None,  # No total timeout - allow indefinite time if actively sending data
                connect=10.0,
                read=60.0,  # Timeout if no data received for 60s
                write=10.0,
                pool=5.0,
            ),
            limits=httpx.Limits(
                max_connections=100,
                max_keepalive_connections=20,
            ),
        )

        # Initialize circuit breaker for fault tolerance
        self.circuit_breaker = CircuitBreaker(
            name="ollama-cloud-api",
            config=CircuitBreakerConfig(
                failure_threshold=5,  # Open after 5 failures
                success_threshold=2,  # Close after 2 successes in half-open
                timeout=60.0,  # Try again after 60 seconds
                window_size=10,  # Track last 10 requests
            )
        )

    async def __aenter__(self):
        """Async context manager entry"""
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit - cleanup client"""
        await self.client.aclose()

    async def close(self):
        """Close the HTTP client and cleanup resources"""
        await self.client.aclose()

    def _build_headers(self) -> dict[str, str]:
        """Build request headers with authentication"""
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    @retry(
        retry=retry_if_exception_type((httpx.TimeoutException, httpx.NetworkError)),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
    )
    async def create_chat_completion(
        self,
        request: ChatCompletionRequest,
    ) -> ChatCompletionResponse:
        """Create non-streaming chat completion

        Args:
            request: OpenAI-format chat completion request

        Returns:
            OpenAI-format chat completion response

        Raises:
            OllamaCloudRateLimitError: Rate limit exceeded
            OllamaCloudTimeoutError: Request timed out
            OllamaCloudError: Other API errors
        """
        url = f"{self.base_url}/chat/completions"
        headers = self._build_headers()

        # Ensure streaming is disabled for non-streaming endpoint
        request_data = request.model_dump(exclude_none=True)
        request_data["stream"] = False

        logger.info(f"Sending to Ollama: model={request_data.get('model')}")
        logger.info(
            "Creating chat completion",
            extra={
                "model": request.model,
                "messages_count": len(request.messages),
                "has_tools": bool(request.tools),
            }
        )

        # Define the actual API call as an async function
        async def _make_request():
            try:
                response = await self.client.post(
                    url,
                    headers=headers,
                    json=request_data,
                )

                # Handle rate limiting
                if response.status_code == 429:
                    retry_after = response.headers.get("Retry-After", "60")
                    logger.warning(f"Rate limit exceeded, retry after {retry_after}s")
                    raise OllamaCloudRateLimitError(
                        f"Rate limit exceeded. Retry after {retry_after} seconds."
                    )

                # Handle other HTTP errors
                if response.status_code >= 400:
                    error_detail = response.text
                    logger.error(
                        f"Ollama Cloud API error: {response.status_code}",
                        extra={"response": error_detail}
                    )
                    raise OllamaCloudError(
                        f"API returned {response.status_code}: {error_detail}"
                    )

                # Parse and validate response
                response_json = response.json()
                return ChatCompletionResponse(**response_json)

            except (OllamaCloudRateLimitError, OllamaCloudTimeoutError, OllamaCloudError):
                # Re-raise our custom exceptions without wrapping
                raise

            except httpx.TimeoutException as e:
                logger.error(f"Request timed out after {self.timeout}s")
                raise OllamaCloudTimeoutError(
                    f"Request timed out after {self.timeout} seconds"
                ) from e

            except httpx.NetworkError as e:
                logger.error(f"Network error: {e}")
                raise OllamaCloudError(f"Network error: {e}") from e

            except Exception as e:
                logger.error(f"Unexpected error: {e}", exc_info=True)
                raise OllamaCloudError(f"Unexpected error: {e}") from e

        # Wrap with circuit breaker for fault tolerance
        return await self.circuit_breaker.call_async(_make_request)

    async def create_chat_completion_stream(
        self,
        request: ChatCompletionRequest,
    ) -> AsyncIterator[ChatCompletionChunk]:
        """Create streaming chat completion

        Args:
            request: OpenAI-format chat completion request

        Yields:
            ChatCompletionChunk objects from the stream

        Raises:
            OllamaCloudRateLimitError: Rate limit exceeded
            OllamaCloudTimeoutError: Request timed out
            OllamaCloudError: Other API errors
        """
        url = f"{self.base_url}/chat/completions"
        headers = self._build_headers()

        # Ensure streaming is enabled
        request_data = request.model_dump(exclude_none=True)
        request_data["stream"] = True

        logger.info(
            "Creating streaming chat completion",
            extra={
                "model": request.model,
                "messages_count": len(request.messages),
                "has_tools": bool(request.tools),
            }
        )

        try:
            async with self.client.stream(
                "POST",
                url,
                headers=headers,
                json=request_data,
            ) as response:
                # Handle rate limiting
                if response.status_code == 429:
                    retry_after = response.headers.get("Retry-After", "60")
                    logger.warning(f"Rate limit exceeded, retry after {retry_after}s")
                    raise OllamaCloudRateLimitError(
                        f"Rate limit exceeded. Retry after {retry_after} seconds."
                    )

                # Handle other HTTP errors
                if response.status_code >= 400:
                    error_detail = await response.aread()
                    logger.error(
                        f"Ollama Cloud API error: {response.status_code}",
                        extra={"response": error_detail.decode()}
                    )
                    raise OllamaCloudError(
                        f"API returned {response.status_code}: {error_detail.decode()}"
                    )

                # Stream response chunks
                async for line in response.aiter_lines():
                    line = line.strip()

                    # Skip empty lines and comments
                    if not line or line.startswith(":"):
                        continue

                    # Parse SSE format: "data: {...}"
                    if line.startswith("data: "):
                        json_str = line[6:]  # Remove "data: " prefix

                        # OpenAI sends "[DONE]" as final message
                        if json_str == "[DONE]":
                            break

                        try:
                            chunk_data = json.loads(json_str)
                            chunk = ChatCompletionChunk(**chunk_data)
                            yield chunk
                        except json.JSONDecodeError as e:
                            logger.warning(f"Failed to parse chunk JSON: {e}")
                            continue

        except (OllamaCloudRateLimitError, OllamaCloudTimeoutError, OllamaCloudError):
            # Re-raise our custom exceptions without wrapping
            raise

        except httpx.TimeoutException as e:
            logger.error(f"Streaming request timed out after {self.timeout}s")
            raise OllamaCloudTimeoutError(
                f"Streaming request timed out after {self.timeout} seconds"
            ) from e

        except httpx.NetworkError as e:
            logger.error(f"Network error during streaming: {e}")
            raise OllamaCloudError(f"Network error during streaming: {e}") from e

        except Exception as e:
            logger.error(f"Unexpected streaming error: {e}", exc_info=True)
            raise OllamaCloudError(f"Unexpected streaming error: {e}") from e
