#!/bin/bash
# Audit logging hook for session end events
# Logs session information for compliance and tracking

set -euo pipefail

# Ensure log directory exists
LOG_DIR="${CLAUDE_PROJECT_DIR:-.}/.claude/logs"
mkdir -p "$LOG_DIR"

# Read input from stdin
INPUT=$(cat)

# Extract session information
SESSION_ID=$(echo "$INPUT" | jq -r '.session_id // "unknown"')
TRANSCRIPT_PATH=$(echo "$INPUT" | jq -r '.transcript_path // ""')
TIMESTAMP=$(date -u +"%Y-%m-%d %H:%M:%S UTC")
UNIX_TIME=$(date +%s)

# Main audit log
AUDIT_LOG="$LOG_DIR/audit.log"
AUDIT_DETAILS="$LOG_DIR/audit-details.jsonl"

# Create audit entry
AUDIT_ENTRY="[$TIMESTAMP] Session: $SESSION_ID - End"

# Append to audit log
echo "$AUDIT_ENTRY" >> "$AUDIT_LOG"

# Create detailed JSON entry
jq -n \
  --arg session_id "$SESSION_ID" \
  --arg timestamp "$TIMESTAMP" \
  --arg unix_time "$UNIX_TIME" \
  --arg transcript "$TRANSCRIPT_PATH" \
  --arg event "session_end" \
  '{
    session_id: $session_id,
    timestamp: $timestamp,
    unix_time: $unix_time | tonumber,
    event: $event,
    transcript_path: $transcript
  }' >> "$AUDIT_DETAILS"

# Count session statistics if transcript exists
if [ -n "$TRANSCRIPT_PATH" ] && [ -f "$TRANSCRIPT_PATH" ]; then
  # Count messages in transcript
  USER_MESSAGES=$(grep -c '"role":"user"' "$TRANSCRIPT_PATH" 2>/dev/null || echo 0)
  ASSISTANT_MESSAGES=$(grep -c '"role":"assistant"' "$TRANSCRIPT_PATH" 2>/dev/null || echo 0)

  # Log session stats
  echo "  └─ User messages: $USER_MESSAGES, Assistant messages: $ASSISTANT_MESSAGES" >> "$AUDIT_LOG"
fi

# Rotate logs if they get too large (>10MB)
if [ -f "$AUDIT_LOG" ]; then
  LOG_SIZE=$(stat -f%z "$AUDIT_LOG" 2>/dev/null || stat -c%s "$AUDIT_LOG" 2>/dev/null || echo 0)
  if [ "$LOG_SIZE" -gt 10485760 ]; then
    mv "$AUDIT_LOG" "$AUDIT_LOG.$UNIX_TIME.old"
    echo "[$TIMESTAMP] Log rotated from $AUDIT_LOG.$UNIX_TIME.old" > "$AUDIT_LOG"
  fi
fi

echo "Session audit logged: $SESSION_ID" >&2
exit 0