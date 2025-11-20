#!/usr/bin/env python3
"""
Security validation hook for Bash commands.
Blocks dangerous patterns and enforces security policies.
"""

import json
import sys
import re

# Dangerous command patterns to block
BLOCKED_PATTERNS = [
    r'rm\s+-rf\s+/',                    # Recursive root deletion
    r'rm\s+-rf\s+/\*',                  # Recursive wildcard deletion
    r':\(\)\s*\{\s*:\|\s*:\&\s*\};:',   # Fork bomb
    r'dd\s+if=/dev/(zero|random)',      # Disk operations
    r'chmod\s+777',                     # Dangerous permissions
    r'chmod\s+-R\s+777',                # Recursive dangerous permissions
    r'curl.*\|\s*(bash|sh)',            # Pipe to shell from internet
    r'wget.*\|\s*(bash|sh)',            # Pipe to shell from internet
    r'>\s*/etc/passwd',                 # Overwrite system files
    r'>\s*/etc/shadow',                 # Overwrite system files
    r'/dev/sd[a-z]',                    # Direct disk access
    r'mkfs\.',                          # Filesystem formatting
    r'nc\s+-l',                         # Netcat listeners
    r'base64\s+-d.*\|\s*(bash|sh)',    # Encoded command execution
]

# Patterns that require extra confirmation
WARNING_PATTERNS = [
    r'sudo',                            # Elevated privileges
    r'su\s+-',                          # Switch user
    r'systemctl',                       # System services
    r'service\s+\w+\s+(stop|restart)',  # Service management
    r'iptables',                        # Firewall rules
    r'kill\s+-9',                       # Force kill processes
]

def validate_command(command):
    """
    Validate a bash command for security issues.

    Returns:
        tuple: (is_safe, error_message)
    """
    # Check for blocked patterns
    for pattern in BLOCKED_PATTERNS:
        if re.search(pattern, command, re.IGNORECASE):
            return False, f"🛑 BLOCKED: Dangerous command pattern detected: {pattern}"

    # Check for warning patterns
    warnings = []
    for pattern in WARNING_PATTERNS:
        if re.search(pattern, command, re.IGNORECASE):
            warnings.append(f"⚠️  WARNING: Sensitive operation detected: {pattern}")

    if warnings:
        # Log warnings but don't block
        for warning in warnings:
            print(warning, file=sys.stderr)

    return True, None

def main():
    try:
        # Read input from stdin
        input_data = json.load(sys.stdin)

        # Extract command from tool input
        tool_name = input_data.get("tool_name", "")
        tool_input = input_data.get("tool_input", {})
        command = tool_input.get("command", "")

        # Skip if not a Bash tool
        if tool_name != "Bash":
            sys.exit(0)

        # Log the command being validated
        print(f"Validating command: {command[:100]}...", file=sys.stderr)

        # Validate the command
        is_safe, error = validate_command(command)

        if not is_safe:
            print(error, file=sys.stderr)
            sys.exit(2)  # Exit code 2 blocks the tool execution

        # Command is safe
        print(f"✅ Command validated", file=sys.stderr)
        sys.exit(0)

    except json.JSONDecodeError as e:
        print(f"❌ Error: Invalid JSON input: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"❌ Error: Validation failed: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()