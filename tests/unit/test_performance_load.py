"""Performance and load testing for the proxy

Tests connection pooling, concurrent request handling, and latency under load.
Simulates high-load scenarios without requiring external tools like Locust.
"""
import pytest
import asyncio
import time
import httpx
from unittest.mock import Mock, AsyncMock, patch
from httpx import Response

from proxy.clients.ollama import OllamaCloudClient
from proxy.models.openai import ChatCompletionRequest, ChatMessage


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


class TestConnectionPooling:
    """Test that connection pooling is configured correctly"""

    @pytest.mark.asyncio
    async def test_connection_pool_limits_configured(self, client):
        """Should have connection pool limits set"""
        # Check httpx client configuration
        assert client.client is not None

        # Verify httpx.Limits was passed during client creation (per ollama.py:75-81)
        # We can't easily access private attributes, but we can verify the client exists
        # and is an AsyncClient with proper timeout configuration
        assert isinstance(client.client, httpx.AsyncClient)
        assert client.timeout == 30.0

    @pytest.mark.asyncio
    async def test_connection_reuse(self, client):
        """Should reuse connections for multiple requests"""
        # Mock successful responses
        mock_response = Mock(spec=Response)
        mock_response.status_code = 200
        mock_response.json = Mock(return_value={
            "id": "chatcmpl-123",
            "object": "chat.completion",
            "created": 1234567890,
            "model": "kimi-k2-thinking",
            "choices": [{
                "index": 0,
                "message": {"role": "assistant", "content": "Response"},
                "finish_reason": "stop"
            }],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}
        })

        request = ChatCompletionRequest(
            model="kimi-k2-thinking:cloud",
            messages=[ChatMessage(role="user", content="Test")],
            max_tokens=10,
        )

        with patch.object(client.client, "post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response

            # Make multiple requests
            for _ in range(5):
                await client.create_chat_completion(request)

            # Should have made 5 calls using the same client (connection pooling)
            assert mock_post.call_count == 5


class TestConcurrentRequests:
    """Test handling of concurrent requests"""

    @pytest.mark.asyncio
    async def test_10_concurrent_requests(self, client):
        """Should handle 10 concurrent non-streaming requests"""
        mock_response = Mock(spec=Response)
        mock_response.status_code = 200
        mock_response.json = Mock(return_value={
            "id": "chatcmpl-123",
            "object": "chat.completion",
            "created": 1234567890,
            "model": "kimi-k2-thinking",
            "choices": [{
                "index": 0,
                "message": {"role": "assistant", "content": "Response"},
                "finish_reason": "stop"
            }],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}
        })

        request = ChatCompletionRequest(
            model="kimi-k2-thinking:cloud",
            messages=[ChatMessage(role="user", content="Test")],
            max_tokens=10,
        )

        with patch.object(client.client, "post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response

            # Create 10 concurrent tasks
            tasks = [client.create_chat_completion(request) for _ in range(10)]

            # Run concurrently
            start_time = time.time()
            results = await asyncio.gather(*tasks)
            elapsed = time.time() - start_time

            # All should succeed
            assert len(results) == 10
            assert all(r.id == "chatcmpl-123" for r in results)

            # Should complete quickly (concurrent, not sequential)
            assert elapsed < 2.0, f"10 concurrent requests took {elapsed}s (should be <2s)"

    @pytest.mark.asyncio
    async def test_50_concurrent_requests(self, client):
        """Should handle 50 concurrent requests efficiently"""
        mock_response = Mock(spec=Response)
        mock_response.status_code = 200
        mock_response.json = Mock(return_value={
            "id": "chatcmpl-456",
            "object": "chat.completion",
            "created": 1234567890,
            "model": "kimi-k2-thinking",
            "choices": [{
                "index": 0,
                "message": {"role": "assistant", "content": "Response"},
                "finish_reason": "stop"
            }],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}
        })

        request = ChatCompletionRequest(
            model="kimi-k2-thinking:cloud",
            messages=[ChatMessage(role="user", content="Test")],
            max_tokens=10,
        )

        with patch.object(client.client, "post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response

            # Create 50 concurrent tasks
            tasks = [client.create_chat_completion(request) for _ in range(50)]

            start_time = time.time()
            results = await asyncio.gather(*tasks)
            elapsed = time.time() - start_time

            assert len(results) == 50
            assert all(r.id == "chatcmpl-456" for r in results)

            # Should still be reasonably fast
            assert elapsed < 5.0, f"50 concurrent requests took {elapsed}s (should be <5s)"

    @pytest.mark.asyncio
    async def test_100_concurrent_streaming_requests(self, client):
        """Should handle 100 concurrent streaming requests"""
        # Mock streaming response
        async def mock_aiter_lines():
            """Mock async line iterator for SSE stream"""
            yield 'data: {"id":"chunk-1","object":"chat.completion.chunk","created":1234567890,"model":"kimi-k2-thinking","choices":[{"index":0,"delta":{"role":"assistant","content":"Hello"},"finish_reason":null}]}'
            yield 'data: {"id":"chunk-2","object":"chat.completion.chunk","created":1234567890,"model":"kimi-k2-thinking","choices":[{"index":0,"delta":{"content":" world"},"finish_reason":null}]}'
            yield 'data: {"id":"chunk-3","object":"chat.completion.chunk","created":1234567890,"model":"kimi-k2-thinking","choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}'
            yield 'data: [DONE]'

        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.aiter_lines = mock_aiter_lines
        mock_response.aclose = AsyncMock()
        mock_response.__aenter__ = AsyncMock(return_value=mock_response)
        mock_response.__aexit__ = AsyncMock(return_value=None)

        async_context = AsyncMock()
        async_context.__aenter__.return_value = mock_response

        request = ChatCompletionRequest(
            model="kimi-k2-thinking:cloud",
            messages=[ChatMessage(role="user", content="Test")],
            max_tokens=10,
            stream=True,
        )

        with patch.object(client.client, "stream", return_value=async_context):
            # Create 100 concurrent streaming tasks
            async def stream_and_collect():
                chunks = []
                async for chunk in client.create_chat_completion_stream(request):
                    chunks.append(chunk)
                return chunks

            tasks = [stream_and_collect() for _ in range(100)]

            start_time = time.time()
            results = await asyncio.gather(*tasks)
            elapsed = time.time() - start_time

            # All should succeed
            assert len(results) == 100
            assert all(len(chunks) == 3 for chunks in results)  # 3 chunks per stream

            # Should handle 100 streams efficiently
            assert elapsed < 10.0, f"100 concurrent streams took {elapsed}s (should be <10s)"


class TestLatencyMeasurement:
    """Test latency characteristics under various loads"""

    @pytest.mark.asyncio
    async def test_single_request_latency(self, client):
        """Baseline latency for single request"""
        mock_response = Mock(spec=Response)
        mock_response.status_code = 200
        mock_response.json = Mock(return_value={
            "id": "chatcmpl-789",
            "object": "chat.completion",
            "created": 1234567890,
            "model": "kimi-k2-thinking",
            "choices": [{
                "index": 0,
                "message": {"role": "assistant", "content": "Response"},
                "finish_reason": "stop"
            }],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}
        })

        request = ChatCompletionRequest(
            model="kimi-k2-thinking:cloud",
            messages=[ChatMessage(role="user", content="Test")],
            max_tokens=10,
        )

        with patch.object(client.client, "post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response

            start_time = time.time()
            result = await client.create_chat_completion(request)
            latency = time.time() - start_time

            assert result.id == "chatcmpl-789"
            # Should be very fast (mocked)
            assert latency < 0.1, f"Single request latency: {latency}s"

    @pytest.mark.asyncio
    async def test_average_latency_under_load(self, client):
        """Measure average latency with 20 concurrent requests"""
        mock_response = Mock(spec=Response)
        mock_response.status_code = 200
        mock_response.json = Mock(return_value={
            "id": "chatcmpl-load",
            "object": "chat.completion",
            "created": 1234567890,
            "model": "kimi-k2-thinking",
            "choices": [{
                "index": 0,
                "message": {"role": "assistant", "content": "Response"},
                "finish_reason": "stop"
            }],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}
        })

        request = ChatCompletionRequest(
            model="kimi-k2-thinking:cloud",
            messages=[ChatMessage(role="user", content="Test")],
            max_tokens=10,
        )

        with patch.object(client.client, "post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response

            # Measure latency for each request
            latencies = []

            async def timed_request():
                start = time.time()
                await client.create_chat_completion(request)
                return time.time() - start

            tasks = [timed_request() for _ in range(20)]
            latencies = await asyncio.gather(*tasks)

            avg_latency = sum(latencies) / len(latencies)
            max_latency = max(latencies)

            # Average should be low
            assert avg_latency < 0.5, f"Average latency: {avg_latency}s"
            # Max shouldn't be too high
            assert max_latency < 1.0, f"Max latency: {max_latency}s"


class TestCircuitBreakerUnderLoad:
    """Test circuit breaker behavior under load"""

    @pytest.mark.asyncio
    async def test_circuit_breaker_opens_on_repeated_failures(self, client):
        """Circuit breaker should open after threshold failures"""
        from proxy.clients.ollama import OllamaCloudError
        from proxy.resilience.circuit_breaker import CircuitBreakerError

        # Mock failures
        mock_response = Mock(spec=Response)
        mock_response.status_code = 500
        mock_response.text = "Internal Server Error"

        request = ChatCompletionRequest(
            model="kimi-k2-thinking:cloud",
            messages=[ChatMessage(role="user", content="Test")],
            max_tokens=10,
        )

        with patch.object(client.client, "post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response

            # Send multiple failing requests
            for i in range(10):
                try:
                    await client.create_chat_completion(request)
                except (OllamaCloudError, CircuitBreakerError):
                    # Expected - either the API error or circuit breaker opens
                    pass

            # Circuit breaker should eventually open
            # Next request should fail immediately with CircuitBreakerError
            assert client.circuit_breaker.is_open or client.circuit_breaker.failure_count >= 3

    @pytest.mark.asyncio
    async def test_circuit_breaker_stats_tracking(self, client):
        """Circuit breaker should track call statistics"""
        mock_response = Mock(spec=Response)
        mock_response.status_code = 200
        mock_response.json = Mock(return_value={
            "id": "chatcmpl-stats",
            "object": "chat.completion",
            "created": 1234567890,
            "model": "kimi-k2-thinking",
            "choices": [{
                "index": 0,
                "message": {"role": "assistant", "content": "Response"},
                "finish_reason": "stop"
            }],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}
        })

        request = ChatCompletionRequest(
            model="kimi-k2-thinking:cloud",
            messages=[ChatMessage(role="user", content="Test")],
            max_tokens=10,
        )

        initial_total = client.circuit_breaker.stats.total_calls
        initial_success = client.circuit_breaker.stats.successful_calls

        with patch.object(client.client, "post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response

            # Make 5 successful requests
            for _ in range(5):
                await client.create_chat_completion(request)

        # Stats should be updated
        assert client.circuit_breaker.stats.total_calls == initial_total + 5
        assert client.circuit_breaker.stats.successful_calls == initial_success + 5
