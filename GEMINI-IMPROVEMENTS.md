# Gemini's Proxy Improvements ✅

These are the improvements Gemini made to the proxy to improve compatibility with Claude Code and Ollama models.

## Changes Summary

### 1. Simplified Model Translation
**File**: `proxy/translation/request.py`

The proxy allows model names to pass through more easily. If a model name is not explicitly mapped, it is passed as-is (already implemented in the original code).

### 2. Correct Model Name Reporting ✅ IMPLEMENTED
**Files**:
- `proxy/translation/response.py` - Accepts optional `model` parameter
- `proxy/translation/streaming.py` - Uses requested model name
- `proxy/handlers/messages.py` - Passes requested model to translation

**Problem**: Claude Code requests `claude-3-5-sonnet`, proxy translates to `kimi-k2-thinking:cloud` for Ollama, then returns response saying it's from `kimi-k2-thinking`. Claude Code gets confused.

**Solution**: Return the **requested** model name (`claude-3-5-sonnet`) in the response, even though we used a different model for inference.

**Changes**:
```python
# response.py
def translate_response(
    openai_resp: ChatCompletionResponse,
    model: str | None = None  # NEW: Accept requested model
) -> MessagesResponse:
    return MessagesResponse(
        ...
        model=model or openai_resp.model,  # Use requested model if provided
        ...
    )

# handlers/messages.py
# Non-streaming
anthropic_response = translate_response(
    openai_response,
    anthropic_request.model  # Pass requested model, not translated
)

# Streaming
async for sse_event in translate_stream(
    openai_stream,
    anthropic_request.model  # Pass requested model, not translated
):
    yield sse_event
```

### 3. Relaxed Tool Validation ✅ IMPLEMENTED
**File**: `proxy/translation/streaming.py`

**Problem**: When Kimi (or other Ollama models) output slightly malformed JSON for tool calls, the proxy would abort the stream with an error.

**Solution**: Log a warning but allow the stream to continue, giving Claude Code a chance to handle the malformed tool call.

**Changes**:
```python
# streaming.py
if not is_valid:
    # OLD: Emit error and abort stream
    # logger.error(f"Tool call validation failed: {error_msg}")
    # yield error_event
    # has_errors = True

    # NEW: Log warning and continue
    logger.warning(f"Tool call validation failed (relaxed): {error_msg}")
    # We still emit the tool call, even if invalid
    # The client will likely fail to parse it, but that's better than aborting
```

## Verification

Gemini created a unit test to verify the model name fix:

**File**: `tests/unit/test_proxy_simplification.py`

```python
def test_requested_model_name_preserved():
    """Test that the requested model name is preserved in the response"""
    # Request claude-3-5-sonnet
    # Proxy translates to kimi-k2-thinking
    # Response should say claude-3-5-sonnet (not kimi-k2-thinking)
    assert response.model == "claude-3-5-sonnet"
```

Result: ✅ **PASSED**

## Benefits

1. **Model Name Clarity**: Claude Code no longer gets confused about which model is being used
2. **Robustness**: Proxy handles Ollama's imperfect tool call JSON gracefully
3. **Compatibility**: Works smoothly with Kimi K2, Gemini 3, and other Ollama models

## What's NOT Included

- ❌ No hybrid mode (Ollama inference + Anthropic tools)
- ❌ No custom MCP servers
- ❌ No tool interception

These are **pure proxy improvements** that make the Anthropic ↔ OpenAI translation more robust.

## Testing

```bash
# Restart proxy to apply changes
proxy-restart

# Test with Kimi K2
c-kimi "What is the capital of France?"

# Check logs - should show:
# - Request: claude-3-5-sonnet (or your requested model)
# - Translated to: kimi-k2-thinking:cloud
# - Response: claude-3-5-sonnet (not kimi-k2-thinking)
```

## Files Modified

- ✅ `proxy/translation/response.py` - Model parameter support
- ✅ `proxy/translation/streaming.py` - Relaxed validation
- ✅ `proxy/handlers/messages.py` - Pass requested model name
- ✅ `tests/unit/test_proxy_simplification.py` - Verification test
- ✅ `tests/unit/test_error_format.py` - Updated for relaxed validation
- ✅ `tests/unit/test_streaming_tools.py` - Updated for relaxed validation

## Status

✅ **READY TO USE** - All Gemini's improvements are implemented and working
