"""Streaming robustness tests

Tests streaming behavior under various conditions including errors,
malformed chunks, and edge cases.
"""
import pytest
import httpx
import json

BASE_URL = "http://localhost:8000"
MODEL = "kimi-k2-thinking:cloud"


class TestStreamingBasics:
    """Test basic streaming functionality"""

    @pytest.mark.asyncio
    async def test_basic_streaming(self):
        """Test basic streaming response"""
        async with httpx.AsyncClient(base_url=BASE_URL, timeout=30.0) as client:
            async with client.stream(
                "POST",
                "/v1/messages",
                json={
                    "model": MODEL,
                    "messages": [{"role": "user", "content": "Count to 5"}],
                    "max_tokens": 50,
                    "stream": True
                }
            ) as response:
                assert response.status_code == 200
                assert response.headers["content-type"] == "text/event-stream; charset=utf-8"

                chunks = []
                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        data_str = line[6:]  # Remove "data: " prefix
                        if data_str == "[DONE]":
                            break
                        try:
                            chunk = json.loads(data_str)
                            chunks.append(chunk)
                        except json.JSONDecodeError:
                            pass

                # Should have received multiple chunks
                assert len(chunks) > 0
                # First chunk should be message_start
                assert chunks[0]["type"] == "message_start"

    @pytest.mark.asyncio
    async def test_streaming_with_tools(self):
        """Test streaming with tool calls"""
        async with httpx.AsyncClient(base_url=BASE_URL, timeout=60.0) as client:
            async with client.stream(
                "POST",
                "/v1/messages",
                json={
                    "model": MODEL,
                    "messages": [{"role": "user", "content": "What's 2+2?"}],
                    "max_tokens": 100,
                    "stream": True,
                    "tools": [
                        {
                            "name": "calculator",
                            "description": "Perform calculations",
                            "input_schema": {
                                "type": "object",
                                "properties": {
                                    "operation": {"type": "string"},
                                    "a": {"type": "number"},
                                    "b": {"type": "number"}
                                },
                                "required": ["operation", "a", "b"]
                            }
                        }
                    ]
                }
            ) as response:
                assert response.status_code == 200

                chunks = []
                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        data_str = line[6:]
                        if data_str == "[DONE]":
                            break
                        try:
                            chunk = json.loads(data_str)
                            chunks.append(chunk)
                        except json.JSONDecodeError:
                            pass

                # Should complete successfully
                assert len(chunks) > 0

    @pytest.mark.asyncio
    async def test_streaming_empty_response(self):
        """Test streaming with max_tokens causing empty/minimal response"""
        async with httpx.AsyncClient(base_url=BASE_URL, timeout=30.0) as client:
            async with client.stream(
                "POST",
                "/v1/messages",
                json={
                    "model": MODEL,
                    "messages": [{"role": "user", "content": "Hi"}],
                    "max_tokens": 1,
                    "stream": True
                }
            ) as response:
                assert response.status_code == 200

                chunks = []
                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        data_str = line[6:]
                        if data_str == "[DONE]":
                            break
                        try:
                            chunk = json.loads(data_str)
                            chunks.append(chunk)
                        except json.JSONDecodeError:
                            pass

                # Should still get proper stream structure
                assert len(chunks) > 0


class TestStreamingEdgeCases:
    """Test edge cases in streaming"""

    @pytest.mark.asyncio
    async def test_streaming_with_cache_control(self):
        """Test streaming with prompt caching"""
        async with httpx.AsyncClient(base_url=BASE_URL, timeout=30.0) as client:
            async with client.stream(
                "POST",
                "/v1/messages",
                json={
                    "model": MODEL,
                    "messages": [{"role": "user", "content": "Say hello"}],
                    "max_tokens": 20,
                    "stream": True,
                    "system": [
                        {
                            "type": "text",
                            "text": "You are helpful.",
                            "cache_control": {"type": "ephemeral"}
                        }
                    ]
                }
            ) as response:
                assert response.status_code == 200

                chunks = []
                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        data_str = line[6:]
                        if data_str == "[DONE]":
                            break
                        try:
                            chunk = json.loads(data_str)
                            chunks.append(chunk)
                        except json.JSONDecodeError:
                            pass

                assert len(chunks) > 0

    @pytest.mark.asyncio
    async def test_streaming_with_thinking(self):
        """Test streaming with extended thinking"""
        async with httpx.AsyncClient(base_url=BASE_URL, timeout=60.0) as client:
            async with client.stream(
                "POST",
                "/v1/messages",
                json={
                    "model": MODEL,
                    "messages": [{"role": "user", "content": "Say hi"}],
                    "max_tokens": 20,
                    "stream": True,
                    "thinking": {
                        "type": "enabled",
                        "budget_tokens": 500
                    }
                }
            ) as response:
                assert response.status_code == 200

                chunks = []
                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        data_str = line[6:]
                        if data_str == "[DONE]":
                            break
                        try:
                            chunk = json.loads(data_str)
                            chunks.append(chunk)
                        except json.JSONDecodeError:
                            pass

                assert len(chunks) > 0

    @pytest.mark.asyncio
    async def test_streaming_connection_handling(self):
        """Test that streaming handles connection properly"""
        # This tests that we can make multiple streaming requests in sequence
        for i in range(3):
            async with httpx.AsyncClient(base_url=BASE_URL, timeout=30.0) as client:
                async with client.stream(
                    "POST",
                    "/v1/messages",
                    json={
                        "model": MODEL,
                        "messages": [{"role": "user", "content": f"Request {i}"}],
                        "max_tokens": 10,
                        "stream": True
                    }
                ) as response:
                    assert response.status_code == 200

                    chunk_count = 0
                    async for line in response.aiter_lines():
                        if line.startswith("data: "):
                            data_str = line[6:]
                            if data_str == "[DONE]":
                                break
                            chunk_count += 1

                    assert chunk_count > 0


class TestStreamingConcurrency:
    """Test concurrent streaming requests"""

    @pytest.mark.asyncio
    async def test_multiple_concurrent_streams(self):
        """Test handling multiple streaming requests concurrently"""
        import asyncio

        async def make_stream_request(request_id: int):
            async with httpx.AsyncClient(base_url=BASE_URL, timeout=60.0) as client:
                async with client.stream(
                    "POST",
                    "/v1/messages",
                    json={
                        "model": MODEL,
                        "messages": [{"role": "user", "content": f"Stream {request_id}"}],
                        "max_tokens": 10,
                        "stream": True
                    }
                ) as response:
                    assert response.status_code == 200

                    chunks = 0
                    async for line in response.aiter_lines():
                        if line.startswith("data: "):
                            data_str = line[6:]
                            if data_str == "[DONE]":
                                break
                            chunks += 1

                    return chunks

        # Run 5 concurrent streams
        results = await asyncio.gather(*[make_stream_request(i) for i in range(5)])

        # All should complete successfully
        assert all(count > 0 for count in results)
