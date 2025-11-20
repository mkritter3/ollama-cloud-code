#!/bin/bash
# Anthropic-OpenAI Proxy Setup Script
# Installs and configures the proxy for Ollama Cloud

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
INSTALL_DIR="${INSTALL_DIR:-$HOME/.anthropic-openai-proxy}"
PYTHON_MIN_VERSION="3.10"

# Helper functions
log_info() { echo -e "${BLUE}ℹ${NC} $1"; }
log_success() { echo -e "${GREEN}✓${NC} $1"; }
log_warning() { echo -e "${YELLOW}⚠${NC} $1"; }
log_error() { echo -e "${RED}✗${NC} $1"; }

# Check Python version
check_python() {
  log_info "Checking Python version..."

  if ! command -v python3 &> /dev/null; then
    log_error "Python 3 is not installed"
    echo "  Install Python 3.10+ from https://www.python.org/"
    exit 1
  fi

  PYTHON_VERSION=$(python3 -c 'import sys; print(".".join(map(str, sys.version_info[:2])))')
  log_info "Found Python $PYTHON_VERSION"

  if ! python3 -c "import sys; exit(0 if sys.version_info >= (3, 10) else 1)"; then
    log_error "Python $PYTHON_MIN_VERSION or higher is required (found $PYTHON_VERSION)"
    exit 1
  fi

  log_success "Python version OK"
}

# Install dependencies
install_dependencies() {
  log_info "Creating virtual environment..."
  python3 -m venv "$INSTALL_DIR/venv"

  log_info "Installing Python dependencies..."
  "$INSTALL_DIR/venv/bin/pip" install --upgrade pip > /dev/null 2>&1
  "$INSTALL_DIR/venv/bin/pip" install -r "$INSTALL_DIR/requirements.txt" > /dev/null 2>&1

  log_success "Dependencies installed"
}

# Configure environment
configure_env() {
  if [ -f "$INSTALL_DIR/.env" ]; then
    log_warning ".env file already exists, skipping"
    return
  fi

  log_info "Creating .env configuration..."
  cp "$INSTALL_DIR/.env.example" "$INSTALL_DIR/.env"

  echo ""
  echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
  echo "  ${YELLOW}ACTION REQUIRED:${NC} Add your Ollama Cloud API key"
  echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
  echo ""
  echo "1. Get your API key from: https://ollama.com/account"
  echo "2. Edit: $INSTALL_DIR/.env"
  echo "3. Replace 'sk-your-api-key-here' with your real key"
  echo ""

  read -p "Press Enter to open .env in editor (or Ctrl+C to do it manually later)..."
  ${EDITOR:-nano} "$INSTALL_DIR/.env"
}

# Setup shell integration
setup_shell_integration() {
  local SHELL_RC=""

  if [ -n "$ZSH_VERSION" ] || [ -f "$HOME/.zshrc" ]; then
    SHELL_RC="$HOME/.zshrc"
  elif [ -n "$BASH_VERSION" ] || [ -f "$HOME/.bashrc" ]; then
    SHELL_RC="$HOME/.bashrc"
  else
    log_warning "Could not detect shell config file"
    echo "  Manually add this to your shell RC file:"
    echo "  source $INSTALL_DIR/shell-integration.sh"
    return
  fi

  log_info "Setting up shell integration in $SHELL_RC..."

  # Check if already sourced
  if grep -q "anthropic-openai-proxy/shell-integration.sh" "$SHELL_RC" 2>/dev/null; then
    log_warning "Shell integration already configured"
    return
  fi

  # Add source line
  echo "" >> "$SHELL_RC"
  echo "# Anthropic-OpenAI Proxy" >> "$SHELL_RC"
  echo "export PROXY_DIR=\"$INSTALL_DIR\"" >> "$SHELL_RC"
  echo "source \"$INSTALL_DIR/shell-integration.sh\"" >> "$SHELL_RC"

  log_success "Shell integration added to $SHELL_RC"
  log_info "Run: source $SHELL_RC"
}

# Run tests
run_tests() {
  log_info "Running tests..."
  cd "$INSTALL_DIR"

  if "$INSTALL_DIR/venv/bin/pytest" --tb=short -q > /tmp/proxy-test.log 2>&1; then
    log_success "All tests passed"
  else
    log_error "Some tests failed (see /tmp/proxy-test.log)"
    cat /tmp/proxy-test.log
    exit 1
  fi
}

# Main installation
main() {
  echo ""
  echo "╔═══════════════════════════════════════════════════╗"
  echo "║   Anthropic-OpenAI Proxy Installation            ║"
  echo "║   Ollama Cloud → Claude Code via Anthropic API   ║"
  echo "╚═══════════════════════════════════════════════════╝"
  echo ""

  # If INSTALL_DIR doesn't exist, we're doing a fresh install
  if [ ! -d "$INSTALL_DIR" ]; then
    log_error "Installation directory not found: $INSTALL_DIR"
    echo "  This script should be run from the project directory"
    echo "  OR install via: curl -fsSL https://raw.githubusercontent.com/YOUR_USERNAME/anthropic-openai-proxy/main/install.sh | bash"
    exit 1
  fi

  check_python
  install_dependencies
  configure_env
  run_tests
  setup_shell_integration

  echo ""
  echo "╔═══════════════════════════════════════════════════╗"
  echo "║              Installation Complete! 🎉            ║"
  echo "╚═══════════════════════════════════════════════════╝"
  echo ""
  echo "Next steps:"
  echo "  1. Reload your shell: source ~/.zshrc  (or ~/.bashrc)"
  echo "  2. Test the proxy: c-kimi \"say hello\""
  echo ""
  echo "Available commands:"
  echo "  ${GREEN}c-kimi${NC}          - Kimi K2 (regular)"
  echo "  ${GREEN}c-kimi-thinking${NC} - Kimi K2 (thinking mode)"
  echo "  ${GREEN}c-gemini${NC}        - Gemini 3 Pro Preview"
  echo "  ${GREEN}c-deepseek${NC}      - DeepSeek V3.1"
  echo "  ${GREEN}c-qwen${NC}          - Qwen3 Vision-Language"
  echo ""
  echo "Proxy management:"
  echo "  ${BLUE}proxy-status${NC}    - Check if proxy is running"
  echo "  ${BLUE}proxy-logs${NC}      - View proxy logs"
  echo "  ${BLUE}proxy-restart${NC}   - Restart the proxy"
  echo "  ${BLUE}proxy-stop${NC}      - Stop the proxy"
  echo ""
}

# Run if executed directly
if [ "${BASH_SOURCE[0]}" = "${0}" ]; then
  cd "$(dirname "$0")"
  INSTALL_DIR="$(pwd)"
  main "$@"
fi
