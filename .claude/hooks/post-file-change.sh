#!/bin/bash
# Post-file-change hook for tracking modifications
# Logs changes and optionally triggers additional actions

set -euo pipefail

# Ensure log directory exists
LOG_DIR="${CLAUDE_PROJECT_DIR:-.}/.claude/logs"
mkdir -p "$LOG_DIR"

# Read input from stdin
INPUT=$(cat)

# Extract file information
TOOL_NAME=$(echo "$INPUT" | jq -r '.tool_name // "unknown"')
FILE_PATH=$(echo "$INPUT" | jq -r '.tool_input.file_path // .tool_input.path // ""')
TIMESTAMP=$(date -u +"%Y-%m-%d %H:%M:%S UTC")

# Only process file modification tools
if [[ "$TOOL_NAME" =~ ^(Write|Edit|MultiEdit|NotebookEdit)$ ]]; then
    # Log file change
    CHANGE_LOG="$LOG_DIR/file-changes.log"
    echo "[$TIMESTAMP] $TOOL_NAME: $FILE_PATH" >> "$CHANGE_LOG"

    # Check if file has specific extensions that need linting
    if [[ "$FILE_PATH" =~ \.(js|jsx|ts|tsx)$ ]]; then
        echo "JavaScript/TypeScript file modified: $FILE_PATH" >&2

        # If npm and lint script exist, suggest running lint
        if [ -f "package.json" ] && grep -q '"lint"' package.json 2>/dev/null; then
            echo "💡 Consider running: npm run lint" >&2
        fi
    elif [[ "$FILE_PATH" =~ \.(py)$ ]]; then
        echo "Python file modified: $FILE_PATH" >&2

        # If ruff or flake8 config exists, suggest running it
        if [ -f "pyproject.toml" ] || [ -f ".ruff.toml" ] || [ -f ".flake8" ]; then
            echo "💡 Consider running: ruff check $FILE_PATH" >&2
        fi
    fi

    # Track change statistics
    STATS_FILE="$LOG_DIR/change-stats.json"
    if [ ! -f "$STATS_FILE" ]; then
        echo '{"total_changes": 0, "by_tool": {}, "by_extension": {}}' > "$STATS_FILE"
    fi

    # Update statistics (using jq for JSON manipulation)
    FILE_EXT="${FILE_PATH##*.}"
    jq --arg tool "$TOOL_NAME" --arg ext "$FILE_EXT" '
        .total_changes += 1 |
        .by_tool[$tool] = ((.by_tool[$tool] // 0) + 1) |
        .by_extension[$ext] = ((.by_extension[$ext] // 0) + 1)
    ' "$STATS_FILE" > "$STATS_FILE.tmp" && mv "$STATS_FILE.tmp" "$STATS_FILE"

    echo "✅ File change logged: $FILE_PATH" >&2
fi

exit 0