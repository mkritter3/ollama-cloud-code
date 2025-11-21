#!/bin/bash
# Anthropic-OpenAI Proxy Shell Integration
# Add this to your ~/.zshrc or ~/.bashrc

# Configuration
PROXY_DIR="${PROXY_DIR:-$HOME/.anthropic-openai-proxy}"
PROXY_PORT="${PROXY_PORT:-8000}"
PROXY_LOG="${PROXY_LOG:-/tmp/anthropic-proxy.log}"

# Check if proxy is running
_proxy_is_running() {
  lsof -ti:${PROXY_PORT} >/dev/null 2>&1
}

# Start the proxy if not running
_ensure_proxy_running() {
  if ! _proxy_is_running; then
    echo "🚀 Starting Anthropic-OpenAI Proxy on port ${PROXY_PORT}..."

    # Check if proxy directory exists
    if [ ! -d "$PROXY_DIR" ]; then
      echo "❌ Error: Proxy not found at $PROXY_DIR"
      echo "   Install with: curl -fsSL https://raw.githubusercontent.com/YOUR_USERNAME/anthropic-openai-proxy/main/install.sh | bash"
      return 1
    fi

    # Check if .env exists
    if [ ! -f "$PROXY_DIR/.env" ]; then
      echo "❌ Error: Missing .env file"
      echo "   Copy .env.example and add your OLLAMA_API_KEY:"
      echo "   cp $PROXY_DIR/.env.example $PROXY_DIR/.env"
      return 1
    fi

    # Start proxy in background
    cd "$PROXY_DIR"
    if [ -f "venv/bin/python" ]; then
      nohup ./venv/bin/python -m proxy.main > "$PROXY_LOG" 2>&1 &
      sleep 2

      if _proxy_is_running; then
        echo "✅ Proxy started successfully (PID: $(lsof -ti:${PROXY_PORT}))"
        echo "   Logs: tail -f $PROXY_LOG"
      else
        echo "❌ Failed to start proxy. Check logs: $PROXY_LOG"
        return 1
      fi
    else
      echo "❌ Virtual environment not found. Run: $PROXY_DIR/setup.sh"
      return 1
    fi
  fi
}

# Configure environment to use proxy
_use_anthropic_proxy() {
  local model=$1
  local fast_model=${2:-$1}

  # Ensure proxy is running
  _ensure_proxy_running || return 1

  # Configure Claude Code to use proxy
  export ANTHROPIC_BASE_URL="http://localhost:${PROXY_PORT}"
  export ANTHROPIC_AUTH_TOKEN="dummy"  # Required but unused
  export ANTHROPIC_MODEL="$model"
  export ANTHROPIC_SMALL_FAST_MODEL="$fast_model"
  # Set default model for Claude -> Ollama translation
  export DEFAULT_OLLAMA_MODEL="$model"
  unset ANTHROPIC_API_KEY
}

# Model-specific launchers with auto-start
c-kimi() {
  _use_anthropic_proxy "kimi-k2-thinking:cloud" "kimi-k2-thinking:cloud" && claude "$@"
}

c-kimi-thinking() {
  _use_anthropic_proxy "kimi-k2-thinking:cloud" "kimi-k2-thinking:cloud" && claude "$@"
}

c-gemini() {
  _use_anthropic_proxy "gemini-3-pro-preview:cloud" "gemini-3-pro-preview:cloud" && claude "$@"
}

c-deepseek() {
  _use_anthropic_proxy "deepseek-v3.1:671b-cloud" "deepseek-v3.1:671b-cloud" && claude "$@"
}

c-qwen() {
  _use_anthropic_proxy "qwen3-vl:235b-cloud" "qwen3-vl:235b-cloud" && claude "$@"
}

# Backward compatibility
alias kimi='c-kimi-thinking'

# Proxy management commands
proxy-status() {
  if _proxy_is_running; then
    echo "✅ Proxy is running on port ${PROXY_PORT} (PID: $(lsof -ti:${PROXY_PORT}))"
    curl -s http://localhost:${PROXY_PORT}/health | jq . 2>/dev/null || echo "   (Health check failed)"
  else
    echo "❌ Proxy is not running"
  fi
}

proxy-logs() {
  tail -f "$PROXY_LOG"
}

proxy-stop() {
  if _proxy_is_running; then
    echo "Stopping proxy..."
    kill $(lsof -ti:${PROXY_PORT})
    echo "✅ Proxy stopped"
  else
    echo "Proxy is not running"
  fi
}

proxy-restart() {
  proxy-stop
  sleep 1
  _ensure_proxy_running
}

echo "🔧 Anthropic-OpenAI Proxy functions loaded"
echo "   Commands: c-kimi, c-kimi-thinking, c-gemini, c-deepseek, c-qwen"
echo "   Management: proxy-status, proxy-logs, proxy-stop, proxy-restart"
