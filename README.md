# Anthropic-OpenAI Proxy

Production-ready proxy server that translates between Anthropic Messages API and OpenAI Chat Completions API, enabling Claude Code to work seamlessly with Ollama Cloud models.

## Features

### Phase 1 (Completed - MVP)
- ✅ **Complete API Translation**: Anthropic ↔ OpenAI format conversion
  - System prompt handling (root → first message)
  - Tool definition translation (input_schema → function.parameters)
  - Tool call translation (tool_use blocks ↔ tool_calls array)
  - Stop reason mapping (finish_reason ↔ stop_reason)
- ✅ **Production HTTP Client**: Async client with retry logic, timeout handling, rate limit detection
- ✅ **Health Checks**: `/health` endpoint for monitoring
- ✅ **Comprehensive Testing**: 14 unit tests with >50% coverage
- ✅ **Type Safety**: Full Pydantic validation for requests/responses
- ✅ **Structured Logging**: JSON logging with configurable levels

### Phase 2 (Completed - Streaming)
- ✅ **Streaming Support**: Full SSE (Server-Sent Events) translation
- ✅ **Stream Buffering**: Handle partial tool call chunks across multiple events
- ✅ **OpenAI → Anthropic Event Translation**:
  - `message_start` with initial metadata
  - `content_block_start` for text and tool_use blocks
  - `content_block_delta` for incremental text and JSON
  - `content_block_stop` when blocks complete
  - `message_delta` with final stop_reason
  - `message_stop` to end stream
- ✅ **Error Handling**: SSE-formatted error events during streaming
- ✅ **State Management**: Track content blocks and tool calls across chunks

### Phase 3 (Completed - Tool Calling)
- ✅ **JSON Validation & Assembly**: Complete validation of tool call arguments
- ✅ **Error Recovery**: Graceful handling of malformed JSON in tool calls
- ✅ **Stream Buffering**: Accumulate partial JSON across multiple chunks
- ✅ **Validation Logging**: Detailed error messages for debugging
- ✅ **Edge Cases**: Handle empty arguments, missing fields, multiple tool calls
- ✅ **Comprehensive Testing**: 8 new tests covering all tool calling scenarios

### Phase 4 (Planned)
- ⏳ **Circuit Breakers**: Fault tolerance with failfast
- ⏳ **Rate Limiting**: Per-model rate limits
- ⏳ **Prometheus Metrics**: Request counts, latencies, error rates
- ⏳ **Docker Deployment**: Production container setup

## Architecture

```
┌─────────────┐        ┌──────────────────┐        ┌─────────────┐
│ Claude Code │───────▶│  Anthropic-OpenAI│───────▶│Ollama Cloud │
│             │◀───────│      Proxy       │◀───────│    API      │
└─────────────┘        └──────────────────┘        └─────────────┘
  Anthropic              Translation Layer          OpenAI Format
   Format                (FastAPI + Pydantic)
```

## Quick Start

### Prerequisites
- Python 3.10+
- Ollama Cloud API key

### Installation

1. **Clone and setup**:
```bash
cd /Volumes/MKR\ HD/vesikaa/anthropic-openai-proxy
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

2. **Configure environment**:
```bash
cp .env.example .env
# Edit .env with your Ollama API key
```

3. **Run tests**:
```bash
pytest
```

4. **Start the server**:
```bash
python -m proxy.main
# Server runs on http://localhost:8000
```

### Usage with Claude Code

Update your shell function to point to the proxy:

```bash
c-kimi() {
    export ANTHROPIC_BASE_URL="http://localhost:8000"
    export ANTHROPIC_MODEL="openai/kimi-k2:1t-cloud"
    export ANTHROPIC_SMALL_FAST_MODEL="openai/kimi-k2:1t-cloud"
    export ANTHROPIC_API_KEY="dummy"  # Not used, but required by Claude Code
    claude "$@"
}
```

## API Endpoints

### `POST /v1/messages`
Anthropic Messages API endpoint. Accepts Anthropic-format requests, returns Anthropic-format responses.

**Example Request**:
```bash
curl -X POST http://localhost:8000/v1/messages \
  -H "Content-Type: application/json" \
  -d '{
    "model": "openai/kimi-k2:1t-cloud",
    "messages": [
      {
        "role": "user",
        "content": "What is 2+2?"
      }
    ],
    "max_tokens": 1024
  }'
```

**Example Response**:
```json
{
  "id": "msg_a1b2c3d4e5f6g7h8i9j0k1l2",
  "type": "message",
  "role": "assistant",
  "content": [
    {
      "type": "text",
      "text": "2 + 2 equals 4."
    }
  ],
  "model": "openai/kimi-k2:1t-cloud",
  "stop_reason": "end_turn",
  "usage": {
    "input_tokens": 10,
    "output_tokens": 8
  }
}
```

### `GET /health`
Health check endpoint.

**Example**:
```bash
curl http://localhost:8000/health
```

**Response**:
```json
{
  "status": "healthy",
  "version": "3.0.0",
  "phase": "3 (tool calling with validation)",
  "ollama_base_url": "https://ollama.com"
}
```

### `GET /`
API info endpoint with links to documentation.

## Development

### Running Tests

```bash
# Run all tests with coverage
pytest

# Run specific test file
pytest tests/unit/test_translation.py

# Run specific test
pytest tests/unit/test_translation.py::TestRequestTranslation::test_simple_text_message

# Watch mode (requires pytest-watch)
ptw
```

### Code Quality

```bash
# Format code
black proxy/ tests/

# Lint
ruff check proxy/ tests/

# Type checking
mypy proxy/
```

### Project Structure

```
anthropic-openai-proxy/
├── proxy/
│   ├── __init__.py
│   ├── config.py              # Environment configuration
│   ├── main.py                # FastAPI application
│   ├── models/
│   │   ├── anthropic.py       # Anthropic API models
│   │   └── openai.py          # OpenAI API models
│   ├── translation/
│   │   ├── request.py         # Anthropic → OpenAI translation
│   │   ├── response.py        # OpenAI → Anthropic translation
│   │   └── streaming.py       # (Phase 2) Streaming translation
│   ├── clients/
│   │   └── ollama.py          # Ollama Cloud HTTP client
│   └── handlers/
│       └── messages.py        # /v1/messages endpoint handler
├── tests/
│   └── unit/
│       └── test_translation.py
├── requirements.txt
├── pytest.ini
├── .env.example
└── README.md
```

## Configuration

Environment variables (`.env` file):

```bash
# Ollama Cloud API
OLLAMA_API_KEY=sk-your-api-key-here
OLLAMA_BASE_URL=https://ollama.com  # Default

# Server settings
REQUEST_TIMEOUT=120.0  # Seconds
LOG_LEVEL=INFO         # DEBUG, INFO, WARNING, ERROR
ENVIRONMENT=development  # development, production

# Rate limiting (Phase 4)
# RATE_LIMIT_RPM=60
# RATE_LIMIT_RPD=1000
```

## Translation Details

### Request Translation (Anthropic → OpenAI)

1. **System Prompt**: Moved from root to first message
   ```python
   # Anthropic
   {"system": "You are helpful", "messages": [...]}

   # OpenAI
   {"messages": [{"role": "system", "content": "You are helpful"}, ...]}
   ```

2. **Tool Definitions**: `input_schema` wrapped in `function.parameters`
   ```python
   # Anthropic
   {"name": "get_weather", "input_schema": {"type": "object", ...}}

   # OpenAI
   {"type": "function", "function": {"name": "get_weather", "parameters": {...}}}
   ```

3. **Content Blocks**: Flattened to simple content string
   ```python
   # Anthropic
   {"content": [{"type": "text", "text": "Hello"}, {"type": "text", "text": " world"}]}

   # OpenAI
   {"content": "Hello world"}
   ```

### Response Translation (OpenAI → Anthropic)

1. **Tool Calls**: Converted to `tool_use` content blocks
   ```python
   # OpenAI
   {"tool_calls": [{"id": "call_123", "function": {"name": "get_weather", "arguments": "{...}"}}]}

   # Anthropic
   {"content": [{"type": "tool_use", "id": "call_123", "name": "get_weather", "input": {...}}]}
   ```

2. **Stop Reasons**: Mapped between different enum values
   - `"stop"` → `"end_turn"`
   - `"length"` → `"max_tokens"`
   - `"tool_calls"` → `"tool_use"`
   - `"content_filter"` → `"stop_sequence"`

3. **Message IDs**: Generated in Anthropic format (`msg_<24-char-hex>`)

## Error Handling

The proxy provides detailed error responses:

- **400 Bad Request**: Invalid Anthropic request format
- **429 Too Many Requests**: Ollama Cloud rate limit exceeded
- **502 Bad Gateway**: Ollama Cloud API error
- **504 Gateway Timeout**: Request timed out
- **500 Internal Server Error**: Unexpected server error

## Performance

- **Async I/O**: Full async/await for non-blocking operations
- **Connection Pooling**: Reused HTTP connections to Ollama Cloud
- **Retry Logic**: Automatic retries with exponential backoff (network errors only)
- **Streaming** (Phase 2): Efficient SSE streaming with minimal buffering

## Troubleshooting

### Server won't start
```bash
# Check if port 8000 is in use
lsof -ti:8000

# Kill existing process
kill -9 $(lsof -ti:8000)

# Or use different port
uvicorn proxy.main:app --port 8001
```

### Claude Code not using proxy
```bash
# Verify environment variables
echo $ANTHROPIC_BASE_URL  # Should be http://localhost:8000
echo $ANTHROPIC_MODEL      # Should be openai/kimi-k2:1t-cloud

# Test proxy directly
curl http://localhost:8000/health
```

### 502 Bad Gateway errors
- Check Ollama Cloud API key is valid
- Verify model name exists on Ollama Cloud
- Check internet connection
- Review logs: `tail -f proxy.log`

## License

MIT License - See LICENSE file for details

## Streaming Mode Testing

### Test Streaming with curl

```bash
# Create test request
cat > stream_test.json <<EOF
{
  "model": "openai/kimi-k2:1t-cloud",
  "messages": [{"role": "user", "content": "Count to 5"}],
  "max_tokens": 100,
  "stream": true
}
EOF

# Test streaming endpoint
curl -X POST http://localhost:8000/v1/messages \
  -H "Content-Type: application/json" \
  -d @stream_test.json \
  --no-buffer
```

Expected SSE events:
```
event: message_start
data: {"type":"message_start",...}

event: content_block_start
data: {"type":"content_block_start",...}

event: content_block_delta
data: {"type":"content_block_delta","delta":{"type":"text_delta","text":"1"}}

event: content_block_delta
data: {"type":"content_block_delta","delta":{"type":"text_delta","text":","}}

...

event: content_block_stop
data: {"type":"content_block_stop",...}

event: message_delta
data: {"type":"message_delta","delta":{"stop_reason":"end_turn"},...}

event: message_stop
data: {"type":"message_stop"}
```

### Use with Claude Code

```bash
# Set up environment to use proxy
export ANTHROPIC_BASE_URL="http://localhost:8000"
export ANTHROPIC_MODEL="openai/kimi-k2:1t-cloud"
export ANTHROPIC_SMALL_FAST_MODEL="openai/kimi-k2:1t-cloud"
export ANTHROPIC_API_KEY="dummy"

# Update .env with your real Ollama API key
echo "OLLAMA_API_KEY=your-ollama-key-here" >> .env

# Restart server
python -m proxy.main

# Test with Claude Code
claude "Write a hello world program"

# Streaming should now work!
```

## Contributing

Phases 1, 2 & 3 are complete! Contributions welcome for:
- Phase 4: Production hardening (circuit breakers, rate limiting, metrics, Docker)
- Integration tests with real Ollama Cloud models
- Performance optimizations
- Additional streaming edge cases

Please open an issue before starting work on major features.
