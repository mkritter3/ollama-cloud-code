"""Unit tests for Ollama Cloud API error handling

Tests how the proxy handles upstream API failures:
- Rate limits (429)
- Timeouts (504)
- Authentication failures (401/403)
- Model not found (404)
- Network failures
- Streaming mid-failure
"""
import pytest
import json
from unittest.mock import Mock, AsyncMock, patch
from httpx import Response, Request
import httpx

from proxy.clients.ollama import (
    OllamaCloudClient,
    OllamaCloudError,
    OllamaCloudRateLimitError,
    OllamaCloudTimeoutError,
)
from proxy.models.openai import ChatCompletionRequest, ChatMessage


@pytest.fixture
def mock_request():
    """Sample chat completion request"""
    return ChatCompletionRequest(
        model="kimi-k2-thinking:cloud",
        messages=[ChatMessage(role="user", content="Hello")],
        max_tokens=10,
        stream=False,
    )


@pytest.fixture
async def client():
    """Ollama Cloud client instance"""
    client = OllamaCloudClient(
        api_key="test-key",
        base_url="https://ollama.com/v1",
        timeout=30.0,
    )
    yield client
    await client.close()


class TestRateLimitHandling:
    """Test 429 rate limit error handling"""

    @pytest.mark.asyncio
    async def test_rate_limit_error_raised(self, client, mock_request):
        """Should raise OllamaCloudRateLimitError on 429 within circuit breaker"""
        # Mock the httpx client to return 429
        mock_response = Mock(spec=Response)
        mock_response.status_code = 429
        mock_response.headers = {"Retry-After": "60"}
        mock_response.text = "Rate limit exceeded"

        with patch.object(client.client, "post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response

            # The circuit breaker will wrap the call, but the rate limit error should propagate
            with pytest.raises(OllamaCloudRateLimitError, match="Rate limit exceeded"):
                await client.create_chat_completion(mock_request)

    @pytest.mark.asyncio
    async def test_rate_limit_includes_retry_after(self, client, mock_request):
        """Should include Retry-After header in error message"""
        mock_response = Mock(spec=Response)
        mock_response.status_code = 429
        mock_response.headers = {"Retry-After": "120"}
        mock_response.text = "Rate limit exceeded"

        with patch.object(client.client, "post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response

            with pytest.raises(OllamaCloudRateLimitError, match="120 seconds"):
                await client.create_chat_completion(mock_request)


class TestTimeoutHandling:
    """Test timeout error handling"""

    @pytest.mark.asyncio
    async def test_timeout_error_raised(self, client, mock_request):
        """Should raise TimeoutException after retries (retry decorator handles it)"""
        with patch.object(client.client, "post", new_callable=AsyncMock) as mock_post:
            mock_post.side_effect = httpx.TimeoutException("Request timed out")

            # The tenacity retry decorator will retry 3 times, then raise TimeoutException
            # which circuit breaker will wrap in OllamaCloudTimeoutError
            with pytest.raises((httpx.TimeoutException, OllamaCloudTimeoutError)):
                await client.create_chat_completion(mock_request)


class TestAuthenticationErrors:
    """Test 401/403 authentication error handling"""

    @pytest.mark.asyncio
    async def test_401_unauthorized(self, client, mock_request):
        """Should raise OllamaCloudError on 401"""
        mock_response = Mock(spec=Response)
        mock_response.status_code = 401
        mock_response.text = "Invalid API key"

        with patch.object(client.client, "post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response

            with pytest.raises(OllamaCloudError, match="401.*Invalid API key"):
                await client.create_chat_completion(mock_request)

    @pytest.mark.asyncio
    async def test_403_forbidden(self, client, mock_request):
        """Should raise OllamaCloudError on 403"""
        mock_response = Mock(spec=Response)
        mock_response.status_code = 403
        mock_response.text = "Access denied"

        with patch.object(client.client, "post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response

            with pytest.raises(OllamaCloudError, match="403.*Access denied"):
                await client.create_chat_completion(mock_request)


class TestModelNotFound:
    """Test 404 model not found error handling"""

    @pytest.mark.asyncio
    async def test_404_model_not_found(self, client, mock_request):
        """Should raise OllamaCloudError on 404"""
        mock_response = Mock(spec=Response)
        mock_response.status_code = 404
        mock_response.text = 'model "invalid-model" not found'

        with patch.object(client.client, "post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response

            with pytest.raises(OllamaCloudError, match='404.*not found'):
                await client.create_chat_completion(mock_request)


class TestNetworkErrors:
    """Test network error handling"""

    @pytest.mark.asyncio
    async def test_network_error(self, client, mock_request):
        """Should raise NetworkError after retries (retry decorator handles it)"""
        with patch.object(client.client, "post", new_callable=AsyncMock) as mock_post:
            mock_post.side_effect = httpx.NetworkError("Connection refused")

            # The tenacity retry decorator will retry 3 times, then raise NetworkError
            # which circuit breaker will wrap in OllamaCloudError
            with pytest.raises((httpx.NetworkError, OllamaCloudError)):
                await client.create_chat_completion(mock_request)


class TestStreamingErrors:
    """Test streaming error handling"""

    @pytest.mark.asyncio
    async def test_streaming_rate_limit(self, client):
        """Should raise OllamaCloudRateLimitError on 429 during streaming"""
        streaming_request = ChatCompletionRequest(
            model="kimi-k2-thinking:cloud",
            messages=[ChatMessage(role="user", content="Hello")],
            max_tokens=10,
            stream=True,
        )

        # Create a mock async context manager for streaming
        mock_response = Mock()
        mock_response.status_code = 429
        mock_response.headers = {"Retry-After": "60"}
        mock_response.aclose = AsyncMock()
        mock_response.__aenter__ = AsyncMock(return_value=mock_response)
        mock_response.__aexit__ = AsyncMock(return_value=None)

        async_context = AsyncMock()
        async_context.__aenter__.return_value = mock_response

        with patch.object(client.client, "stream", return_value=async_context):
            with pytest.raises(OllamaCloudRateLimitError, match="Rate limit exceeded"):
                async for _ in client.create_chat_completion_stream(streaming_request):
                    pass

    @pytest.mark.asyncio
    async def test_streaming_404_error(self, client):
        """Should raise OllamaCloudError on 404 during streaming"""
        streaming_request = ChatCompletionRequest(
            model="invalid-model:cloud",
            messages=[ChatMessage(role="user", content="Hello")],
            max_tokens=10,
            stream=True,
        )

        mock_response = Mock()
        mock_response.status_code = 404
        mock_response.aread = AsyncMock(return_value=b'model "invalid-model" not found')
        mock_response.aclose = AsyncMock()
        mock_response.__aenter__ = AsyncMock(return_value=mock_response)
        mock_response.__aexit__ = AsyncMock(return_value=None)

        async_context = AsyncMock()
        async_context.__aenter__.return_value = mock_response

        with patch.object(client.client, "stream", return_value=async_context):
            with pytest.raises(OllamaCloudError, match="404"):
                async for _ in client.create_chat_completion_stream(streaming_request):
                    pass

    @pytest.mark.asyncio
    async def test_streaming_timeout(self, client):
        """Should raise OllamaCloudTimeoutError on timeout during streaming"""
        streaming_request = ChatCompletionRequest(
            model="kimi-k2-thinking:cloud",
            messages=[ChatMessage(role="user", content="Hello")],
            max_tokens=10,
            stream=True,
        )

        with patch.object(client.client, "stream") as mock_stream:
            mock_stream.side_effect = httpx.TimeoutException("Streaming timeout")

            with pytest.raises(OllamaCloudTimeoutError, match="Streaming request timed out"):
                async for _ in client.create_chat_completion_stream(streaming_request):
                    pass


class TestSuccessfulResponse:
    """Test that successful responses work correctly"""

    @pytest.mark.asyncio
    async def test_successful_completion(self, client, mock_request):
        """Should return ChatCompletionResponse on success"""
        from proxy.models.openai import ChatCompletionResponse

        # Mock successful response
        mock_response = Mock(spec=Response)
        mock_response.status_code = 200
        mock_response.json = Mock(return_value={
            "id": "chatcmpl-123",
            "object": "chat.completion",
            "created": 1234567890,
            "model": "kimi-k2-thinking",
            "choices": [{
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": "Hello! How can I help you today?"
                },
                "finish_reason": "stop"
            }],
            "usage": {
                "prompt_tokens": 10,
                "completion_tokens": 20,
                "total_tokens": 30
            }
        })

        with patch.object(client.client, "post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response

            response = await client.create_chat_completion(mock_request)

            assert response.id == "chatcmpl-123"
            assert response.model == "kimi-k2-thinking"
            assert len(response.choices) == 1
            assert response.choices[0].message.content == "Hello! How can I help you today?"
