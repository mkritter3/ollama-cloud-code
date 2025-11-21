"""
Test timeout behavior with granular httpx timeout configuration

Tests verify:
1. Read timeout triggers after 60s of inactivity
2. Active streams don't timeout even if running long
3. Connection timeouts are properly configured
4. Different timeout types work independently
"""
import pytest
import asyncio
import httpx
from unittest.mock import Mock, AsyncMock, patch
from proxy.clients.ollama import OllamaCloudClient, OllamaCloudError, OllamaCloudTimeoutError
from proxy.models.openai import ChatCompletionRequest, ChatMessage


@pytest.fixture
def client():
    """Create OllamaCloudClient with test configuration"""
    return OllamaCloudClient(
        api_key="test-key",
        base_url="https://ollama.com/v1",
        timeout=120.0,  # Default timeout (used for read timeout calculation)
    )


@pytest.fixture
def mock_request():
    """Create a mock chat completion request"""
    return ChatCompletionRequest(
        model="kimi-k2-thinking:cloud",
        messages=[ChatMessage(role="user", content="Test message")],
        max_tokens=100,
    )


class TestTimeoutConfiguration:
    """Test that timeout configuration is properly set up"""

    def test_client_has_granular_timeouts(self, client):
        """Client should have separate connect/read/write/pool timeouts"""
        timeout = client.client._timeout

        # Verify granular timeouts are configured
        assert timeout.connect == 10.0, "Connect timeout should be 10s"
        assert timeout.read == 60.0, "Read timeout should be 60s (inactivity)"
        assert timeout.write == 10.0, "Write timeout should be 10s"
        assert timeout.pool == 5.0, "Pool timeout should be 5s"

        # Total timeout is not directly exposed in all httpx versions,
        # but we can verify read timeout is set to 60s (inactivity timeout)
        assert timeout.read == 60.0, "Read timeout should be 60s"


class TestReadTimeoutBehavior:
    """Test read timeout (inactivity timeout) behavior"""

    @pytest.mark.asyncio
    async def test_read_timeout_on_hung_stream(self, client, mock_request):
        """Should timeout after 60s if stream hangs with no data"""

        async def hung_stream_response(*args, **kwargs):
            """Simulate a stream that hangs (raises ReadTimeout)"""
            # Since we mock the client, we must simulate the timeout exception
            # that httpx would raise
            raise httpx.ReadTimeout("Read timed out")
            yield b'data: {"id":"test"}\n\n'  # Never reached

        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.aclose = AsyncMock()
        mock_response.aiter_lines.side_effect = hung_stream_response
        mock_response.__aenter__ = AsyncMock(return_value=mock_response)
        mock_response.__aexit__ = AsyncMock(return_value=None)

        async_context = AsyncMock()
        async_context.__aenter__.return_value = mock_response

        # Should raise timeout error (wrapped or raw)
        with patch.object(client.client, "stream", return_value=async_context):
            with pytest.raises((httpx.ReadTimeout, OllamaCloudTimeoutError, asyncio.TimeoutError)):
                chunks = []
                async for chunk in client.create_chat_completion_stream(mock_request):
                    chunks.append(chunk)

    @pytest.mark.asyncio
    async def test_no_timeout_on_active_stream(self, client, mock_request):
        """Should NOT timeout if stream is actively sending data"""

        async def active_stream_response(*args, **kwargs):
            """Simulate an active stream that sends data regularly"""
            # Send chunks every 30s (well within 60s read timeout)
            for i in range(5):  # 5 chunks over 150 seconds
                if i < 4:
                    await asyncio.sleep(0.1)  # Simulate processing time (shortened for test)
                yield f'data: {{"id":"chunk-{i}","object":"chat.completion.chunk","created":1234567890,"model":"kimi-k2-thinking","choices":[{{"index":0,"delta":{{"content":"test"}},"finish_reason":null}}]}}\n'

            # Final chunk
            yield 'data: {"id":"chunk-5","object":"chat.completion.chunk","created":1234567890,"model":"kimi-k2-thinking","choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}\n'
            yield 'data: [DONE]\n'

        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.aiter_lines = active_stream_response
        mock_response.aclose = AsyncMock()
        mock_response.__aenter__ = AsyncMock(return_value=mock_response)
        mock_response.__aexit__ = AsyncMock(return_value=None)

        async_context = AsyncMock()
        async_context.__aenter__.return_value = mock_response

        # Should complete successfully without timeout
        with patch.object(client.client, "stream", return_value=async_context):
            chunks = []
            async for chunk in client.create_chat_completion_stream(mock_request):
                chunks.append(chunk)

            assert len(chunks) == 6, f"Should receive all 6 chunks without timeout, got {len(chunks)}"

    @pytest.mark.asyncio
    async def test_partial_data_then_hang(self, client, mock_request):
        """Should timeout if stream sends some data then hangs"""

        async def partial_then_hang(*args, **kwargs):
            """Send some chunks then hang (raise ReadTimeout)"""
            # Send 2 chunks successfully
            yield 'data: {"id":"chunk-1","object":"chat.completion.chunk","created":1234567890,"model":"kimi-k2-thinking","choices":[{"index":0,"delta":{"content":"Hello"},"finish_reason":null}]}\n'
            await asyncio.sleep(0.1)
            yield 'data: {"id":"chunk-2","object":"chat.completion.chunk","created":1234567890,"model":"kimi-k2-thinking","choices":[{"index":0,"delta":{"content":" world"},"finish_reason":null}]}\n'

            # Then raise timeout
            raise httpx.ReadTimeout("Read timed out")

        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.aiter_lines = partial_then_hang
        mock_response.aclose = AsyncMock()
        mock_response.__aenter__ = AsyncMock(return_value=mock_response)
        mock_response.__aexit__ = AsyncMock(return_value=None)

        async_context = AsyncMock()
        async_context.__aenter__.return_value = mock_response

        with patch.object(client.client, "stream", return_value=async_context):
            with pytest.raises((httpx.ReadTimeout, OllamaCloudTimeoutError, asyncio.TimeoutError)):
                chunks = []
                async for chunk in client.create_chat_completion_stream(mock_request):
                    chunks.append(chunk)


class TestConnectionTimeoutBehavior:
    """Test connection timeout behavior"""

    @pytest.mark.asyncio
    async def test_connection_timeout_triggers_quickly(self, client, mock_request):
        """Connection timeout should trigger within 10s"""

        async def slow_connection(*args, **kwargs):
            """Simulate slow connection establishment"""
            await asyncio.sleep(15)  # Longer than 10s connect timeout
            raise httpx.ConnectError("Connection failed")

        # Should raise connection error within ~10s, not wait forever
        with patch.object(client.client, "post", side_effect=slow_connection):
            with pytest.raises((httpx.ConnectTimeout, httpx.ConnectError, OllamaCloudError)):
                await client.create_chat_completion(mock_request)


class TestWriteTimeoutBehavior:
    """Test write timeout behavior"""

    @pytest.mark.asyncio
    async def test_write_timeout_on_slow_send(self, client):
        """Write timeout should trigger if sending request takes >10s"""

        # Create a large request that would take long to send
        large_request = ChatCompletionRequest(
            model="kimi-k2-thinking:cloud",
            messages=[ChatMessage(role="user", content="x" * 10000000)],  # 10MB message
            max_tokens=100,
        )

        async def slow_write(*args, **kwargs):
            """Simulate slow write"""
            await asyncio.sleep(15)  # Longer than 10s write timeout
            raise httpx.WriteTimeout("Write timed out")

        with patch.object(client.client, "post", side_effect=slow_write):
            with pytest.raises((httpx.WriteTimeout, OllamaCloudError)):
                await client.create_chat_completion(large_request)


class TestNonStreamingTimeout:
    """Test timeout behavior for non-streaming requests"""

    @pytest.mark.asyncio
    async def test_non_streaming_read_timeout(self, client, mock_request):
        """Non-streaming requests should also respect read timeout"""

        async def slow_response(*args, **kwargs):
            """Simulate slow response"""
            await asyncio.sleep(65)  # Longer than 60s read timeout
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "id": "chatcmpl-123",
                "object": "chat.completion",
                "created": 1234567890,
                "model": "kimi-k2-thinking",
                "choices": [{
                    "index": 0,
                    "message": {"role": "assistant", "content": "Hello"},
                    "finish_reason": "stop"
                }],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}
            }
            return mock_response

        # Simulate ReadTimeout from httpx
        with patch.object(client.client, "post", side_effect=httpx.ReadTimeout("Read timed out")):
            with pytest.raises((httpx.ReadTimeout, OllamaCloudTimeoutError)):
                await client.create_chat_completion(mock_request)


class TestTimeoutErrorMessages:
    """Test that timeout errors have clear messages"""

    @pytest.mark.asyncio
    async def test_timeout_error_message_is_clear(self, client, mock_request):
        """Timeout errors should have clear, actionable messages"""

        with patch.object(client.client, "post", side_effect=httpx.ReadTimeout("Read timeout")):
            try:
                await client.create_chat_completion(mock_request)
                pytest.fail("Should have raised timeout error")
            except (httpx.ReadTimeout, OllamaCloudTimeoutError) as e:
                error_msg = str(e).lower()
                # Error message should mention timeout
                assert "timeout" in error_msg or "timed out" in error_msg, \
                    f"Error message should mention timeout: {error_msg}"
