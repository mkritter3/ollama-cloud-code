"""Unit tests for streaming tool call translation

Tests the complete streaming tool calling flow:
1. Tool call assembly from fragmented chunks
2. JSON validation and error recovery
3. Multiple tool calls in single response
4. Edge cases (malformed JSON, missing fields, etc.)
"""
import json
import pytest
from typing import AsyncIterator

from proxy.models.openai import (
    ChatCompletionChunk,
    ChatCompletionStreamChoice,
    ChatCompletionChunkDelta,
)
from proxy.translation.streaming import translate_stream, StreamingState


class TestStreamingToolCalls:
    """Test streaming tool call translation and validation"""

    @pytest.mark.asyncio
    async def test_simple_tool_call_streaming(self):
        """Test basic tool call across multiple chunks"""
        chunks = [
            # Chunk 1: Tool call starts with ID and name
            ChatCompletionChunk(
                id="chatcmpl-123",
                created=1234567890,
                model="kimi-k2",
                choices=[
                    ChatCompletionStreamChoice(
                        index=0,
                        delta=ChatCompletionChunkDelta(
                            tool_calls=[
                                {
                                    "index": 0,
                                    "id": "call_abc123",
                                    "type": "function",
                                    "function": {"name": "get_weather", "arguments": ""}
                                }
                            ]
                        ),
                        finish_reason=None
                    )
                ]
            ),
            # Chunk 2: Partial JSON arguments
            ChatCompletionChunk(
                id="chatcmpl-123",
                created=1234567890,
                model="kimi-k2",
                choices=[
                    ChatCompletionStreamChoice(
                        index=0,
                        delta=ChatCompletionChunkDelta(
                            tool_calls=[
                                {
                                    "index": 0,
                                    "id": "call_abc123",
                                    "function": {"arguments": '{"location": "'}
                                }
                            ]
                        ),
                        finish_reason=None
                    )
                ]
            ),
            # Chunk 3: Continue JSON
            ChatCompletionChunk(
                id="chatcmpl-123",
                created=1234567890,
                model="kimi-k2",
                choices=[
                    ChatCompletionStreamChoice(
                        index=0,
                        delta=ChatCompletionChunkDelta(
                            tool_calls=[
                                {
                                    "index": 0,
                                    "id": "call_abc123",
                                    "function": {"arguments": 'San Francisco"}'}
                                }
                            ]
                        ),
                        finish_reason=None
                    )
                ]
            ),
            # Chunk 4: Finish
            ChatCompletionChunk(
                id="chatcmpl-123",
                created=1234567890,
                model="kimi-k2",
                choices=[
                    ChatCompletionStreamChoice(
                        index=0,
                        delta=ChatCompletionChunkDelta(),
                        finish_reason="tool_calls"
                    )
                ]
            ),
        ]

        async def mock_stream() -> AsyncIterator[ChatCompletionChunk]:
            for chunk in chunks:
                yield chunk

        events = []
        async for event_str in translate_stream(mock_stream(), "kimi-k2"):
            # Parse SSE format
            lines = event_str.strip().split("\n")
            event_type = lines[0].replace("event: ", "")
            data = json.loads(lines[1].replace("data: ", ""))
            events.append((event_type, data))

        # Verify event sequence
        assert len(events) >= 5  # message_start, content_block_start, delta(s), stop, message_delta, message_stop

        # Check message_start
        assert events[0][0] == "message_start"
        assert events[0][1]["type"] == "message_start"

        # Check content_block_start for tool_use
        content_start_events = [e for e in events if e[0] == "content_block_start"]
        assert len(content_start_events) == 1
        assert content_start_events[0][1]["content_block"]["type"] == "tool_use"
        assert content_start_events[0][1]["content_block"]["name"] == "get_weather"
        assert content_start_events[0][1]["content_block"]["id"] == "call_abc123"

        # Check input_json_delta events
        delta_events = [e for e in events if e[0] == "content_block_delta"]
        assert len(delta_events) >= 2  # At least 2 JSON chunks

        # Reconstruct full JSON from deltas
        full_json = ""
        for event_type, data in delta_events:
            if data["delta"]["type"] == "input_json_delta":
                full_json += data["delta"]["partial_json"]

        # Verify JSON is valid and complete
        parsed = json.loads(full_json)
        assert parsed == {"location": "San Francisco"}

        # Check content_block_stop
        stop_events = [e for e in events if e[0] == "content_block_stop"]
        assert len(stop_events) == 1

        # Check message_delta with tool_use stop_reason
        message_delta_events = [e for e in events if e[0] == "message_delta"]
        assert len(message_delta_events) == 1
        assert message_delta_events[0][1]["delta"]["stop_reason"] == "tool_use"

    @pytest.mark.asyncio
    async def test_malformed_json_error_recovery(self):
        """Test error recovery when tool call JSON is malformed"""
        chunks = [
            # Chunk 1: Tool call with name
            ChatCompletionChunk(
                id="chatcmpl-123",
                created=1234567890,
                model="kimi-k2",
                choices=[
                    ChatCompletionStreamChoice(
                        index=0,
                        delta=ChatCompletionChunkDelta(
                            tool_calls=[
                                {
                                    "index": 0,
                                    "id": "call_bad",
                                    "type": "function",
                                    "function": {"name": "bad_tool", "arguments": ""}
                                }
                            ]
                        ),
                        finish_reason=None
                    )
                ]
            ),
            # Chunk 2: Malformed JSON (missing closing brace)
            ChatCompletionChunk(
                id="chatcmpl-123",
                created=1234567890,
                model="kimi-k2",
                choices=[
                    ChatCompletionStreamChoice(
                        index=0,
                        delta=ChatCompletionChunkDelta(
                            tool_calls=[
                                {
                                    "index": 0,
                                    "id": "call_bad",
                                    "function": {"arguments": '{"param": "value"'}  # Missing }
                                }
                            ]
                        ),
                        finish_reason=None
                    )
                ]
            ),
            # Chunk 3: Finish
            ChatCompletionChunk(
                id="chatcmpl-123",
                created=1234567890,
                model="kimi-k2",
                choices=[
                    ChatCompletionStreamChoice(
                        index=0,
                        delta=ChatCompletionChunkDelta(),
                        finish_reason="tool_calls"
                    )
                ]
            ),
        ]

        async def mock_stream() -> AsyncIterator[ChatCompletionChunk]:
            for chunk in chunks:
                yield chunk

        events = []
        async for event_str in translate_stream(mock_stream(), "kimi-k2"):
            lines = event_str.strip().split("\n")
            event_type = lines[0].replace("event: ", "")
            data = json.loads(lines[1].replace("data: ", ""))
            events.append((event_type, data))

        # Should NOT emit error event for malformed JSON (relaxed validation)
        error_events = [e for e in events if e[0] == "error"]
        assert len(error_events) == 0
        
        # Should still finish the stream
        stop_events = [e for e in events if e[0] == "message_stop"]
        assert len(stop_events) == 1
        assert "Invalid JSON" in error_events[0][1]["error"]["message"]

    @pytest.mark.asyncio
    async def test_multiple_tool_calls(self):
        """Test multiple tool calls in single streaming response"""
        chunks = [
            # Tool 1: get_weather
            ChatCompletionChunk(
                id="chatcmpl-123",
                created=1234567890,
                model="kimi-k2",
                choices=[
                    ChatCompletionStreamChoice(
                        index=0,
                        delta=ChatCompletionChunkDelta(
                            tool_calls=[
                                {
                                    "index": 0,
                                    "id": "call_weather",
                                    "type": "function",
                                    "function": {"name": "get_weather", "arguments": '{"loc": "NYC"}'}
                                }
                            ]
                        ),
                        finish_reason=None
                    )
                ]
            ),
            # Tool 2: get_time
            ChatCompletionChunk(
                id="chatcmpl-123",
                created=1234567890,
                model="kimi-k2",
                choices=[
                    ChatCompletionStreamChoice(
                        index=0,
                        delta=ChatCompletionChunkDelta(
                            tool_calls=[
                                {
                                    "index": 1,
                                    "id": "call_time",
                                    "type": "function",
                                    "function": {"name": "get_time", "arguments": '{}'}
                                }
                            ]
                        ),
                        finish_reason=None
                    )
                ]
            ),
            # Finish
            ChatCompletionChunk(
                id="chatcmpl-123",
                created=1234567890,
                model="kimi-k2",
                choices=[
                    ChatCompletionStreamChoice(
                        index=0,
                        delta=ChatCompletionChunkDelta(),
                        finish_reason="tool_calls"
                    )
                ]
            ),
        ]

        async def mock_stream() -> AsyncIterator[ChatCompletionChunk]:
            for chunk in chunks:
                yield chunk

        events = []
        async for event_str in translate_stream(mock_stream(), "kimi-k2"):
            lines = event_str.strip().split("\n")
            event_type = lines[0].replace("event: ", "")
            data = json.loads(lines[1].replace("data: ", ""))
            events.append((event_type, data))

        # Should have 2 content_block_start events (one for each tool)
        content_starts = [e for e in events if e[0] == "content_block_start"]
        assert len(content_starts) == 2

        tool_names = [e[1]["content_block"]["name"] for e in content_starts]
        assert "get_weather" in tool_names
        assert "get_time" in tool_names

    @pytest.mark.asyncio
    async def test_empty_tool_arguments(self):
        """Test tool call with no arguments (valid case)"""
        chunks = [
            ChatCompletionChunk(
                id="chatcmpl-123",
                created=1234567890,
                model="kimi-k2",
                choices=[
                    ChatCompletionStreamChoice(
                        index=0,
                        delta=ChatCompletionChunkDelta(
                            tool_calls=[
                                {
                                    "index": 0,
                                    "id": "call_no_args",
                                    "type": "function",
                                    "function": {"name": "get_current_time", "arguments": ""}
                                }
                            ]
                        ),
                        finish_reason=None
                    )
                ]
            ),
            ChatCompletionChunk(
                id="chatcmpl-123",
                created=1234567890,
                model="kimi-k2",
                choices=[
                    ChatCompletionStreamChoice(
                        index=0,
                        delta=ChatCompletionChunkDelta(),
                        finish_reason="tool_calls"
                    )
                ]
            ),
        ]

        async def mock_stream() -> AsyncIterator[ChatCompletionChunk]:
            for chunk in chunks:
                yield chunk

        events = []
        async for event_str in translate_stream(mock_stream(), "kimi-k2"):
            lines = event_str.strip().split("\n")
            event_type = lines[0].replace("event: ", "")
            data = json.loads(lines[1].replace("data: ", ""))
            events.append((event_type, data))

        # Should complete successfully with no error events
        error_events = [e for e in events if e[0] == "error"]
        assert len(error_events) == 0

        # Should have proper tool_use block
        content_starts = [e for e in events if e[0] == "content_block_start"]
        assert len(content_starts) == 1
        assert content_starts[0][1]["content_block"]["name"] == "get_current_time"


class TestStreamingState:
    """Test StreamingState helper class"""

    def test_json_validation_valid(self):
        """Test JSON validation with valid input"""
        state = StreamingState("test-model")
        state.tool_call_buffers["call_123"] = {
            "name": "test_tool",
            "arguments": '{"param1": "value1", "param2": 42}'
        }

        is_valid, parsed, error = state.validate_tool_call_json("call_123")

        assert is_valid is True
        assert parsed == {"param1": "value1", "param2": 42}
        assert error is None

    def test_json_validation_invalid(self):
        """Test JSON validation with malformed input"""
        state = StreamingState("test-model")
        state.tool_call_buffers["call_bad"] = {
            "name": "bad_tool",
            "arguments": '{"incomplete": '  # Malformed JSON
        }

        is_valid, parsed, error = state.validate_tool_call_json("call_bad")

        assert is_valid is False
        assert parsed is None
        assert "Invalid JSON" in error

    def test_json_validation_empty_arguments(self):
        """Test JSON validation with empty arguments (valid)"""
        state = StreamingState("test-model")
        state.tool_call_buffers["call_empty"] = {
            "name": "no_params",
            "arguments": ""
        }

        is_valid, parsed, error = state.validate_tool_call_json("call_empty")

        assert is_valid is True
        assert parsed == {}
        assert error is None

    def test_json_validation_missing_tool(self):
        """Test JSON validation for non-existent tool"""
        state = StreamingState("test-model")

        is_valid, parsed, error = state.validate_tool_call_json("nonexistent")

        assert is_valid is False
        assert parsed is None
        assert "not found" in error
