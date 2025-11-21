# Ollama Cloud Code

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![Tests](https://img.shields.io/badge/tests-44%20passing-brightgreen.svg)](https://github.com/mkritter3/ollama-cloud-code)

**Run Claude Code with Ollama Cloud models** - Production-ready proxy that translates between Anthropic and OpenAI APIs, enabling **Claude Code** to work seamlessly with **Kimi, Gemini, DeepSeek, and Qwen**.

## ⚡ Quick Start

```bash
# One-line install
curl -fsSL https://raw.githubusercontent.com/mkritter3/ollama-cloud-code/main/install.sh | bash

# Add your Ollama Cloud API key to ~/.ollama-cloud-code/.env

# Reload shell and test
source ~/.zshrc
c-kimi "Say hello!"
```

**That's it!** The proxy auto-starts when you use `c-kimi`, `c-gemini`, etc.

## 🌟 Why Ollama Cloud Code?

**Use Claude Code's powerful features with affordable Ollama Cloud models:**

- **✅ Run Claude Code with any Ollama model** - Kimi, Gemini, DeepSeek, Qwen
- **✅ Streaming Tool Calls** - Full support for Claude Code's tool calling
- **✅ Zero-Config** - Auto-starts when needed, no manual setup
- **✅ Production-Ready** - Circuit breaker, metrics, battle-tested
- **✅ Cost-Effective** - Use affordable cloud models instead of Claude API

## 📦 Installation

### Option 1: One-Liner (Recommended)

```bash
curl -fsSL https://raw.githubusercontent.com/mkritter3/ollama-cloud-code/main/install.sh | bash
```

### Option 2: Manual Clone

```bash
git clone https://github.com/mkritter3/ollama-cloud-code.git ~/.ollama-cloud-code
cd ~/.ollama-cloud-code
./setup.sh
```

### Option 3: NPM (Coming Soon)

```bash
npm install -g @ollama-cloud-code/cli
anthropic-proxy setup
```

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

### Phase 4 (Completed - Production Hardening)
- ✅ **Circuit Breaker Pattern**: Fault tolerance with CLOSED → OPEN → HALF_OPEN state machine
  - Automatic failure detection with configurable thresholds
  - Exponential backoff with timeout-based recovery
  - Rolling window failure tracking
  - Health monitoring endpoint at `/health/circuit-breaker`
- ✅ **Prometheus Metrics**: Production-grade observability
  - Request duration histograms with percentiles
  - Circuit breaker state gauges and transition counters
  - Success/failure/rejection counters
  - Token usage tracking
  - Error rate monitoring
  - Metrics exposed at `/metrics` endpoint
- ✅ **Docker Deployment**: Multi-stage production containers
  - Non-root user for security
  - Health checks and auto-restart
  - Optional Prometheus + Grafana stack
  - Docker Compose orchestration
- ℹ️ **Rate Limiting**: Not implemented - users supply their own Ollama Cloud API keys with their own rate limits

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
cd /Volumes/MKR\ HD/vesikaa/ollama-cloud-code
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

## 🚀 Usage

After installation, these commands are available (proxy auto-starts):

```bash
c-kimi "Write a Python script"           # Kimi K2 (regular, 256K context)
c-kimi-thinking "Solve this puzzle..."   # Kimi K2 (thinking mode, 200-300 tool calls)
c-gemini "Analyze this code"             # Gemini 3 Pro (1M context, multimodal)
c-deepseek "Review my architecture"      # DeepSeek V3.1 (671B, thinking + non-thinking)
c-qwen "Describe this image"             # Qwen3 Vision-Language (235B, multimodal)
```

### Proxy Management

```bash
proxy-status    # Check if proxy is running
proxy-logs      # View real-time logs
proxy-restart   # Restart the proxy
proxy-stop      # Stop the proxy
```

### Supported Models

| Command | Model | Context | Special Features |
|---------|-------|---------|-----------------|
| `c-kimi` | kimi-k2:cloud | 256K | Fast, general purpose |
| `c-kimi-thinking` | kimi-k2-thinking:cloud | 256K | Sequential reasoning, 200-300 tool calls |
| `c-gemini` | gemini-3-pro-preview:latest | 1M | Multimodal, SOTA reasoning |
| `c-deepseek` | deepseek-v3.1:671b-cloud | 160K | Hybrid thinking/non-thinking |
| `c-qwen` | qwen3-vl:cloud | TBD | Vision-language, multimodal |

## Docker Deployment

### Quick Start with Docker

1. **Build and run with Docker Compose**:
```bash
# Copy environment file
cp .env.example .env
# Edit .env with your Ollama API key

# Start proxy only
docker-compose up -d

# Or start with Prometheus + Grafana monitoring
docker-compose --profile monitoring up -d
```

2. **Access services**:
- Proxy API: http://localhost:8000
- Prometheus (if enabled): http://localhost:9090
- Grafana (if enabled): http://localhost:3000 (admin/admin)

3. **Stop services**:
```bash
docker-compose down
```

### Manual Docker Build

```bash
# Build image
docker build -t ollama-cloud-code .

# Run container
docker run -d \
  --name anthropic-proxy \
  -p 8000:8000 \
  -e OLLAMA_API_KEY=your-key-here \
  -e OLLAMA_BASE_URL=https://ollama.com \
  ollama-cloud-code

# View logs
docker logs -f anthropic-proxy

# Stop container
docker stop anthropic-proxy
docker rm anthropic-proxy
```

### Docker Compose Services

The `docker-compose.yml` includes three services:

1. **proxy** (always started):
   - Main Anthropic-OpenAI proxy server
   - Exposed on port 8000
   - Includes health checks and auto-restart

2. **prometheus** (optional - use `--profile monitoring`):
   - Metrics collection and storage
   - Exposed on port 9090
   - Scrapes proxy `/metrics` endpoint every 10s

3. **grafana** (optional - use `--profile monitoring`):
   - Metrics visualization and dashboards
   - Exposed on port 3000
   - Pre-configured to use Prometheus as data source

### Production Deployment

For production deployments, consider:

```bash
# Use environment-specific compose file
docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d

# Set production environment variables
export ENVIRONMENT=production
export LOG_LEVEL=WARNING
export REQUEST_TIMEOUT=120

# Enable monitoring
docker-compose --profile monitoring up -d

# Configure log aggregation (e.g., to ELK stack)
# Configure alerting in Prometheus
# Set up Grafana dashboards for key metrics
```

### Health Checks

Docker includes automatic health checks:

```bash
# Check container health
docker ps

# View health check logs
docker inspect --format='{{json .State.Health}}' anthropic-proxy | jq

# Manual health check
curl http://localhost:8000/health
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
  "version": "4.0.0",
  "phase": "4 (production hardening)",
  "ollama_base_url": "https://ollama.com"
}
```

### `GET /health/circuit-breaker`
Circuit breaker health and statistics.

**Example**:
```bash
curl http://localhost:8000/health/circuit-breaker
```

**Response**:
```json
{
  "name": "ollama-cloud-api",
  "state": "closed",
  "is_healthy": true,
  "stats": {
    "total_calls": 150,
    "successful_calls": 148,
    "failed_calls": 2,
    "rejected_calls": 0,
    "failure_rate": 0.013,
    "state_transitions": 0
  },
  "config": {
    "failure_threshold": 5,
    "success_threshold": 2,
    "timeout": 60.0,
    "window_size": 10
  }
}
```

### `GET /metrics`
Prometheus metrics endpoint for monitoring and alerting.

**Example**:
```bash
curl http://localhost:8000/metrics
```

**Response** (Prometheus exposition format):
```
# HELP http_request_duration_seconds HTTP request latency in seconds
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{method="POST",endpoint="/v1/messages",status_code="200",le="0.01"} 5
http_request_duration_seconds_bucket{method="POST",endpoint="/v1/messages",status_code="200",le="0.05"} 12
...
# HELP circuit_breaker_state Circuit breaker state (0=closed, 1=open, 2=half_open)
# TYPE circuit_breaker_state gauge
circuit_breaker_state{circuit_name="ollama-cloud-api"} 0
...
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
ollama-cloud-code/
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
│   │   └── streaming.py       # Streaming translation with tool validation
│   ├── clients/
│   │   └── ollama.py          # Ollama Cloud HTTP client with circuit breaker
│   ├── handlers/
│   │   └── messages.py        # /v1/messages endpoint handler
│   ├── resilience/            # (Phase 4) Fault tolerance
│   │   └── circuit_breaker.py # Circuit breaker pattern implementation
│   └── monitoring/            # (Phase 4) Observability
│       └── metrics.py         # Prometheus metrics collection
├── tests/
│   └── unit/
│       ├── test_translation.py      # Translation tests (14 tests)
│       ├── test_streaming_tools.py  # Tool calling tests (8 tests)
│       └── test_circuit_breaker.py  # Circuit breaker tests (22 tests)
├── Dockerfile                 # Multi-stage production container
├── docker-compose.yml         # Orchestration with optional monitoring
├── prometheus.yml             # Prometheus configuration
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

All four phases are complete! Contributions welcome for:
- Integration tests with real Ollama Cloud models
- Performance optimizations
- Additional streaming edge cases
- Grafana dashboard templates for Prometheus metrics
- Load testing and benchmarking

Please open an issue before starting work on major features.
