"""Edge case tests for proxy translation logic

Based on consensus recommendations from Grok 4 and Gemini 2.5 Pro.
These tests target critical edge cases that could cause production failures.
"""
import pytest
import httpx
import json

BASE_URL = "http://localhost:8000"
MODEL = "kimi-k2-thinking:cloud"


class TestMalformedInputs:
    """Test handling of malformed or unusual inputs"""

    @pytest.mark.asyncio
    async def test_empty_messages_list(self):
        """Test request with empty messages array"""
        async with httpx.AsyncClient(base_url=BASE_URL, timeout=60.0) as client:
            response = await client.post(
                "/v1/messages",
                json={
                    "model": MODEL,
                    "messages": [],
                    "max_tokens": 10
                }
            )

        # Should return validation error (400 or 422)
        assert response.status_code in [400, 422]

    @pytest.mark.asyncio
    async def test_message_with_empty_content(self):
        """Test message with empty string content"""
        async with httpx.AsyncClient(base_url=BASE_URL, timeout=60.0) as client:
            response = await client.post(
                "/v1/messages",
                json={
                    "model": MODEL,
                    "messages": [{"role": "user", "content": ""}],
                    "max_tokens": 10
                }
            )

        # Should either reject or handle gracefully
        assert response.status_code in [200, 422, 400]

    @pytest.mark.asyncio
    async def test_missing_required_fields(self):
        """Test request missing required fields"""
        async with httpx.AsyncClient(base_url=BASE_URL, timeout=60.0) as client:
            # Missing max_tokens - Ollama actually allows this, defaults to reasonable value
            response = await client.post(
                "/v1/messages",
                json={
                    "model": MODEL,
                    "messages": [{"role": "user", "content": "Hi"}]
                }
            )

        # Ollama allows missing max_tokens, so this might succeed
        assert response.status_code in [200, 422]

    @pytest.mark.asyncio
    async def test_boundary_max_tokens_zero(self):
        """Test max_tokens=0 boundary condition"""
        async with httpx.AsyncClient(base_url=BASE_URL, timeout=60.0) as client:
            response = await client.post(
                "/v1/messages",
                json={
                    "model": MODEL,
                    "messages": [{"role": "user", "content": "Hi"}],
                    "max_tokens": 0
                }
            )

        # Ollama may accept 0 and return empty response, or reject it
        assert response.status_code in [200, 400, 422]

    @pytest.mark.asyncio
    async def test_boundary_max_tokens_very_large(self):
        """Test max_tokens with very large value"""
        async with httpx.AsyncClient(base_url=BASE_URL, timeout=60.0) as client:
            response = await client.post(
                "/v1/messages",
                json={
                    "model": MODEL,
                    "messages": [{"role": "user", "content": "Hi"}],
                    "max_tokens": 999999
                }
            )

        # Should either accept or enforce maximum
        assert response.status_code in [200, 400, 422]


class TestComplexMessageContent:
    """Test complex message content scenarios"""

    @pytest.mark.asyncio
    async def test_mixed_text_and_tool_result_blocks(self):
        """Test user message with both text and tool result blocks"""
        async with httpx.AsyncClient(base_url=BASE_URL, timeout=60.0) as client:
            response = await client.post(
                "/v1/messages",
                json={
                    "model": MODEL,
                    "messages": [
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": "Here's the result:"},
                                {
                                    "type": "tool_result",
                                    "tool_use_id": "tool_123",
                                    "content": "Result data"
                                }
                            ]
                        }
                    ],
                    "max_tokens": 20
                }
            )

        assert response.status_code == 200
        data = response.json()
        assert data["type"] == "message"

    @pytest.mark.asyncio
    async def test_tool_result_with_list_content(self):
        """Test ToolResultContent with list of TextContent objects"""
        async with httpx.AsyncClient(base_url=BASE_URL, timeout=60.0) as client:
            response = await client.post(
                "/v1/messages",
                json={
                    "model": MODEL,
                    "messages": [
                        {
                            "role": "user",
                            "content": [
                                {
                                    "type": "tool_result",
                                    "tool_use_id": "tool_456",
                                    "content": [
                                        {"type": "text", "text": "Part 1"},
                                        {"type": "text", "text": "Part 2"}
                                    ]
                                }
                            ]
                        }
                    ],
                    "max_tokens": 20
                }
            )

        # This tests the fix we made for Pydantic model serialization
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_tool_result_with_json_string(self):
        """Test ToolResultContent with JSON string content (proper API usage)"""
        async with httpx.AsyncClient(base_url=BASE_URL, timeout=60.0) as client:
            response = await client.post(
                "/v1/messages",
                json={
                    "model": MODEL,
                    "messages": [
                        {
                            "role": "user",
                            "content": [
                                {
                                    "type": "tool_result",
                                    "tool_use_id": "tool_789",
                                    "content": json.dumps({"key": "value", "number": 42})
                                }
                            ]
                        }
                    ],
                    "max_tokens": 20
                }
            )

        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_multiple_tool_calls_in_response(self):
        """Test assistant message with multiple tool calls"""
        async with httpx.AsyncClient(base_url=BASE_URL, timeout=60.0) as client:
            # First, make a request that triggers tools
            response = await client.post(
                "/v1/messages",
                json={
                    "model": MODEL,
                    "messages": [
                        {"role": "user", "content": "What's the weather in SF and NYC?"}
                    ],
                    "max_tokens": 100,
                    "tools": [
                        {
                            "name": "get_weather",
                            "description": "Get weather for a location",
                            "input_schema": {
                                "type": "object",
                                "properties": {
                                    "location": {"type": "string"}
                                },
                                "required": ["location"]
                            }
                        }
                    ]
                }
            )

        # Just verify it doesn't crash - actual tool calls depend on model behavior
        assert response.status_code == 200


class TestToolResultSerialization:
    """Test various ToolResultContent serialization scenarios"""

    @pytest.mark.asyncio
    async def test_tool_result_plain_string(self):
        """Test tool result with plain string content"""
        async with httpx.AsyncClient(base_url=BASE_URL, timeout=60.0) as client:
            response = await client.post(
                "/v1/messages",
                json={
                    "model": MODEL,
                    "messages": [
                        {
                            "role": "user",
                            "content": [
                                {
                                    "type": "tool_result",
                                    "tool_use_id": "test_1",
                                    "content": "Simple string result"
                                }
                            ]
                        }
                    ],
                    "max_tokens": 20
                }
            )

        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_tool_result_with_error(self):
        """Test tool result with is_error flag"""
        async with httpx.AsyncClient(base_url=BASE_URL, timeout=60.0) as client:
            response = await client.post(
                "/v1/messages",
                json={
                    "model": MODEL,
                    "messages": [
                        {
                            "role": "user",
                            "content": [
                                {
                                    "type": "tool_result",
                                    "tool_use_id": "test_2",
                                    "content": "Error occurred",
                                    "is_error": True
                                }
                            ]
                        }
                    ],
                    "max_tokens": 20
                }
            )

        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_tool_result_nested_json(self):
        """Test tool result with deeply nested JSON structure"""
        async with httpx.AsyncClient(base_url=BASE_URL, timeout=60.0) as client:
            # Properly serialize nested structure to JSON string
            nested_data = {
                "level1": {
                    "level2": {
                        "level3": ["a", "b", "c"],
                        "data": {"x": 1, "y": 2}
                    }
                }
            }

            response = await client.post(
                "/v1/messages",
                json={
                    "model": MODEL,
                    "messages": [
                        {
                            "role": "user",
                            "content": [
                                {
                                    "type": "tool_result",
                                    "tool_use_id": "test_3",
                                    "content": json.dumps(nested_data)
                                }
                            ]
                        }
                    ],
                    "max_tokens": 20
                }
            )

        assert response.status_code == 200


class TestBoundaryConditions:
    """Test boundary conditions and limits"""

    @pytest.mark.asyncio
    async def test_very_long_message(self):
        """Test message with very long content"""
        long_text = "word " * 10000  # ~50KB text

        async with httpx.AsyncClient(base_url=BASE_URL, timeout=60.0) as client:
            response = await client.post(
                "/v1/messages",
                json={
                    "model": MODEL,
                    "messages": [{"role": "user", "content": long_text}],
                    "max_tokens": 10
                }
            )

        # Should handle or reject gracefully
        assert response.status_code in [200, 400, 413, 422]

    @pytest.mark.asyncio
    async def test_many_messages_in_conversation(self):
        """Test conversation with many turns"""
        messages = []
        for i in range(50):
            role = "user" if i % 2 == 0 else "assistant"
            messages.append({
                "role": role,
                "content": f"Message {i}"
            })

        async with httpx.AsyncClient(base_url=BASE_URL, timeout=60.0) as client:
            response = await client.post(
                "/v1/messages",
                json={
                    "model": MODEL,
                    "messages": messages,
                    "max_tokens": 10
                }
            )

        # Should handle multi-turn conversations
        assert response.status_code in [200, 400, 422]

    @pytest.mark.asyncio
    async def test_unicode_and_special_characters(self):
        """Test message with unicode and special characters"""
        special_text = "Hello 世界 🌍 café ñ é à ü \n\t\r special chars: <>{}[]"

        async with httpx.AsyncClient(base_url=BASE_URL, timeout=60.0) as client:
            response = await client.post(
                "/v1/messages",
                json={
                    "model": MODEL,
                    "messages": [{"role": "user", "content": special_text}],
                    "max_tokens": 20
                }
            )

        assert response.status_code == 200
        data = response.json()
        assert data["type"] == "message"
