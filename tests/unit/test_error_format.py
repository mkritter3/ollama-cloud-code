"""
Test error response format matches Anthropic API specification

Tests verify that all error responses follow the Anthropic format:
{
  "type": "error",
  "error": {
    "type": "error_type",
    "message": "error message"
  }
}

This ensures Claude Code properly parses errors instead of showing
"No assistant messages found".
"""
import pytest
import json
from unittest.mock import Mock, AsyncMock, patch
from fastapi import HTTPException
from proxy.handlers.messages import handle_messages_request
from proxy.models.anthropic import MessagesRequest, Message, TextContent
from proxy.clients.ollama import (
    OllamaCloudClient,
    OllamaCloudError,
    OllamaCloudRateLimitError,
    OllamaCloudTimeoutError,
)


@pytest.fixture
def ollama_client():
    """Create mock Ollama client"""
    return OllamaCloudClient(
        api_key="test-key",
        base_url="https://ollama.com/v1",
    )


@pytest.fixture
def messages_request():
    """Create a valid Anthropic messages request"""
    return MessagesRequest(
        model="claude-3-5-sonnet-20241022",
        max_tokens=100,
        messages=[
            Message(
                role="user",
                content=[TextContent(type="text", text="Hello")]
            )
        ]
    )


class TestRateLimitErrorFormat:
    """Test rate limit error responses follow Anthropic format"""

    @pytest.mark.asyncio
    async def test_rate_limit_error_format(self, ollama_client, messages_request):
        """Rate limit errors should return Anthropic error format"""

        # Mock Ollama client to raise rate limit error
        with patch.object(
            ollama_client,
            "create_chat_completion",
            side_effect=OllamaCloudRateLimitError("Rate limit exceeded. Retry after 60 seconds.")
        ):
            try:
                await handle_messages_request(messages_request, ollama_client)
                pytest.fail("Should have raised HTTPException")
            except HTTPException as e:
                # Verify status code
                assert e.status_code == 429, "Should return 429 for rate limit"

                # Verify response format
                detail = e.detail
                assert isinstance(detail, dict), "Detail should be a dict, not string"
                assert detail["type"] == "error", "Should have type: error"
                assert "error" in detail, "Should have error object"
                assert detail["error"]["type"] == "rate_limit_error", \
                    "Error type should be rate_limit_error"
                assert "message" in detail["error"], "Should have error message"
                assert "rate limit" in detail["error"]["message"].lower(), \
                    "Message should mention rate limit"

    @pytest.mark.asyncio
    async def test_rate_limit_error_message_preserved(self, ollama_client, messages_request):
        """Rate limit error message should be preserved in response"""

        error_msg = "Rate limit exceeded. Retry after 60 seconds."

        with patch.object(
            ollama_client,
            "create_chat_completion",
            side_effect=OllamaCloudRateLimitError(error_msg)
        ):
            try:
                await handle_messages_request(messages_request, ollama_client)
                pytest.fail("Should have raised HTTPException")
            except HTTPException as e:
                assert error_msg in e.detail["error"]["message"], \
                    "Original error message should be preserved"


class TestTimeoutErrorFormat:
    """Test timeout error responses follow Anthropic format"""

    @pytest.mark.asyncio
    async def test_timeout_error_format(self, ollama_client, messages_request):
        """Timeout errors should return Anthropic error format"""

        with patch.object(
            ollama_client,
            "create_chat_completion",
            side_effect=OllamaCloudTimeoutError("Request timed out after 60 seconds")
        ):
            try:
                await handle_messages_request(messages_request, ollama_client)
                pytest.fail("Should have raised HTTPException")
            except HTTPException as e:
                # Verify status code
                assert e.status_code == 504, "Should return 504 for timeout"

                # Verify response format
                detail = e.detail
                assert isinstance(detail, dict), "Detail should be a dict"
                assert detail["type"] == "error"
                assert detail["error"]["type"] == "timeout_error", \
                    "Error type should be timeout_error"
                msg = detail["error"]["message"].lower()
                assert "timeout" in msg or "timed out" in msg, \
                    "Message should mention timeout or timed out"


class TestAPIErrorFormat:
    """Test API error responses follow Anthropic format"""

    @pytest.mark.asyncio
    async def test_generic_api_error_format(self, ollama_client, messages_request):
        """Generic Ollama Cloud errors should return Anthropic error format"""

        with patch.object(
            ollama_client,
            "create_chat_completion",
            side_effect=OllamaCloudError("Unexpected API error")
        ):
            try:
                await handle_messages_request(messages_request, ollama_client)
                pytest.fail("Should have raised HTTPException")
            except HTTPException as e:
                # Verify status code
                assert e.status_code == 502, "Should return 502 for API error"

                # Verify response format
                detail = e.detail
                assert isinstance(detail, dict), "Detail should be a dict"
                assert detail["type"] == "error"
                assert detail["error"]["type"] == "api_error", \
                    "Error type should be api_error"
                assert "message" in detail["error"]


class TestValidationErrorFormat:
    """Test validation error responses follow Anthropic format"""

    @pytest.mark.asyncio
    async def test_translation_error_format(self, ollama_client, messages_request):
        """Translation/validation errors should return Anthropic error format"""

        # Mock translate_request to raise ValueError
        with patch(
            "proxy.handlers.messages.translate_request",
            side_effect=ValueError("Invalid message format")
        ):
            try:
                await handle_messages_request(messages_request, ollama_client)
                pytest.fail("Should have raised HTTPException")
            except HTTPException as e:
                # Verify status code
                assert e.status_code == 400, "Should return 400 for validation error"

                # Verify response format
                detail = e.detail
                assert isinstance(detail, dict), "Detail should be a dict"
                assert detail["type"] == "error"
                assert detail["error"]["type"] == "invalid_request_error", \
                    "Error type should be invalid_request_error"
                assert "Invalid request format" in detail["error"]["message"]


class TestInternalErrorFormat:
    """Test internal server error responses follow Anthropic format"""

    @pytest.mark.asyncio
    async def test_internal_error_format(self, ollama_client, messages_request):
        """Internal errors should return Anthropic error format"""

        # Mock to raise unexpected exception
        with patch(
            "proxy.handlers.messages.translate_request",
            side_effect=RuntimeError("Unexpected internal error")
        ):
            try:
                await handle_messages_request(messages_request, ollama_client)
                pytest.fail("Should have raised HTTPException")
            except HTTPException as e:
                # Verify status code
                assert e.status_code == 500, "Should return 500 for internal error"

                # Verify response format
                detail = e.detail
                assert isinstance(detail, dict), "Detail should be a dict"
                assert detail["type"] == "error"
                assert detail["error"]["type"] == "api_error", \
                    "Error type should be api_error"
                assert "Internal server error" in detail["error"]["message"], \
                    "Should have generic error message (not leak internals)"


class TestStreamingErrorFormat:
    """Test streaming error responses follow Anthropic SSE format"""

    @pytest.mark.asyncio
    async def test_streaming_error_sse_format(self, ollama_client):
        """Streaming errors should be valid SSE events with Anthropic format"""

        streaming_request = MessagesRequest(
            model="claude-3-5-sonnet-20241022",
            max_tokens=100,
            stream=True,
            messages=[
                Message(
                    role="user",
                    content=[TextContent(type="text", text="Hello")]
                )
            ]
        )

        # Mock streaming to raise error
        with patch.object(
            ollama_client,
            "create_chat_completion_stream",
            side_effect=OllamaCloudError("Streaming error occurred")
        ):
            response = await handle_messages_request(streaming_request, ollama_client)

            # Collect SSE events
            events = []
            async for event in response.body_iterator:
                events.append(event)

            # Ensure we handle both bytes and strings (StreamingResponse yields bytes)
            error_events = []
            for e in events:
                if isinstance(e, bytes):
                    e = e.decode()
                if "event: error" in e:
                    error_events.append(e)

            assert len(error_events) > 0, "Should have error event"

            # Parse error event
            error_event = error_events[0]
            assert "event: error" in error_event, "Should have error event type"

            # Extract data line
            data_lines = [line for line in error_event.split('\n') if line.startswith('data:')]
            assert len(data_lines) > 0, "Should have data line"

            data_json = data_lines[0][5:].strip()  # Remove "data:" prefix
            data = json.loads(data_json)

            # Verify Anthropic error format in SSE
            assert data["type"] == "error", "SSE error should have type: error"
            assert "error" in data, "SSE error should have error object"
            assert "type" in data["error"], "SSE error should have error type"
            assert "message" in data["error"], "SSE error should have error message"

    @pytest.mark.asyncio
    async def test_streaming_error_escapes_quotes(self, ollama_client):
        """Streaming errors should properly escape quotes in JSON"""

        streaming_request = MessagesRequest(
            model="claude-3-5-sonnet-20241022",
            max_tokens=100,
            stream=True,
            messages=[
                Message(
                    role="user",
                    content=[TextContent(type="text", text="Hello")]
                )
            ]
        )

        # Mock streaming to raise error with quotes
        error_with_quotes = 'Error: "something" failed'

        with patch.object(
            ollama_client,
            "create_chat_completion_stream",
            side_effect=OllamaCloudError(error_with_quotes)
        ):
            response = await handle_messages_request(streaming_request, ollama_client)

            # Collect SSE events
            events = []
            async for event in response.body_iterator:
                events.append(event)

            error_events = []
            for e in events:
                if isinstance(e, bytes):
                    e = e.decode()
                if "event: error" in e:
                    error_events.append(e)
            assert len(error_events) > 0, "Should have error event"

            error_event = error_events[0]
            data_lines = [line for line in error_event.split('\n') if line.startswith('data:')]
            data_json = data_lines[0][5:].strip()

            # Should be valid JSON (quotes properly escaped)
            data = json.loads(data_json)
            assert "something" in data["error"]["message"], \
                "Error message should be properly escaped and parseable"


class TestErrorFormatConsistency:
    """Test that all error formats are consistent"""

    @pytest.mark.asyncio
    async def test_all_errors_have_same_structure(self, ollama_client, messages_request):
        """All error types should have the same top-level structure"""

        error_scenarios = [
            (OllamaCloudRateLimitError("Rate limit"), 429),
            (OllamaCloudTimeoutError("Timeout"), 504),
            (OllamaCloudError("API error"), 502),
            (ValueError("Validation error"), 400),
        ]

        for error, expected_status in error_scenarios:
            if isinstance(error, ValueError):
                patch_target = "proxy.handlers.messages.translate_request"
            else:
                patch_target = f"{ollama_client.__class__.__module__}.{ollama_client.__class__.__name__}.create_chat_completion"

            with patch(patch_target, side_effect=error):
                try:
                    await handle_messages_request(messages_request, ollama_client)
                    pytest.fail(f"Should have raised HTTPException for {error}")
                except HTTPException as e:
                    detail = e.detail
                    # All should have same structure
                    assert "type" in detail, f"Missing 'type' in {error}"
                    assert detail["type"] == "error", f"Wrong 'type' in {error}"
                    assert "error" in detail, f"Missing 'error' object in {error}"
                    assert "type" in detail["error"], f"Missing error.type in {error}"
                    assert "message" in detail["error"], f"Missing error.message in {error}"

    def test_error_types_are_valid_anthropic_types(self):
        """Error types should match Anthropic API specification"""

        valid_error_types = {
            "rate_limit_error",
            "timeout_error",
            "api_error",
            "invalid_request_error",
        }

        # This test documents the error types we use
        # If we add new error types, they should be documented here
        assert len(valid_error_types) > 0, "Should have valid error types defined"
