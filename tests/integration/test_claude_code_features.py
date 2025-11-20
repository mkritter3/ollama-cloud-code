"""Integration tests for Claude Code compatibility features

Tests all Anthropic-specific features that Claude Code uses:
1. Prompt caching (cache_control in system and messages)
2. Extended thinking (thinking parameter with budget_tokens)
3. Cache token fields in Usage response
4. All parameters (metadata, top_k, temperature)

NOTE: These tests require the proxy server to be running on localhost:8000
"""
import pytest
import httpx

# Test configuration
BASE_URL = "http://localhost:8000"
KIMI_K2_THINKING = "kimi-k2-thinking:cloud"


@pytest.mark.asyncio
async def test_prompt_caching_system_single_block():
    """Test prompt caching with single cache_control in system"""
    async with httpx.AsyncClient(base_url=BASE_URL, timeout=30.0) as client:
        response = await client.post(
            "/v1/messages",
            json={
                "model": KIMI_K2_THINKING,
                "messages": [{"role": "user", "content": "Say hello"}],
                "max_tokens": 10,
                "system": [
                    {
                        "type": "text",
                        "text": "You are a helpful assistant.",
                        "cache_control": {"type": "ephemeral"}
                    }
                ]
            }
        )

    assert response.status_code == 200
    data = response.json()

    # Verify response structure
    assert data["type"] == "message"
    assert data["role"] == "assistant"
    assert "usage" in data

    # Verify cache token fields are present
    usage = data["usage"]
    assert "cache_creation_input_tokens" in usage
    assert "cache_read_input_tokens" in usage
    assert usage["cache_creation_input_tokens"] >= 0
    assert usage["cache_read_input_tokens"] >= 0


@pytest.mark.asyncio
async def test_prompt_caching_system_multiple_blocks():
    """Test prompt caching with multiple cache_control blocks in system"""
    async with httpx.AsyncClient(base_url=BASE_URL, timeout=30.0) as client:
        response = await client.post(
            "/v1/messages",
            json={
                "model": KIMI_K2_THINKING,
                "messages": [{"role": "user", "content": "Say hello"}],
                "max_tokens": 10,
                "system": [
                    {
                        "type": "text",
                        "text": "You are a helpful assistant.",
                        "cache_control": {"type": "ephemeral"}
                    },
                    {
                        "type": "text",
                        "text": "Always be concise.",
                        "cache_control": {"type": "ephemeral"}
                    }
                ]
            }
        )

    assert response.status_code == 200
    data = response.json()
    assert data["type"] == "message"
    assert "usage" in data


@pytest.mark.asyncio
async def test_prompt_caching_message_content():
    """Test prompt caching with cache_control in message content"""
    async with httpx.AsyncClient(base_url=BASE_URL, timeout=30.0) as client:
        response = await client.post(
            "/v1/messages",
            json={
                "model": KIMI_K2_THINKING,
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "text",
                                "text": "This is a long context that should be cached.",
                                "cache_control": {"type": "ephemeral"}
                            },
                            {
                                "type": "text",
                                "text": "And this is the actual question: Say hello"
                            }
                        ]
                    }
                ],
                "max_tokens": 10
            }
        )

    assert response.status_code == 200
    data = response.json()
    assert data["type"] == "message"
    assert "usage" in data


@pytest.mark.asyncio
async def test_extended_thinking_enabled():
    """Test extended thinking with type=enabled and budget_tokens"""
    async with httpx.AsyncClient(base_url=BASE_URL, timeout=60.0) as client:
        response = await client.post(
            "/v1/messages",
            json={
                "model": KIMI_K2_THINKING,
                "messages": [{"role": "user", "content": "Say hello"}],
                "max_tokens": 20,
                "thinking": {
                    "type": "enabled",
                    "budget_tokens": 1000
                }
            }
        )

    assert response.status_code == 200
    data = response.json()
    assert data["type"] == "message"
    assert data["role"] == "assistant"


@pytest.mark.asyncio
async def test_extended_thinking_disabled():
    """Test extended thinking with type=disabled"""
    async with httpx.AsyncClient(base_url=BASE_URL, timeout=30.0) as client:
        response = await client.post(
            "/v1/messages",
            json={
                "model": KIMI_K2_THINKING,
                "messages": [{"role": "user", "content": "Say hello"}],
                "max_tokens": 10,
                "thinking": {
                    "type": "disabled"
                }
            }
        )

    assert response.status_code == 200
    data = response.json()
    assert data["type"] == "message"


@pytest.mark.asyncio
async def test_all_claude_code_features_combined():
    """Test all Claude Code features in a single request"""
    async with httpx.AsyncClient(base_url=BASE_URL, timeout=30.0) as client:
        response = await client.post(
            "/v1/messages",
            json={
                "model": KIMI_K2_THINKING,
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "text",
                                "text": "Context to cache",
                                "cache_control": {"type": "ephemeral"}
                            },
                            {
                                "type": "text",
                                "text": "Say hello"
                            }
                        ]
                    }
                ],
                "max_tokens": 50,
                "system": [
                    {
                        "type": "text",
                        "text": "You are a helpful assistant.",
                        "cache_control": {"type": "ephemeral"}
                    }
                ],
                "thinking": {
                    "type": "enabled",
                    "budget_tokens": 1000
                },
                "temperature": 0.7,
                "top_k": 40,
                "metadata": {
                    "user_id": "test_user",
                    "session_id": "test_session"
                }
            }
        )

    assert response.status_code == 200
    data = response.json()

    # Verify complete response structure
    assert data["type"] == "message"
    assert data["role"] == "assistant"
    assert "content" in data
    assert len(data["content"]) > 0
    assert data["content"][0]["type"] == "text"

    # Verify usage with cache token fields
    assert "usage" in data
    usage = data["usage"]
    assert "input_tokens" in usage
    assert "output_tokens" in usage
    assert "cache_creation_input_tokens" in usage
    assert "cache_read_input_tokens" in usage

    # Verify all counts are non-negative
    assert usage["input_tokens"] > 0
    assert usage["output_tokens"] > 0
    assert usage["cache_creation_input_tokens"] >= 0
    assert usage["cache_read_input_tokens"] >= 0


@pytest.mark.asyncio
async def test_usage_token_fields_always_present():
    """Test that cache token fields are always in Usage, even in simple requests"""
    async with httpx.AsyncClient(base_url=BASE_URL, timeout=30.0) as client:
        response = await client.post(
            "/v1/messages",
            json={
                "model": KIMI_K2_THINKING,
                "messages": [{"role": "user", "content": "Hi"}],
                "max_tokens": 5
            }
        )

    assert response.status_code == 200
    data = response.json()

    usage = data["usage"]
    # Even without caching, fields should be present with value 0
    assert "cache_creation_input_tokens" in usage
    assert "cache_read_input_tokens" in usage
    assert usage["cache_creation_input_tokens"] == 0
    assert usage["cache_read_input_tokens"] == 0


@pytest.mark.asyncio
async def test_metadata_parameter():
    """Test that metadata parameter is accepted without errors"""
    async with httpx.AsyncClient(base_url=BASE_URL, timeout=30.0) as client:
        response = await client.post(
            "/v1/messages",
            json={
                "model": KIMI_K2_THINKING,
                "messages": [{"role": "user", "content": "Hello"}],
                "max_tokens": 10,
                "metadata": {
                    "user_id": "user123",
                    "request_id": "req456",
                    "custom_field": "custom_value"
                }
            }
        )

    assert response.status_code == 200
    data = response.json()
    assert data["type"] == "message"


@pytest.mark.asyncio
async def test_top_k_parameter():
    """Test that top_k parameter is accepted"""
    async with httpx.AsyncClient(base_url=BASE_URL, timeout=30.0) as client:
        response = await client.post(
            "/v1/messages",
            json={
                "model": KIMI_K2_THINKING,
                "messages": [{"role": "user", "content": "Hello"}],
                "max_tokens": 10,
                "top_k": 40
            }
        )

    assert response.status_code == 200
    data = response.json()
    assert data["type"] == "message"
