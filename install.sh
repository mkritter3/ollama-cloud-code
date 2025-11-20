#!/bin/bash
# One-liner installation script for Anthropic-OpenAI Proxy
# Usage: curl -fsSL https://raw.githubusercontent.com/YOUR_USERNAME/anthropic-openai-proxy/main/install.sh | bash

set -e

# Colors
GREEN='\033[0;32m'
BLUE='\033[0;34m'
NC='\033[0m'

INSTALL_DIR="${INSTALL_DIR:-$HOME/.anthropic-openai-proxy}"
REPO_URL="https://github.com/YOUR_USERNAME/anthropic-openai-proxy.git"

echo ""
echo "╔═══════════════════════════════════════════════════╗"
echo "║   Anthropic-OpenAI Proxy Installer               ║"
echo "╚═══════════════════════════════════════════════════╝"
echo ""

# Clone or update repository
if [ -d "$INSTALL_DIR" ]; then
  echo -e "${BLUE}ℹ${NC} Updating existing installation..."
  cd "$INSTALL_DIR"
  git pull
else
  echo -e "${BLUE}ℹ${NC} Cloning repository..."
  git clone "$REPO_URL" "$INSTALL_DIR"
  cd "$INSTALL_DIR"
fi

# Run setup
echo ""
exec ./setup.sh
