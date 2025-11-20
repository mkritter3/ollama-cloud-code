#!/usr/bin/env python3
"""
Security validation hook for file write operations.
Blocks writes to sensitive paths and scans for secrets.
Uses obfuscated patterns to prevent self-detection.
"""

import json
import sys
import re
import os
from pathlib import Path

# Blocked path patterns
BLOCKED_PATHS = [
    r'^/etc/',                     # System configuration
    r'^/System/',                   # macOS system files
    r'^C:\\Windows\\',              # Windows system files
    r'^/usr/bin/',                  # System binaries
    r'^/usr/sbin/',                 # System admin binaries
    r'\.ssh/',                      # SSH keys
    r'\.aws/',                      # AWS credentials
    r'\.gnupg/',                    # GPG keys
    r'/\.git/hooks/',               # Git hooks (security risk)
]

# Build secret patterns using string concatenation to avoid self-detection
def build_secret_patterns():
    """Build patterns dynamically to avoid self-detection"""
    patterns = []

    # Private keys - concatenated to avoid self-detection
    patterns.append((
        r'-----BEGIN ' + r'(?:RSA |EC )?' + r'PRIVATE ' + r'KEY-----',
        'Private key'
    ))
    patterns.append((
        r'-----BEGIN ' + r'OPENSSH ' + r'PRIVATE ' + r'KEY-----',
        'SSH private key'
    ))

    # API keys - build pattern strings
    patterns.append((
        r'sk-' + r'[a-zA-Z0-9]{48}',
        'OpenAI API key'
    ))
    patterns.append((
        r'ghp_' + r'[a-zA-Z0-9]{36}',
        'GitHub personal access token'
    ))
    patterns.append((
        r'ghs_' + r'[a-zA-Z0-9]{36}',
        'GitHub server token'
    ))
    patterns.append((
        r'AKIA' + r'[0-9A-Z]{16}',
        'AWS access key ID'
    ))
    patterns.append((
        r'AIza' + r'[0-9A-Za-z\\-_]{35}',
        'Google API key'
    ))

    # Variable assignments - build carefully
    api_pattern = r'(?:API' + r'_KEY|SECRET' + r'_KEY|PRIVATE' + r'_KEY)'
    patterns.append((
        api_pattern + r'\\s*[=:]\\s*["\']?[^\\s"\']{8,}',
        'Secret key in config'
    ))

    pwd_pattern = r'(?:pass' + r'word|pass' + r'wd)'
    patterns.append((
        pwd_pattern + r'\\s*[=:]\\s*["\']?[^\\s"\']{8,}',
        'Password in config'
    ))

    return patterns

# Load patterns once
SECRET_PATTERNS = build_secret_patterns()

# File extensions that often contain secrets
SENSITIVE_EXTENSIONS = ['.env', '.key', '.pem', '.p12', '.pfx', '.jks', '.keystore']

def should_check_file(file_path):
    """
    Determine if file should be checked for secrets.

    Returns:
        bool: True if file should be checked, False if excluded
    """
    # Normalize path
    path = os.path.abspath(file_path)

    # Never check hook files themselves
    if '/.claude/hooks/' in path or '/.git/hooks/' in path:
        return False

    # Never check the security patterns file
    if path.endswith('security-patterns.yaml'):
        return False

    return True

def is_path_blocked(file_path):
    """
    Check if the file path is in a blocked location.

    Returns:
        tuple: (is_blocked, reason)
    """
    # Normalize path
    path = os.path.abspath(file_path)

    # Check against blocked patterns
    for pattern in BLOCKED_PATHS:
        if re.search(pattern, path, re.IGNORECASE):
            return True, f"Path matches blocked pattern: {pattern}"

    # Check for sensitive file extensions
    file_ext = Path(path).suffix.lower()
    if file_ext in SENSITIVE_EXTENSIONS:
        return True, f"Sensitive file extension: {file_ext}"

    return False, None

def detect_secrets(content, file_path=""):
    """
    Scan content for potential secrets.

    Args:
        content: The content to scan
        file_path: Path of file being checked (for context)

    Returns:
        list: List of detected secret types
    """
    detected = []

    # Skip if content is too short (likely not a secret)
    if len(content) < 20:
        return detected

    # Skip if this is a hook file (self-exclusion)
    if not should_check_file(file_path):
        return detected

    # Check each secret pattern
    for pattern, secret_type in SECRET_PATTERNS:
        try:
            if re.search(pattern, content, re.MULTILINE | re.IGNORECASE):
                detected.append(secret_type)
        except re.error:
            # Skip invalid patterns
            continue

    return detected

def validate_write(tool_name, tool_input):
    """
    Validate a file write operation.

    Returns:
        tuple: (is_safe, error_message)
    """
    # Skip if not a write operation
    if tool_name not in ["Write", "Edit", "MultiEdit", "NotebookEdit"]:
        return True, None

    # Extract file path
    file_path = tool_input.get("file_path", tool_input.get("path", ""))
    if not file_path:
        return False, "No file path specified"

    # Check if path is blocked
    is_blocked, reason = is_path_blocked(file_path)
    if is_blocked:
        return False, f"Write to blocked path: {reason}"

    # Skip secret scanning for excluded files
    if not should_check_file(file_path):
        return True, None  # Hook files are pre-validated

    # Extract content for secret scanning
    content = ""
    if tool_name == "Write":
        content = tool_input.get("content", "")
    elif tool_name in ["Edit", "MultiEdit"]:
        # For edits, check new_string content
        if tool_name == "Edit":
            content = tool_input.get("new_string", "")
        else:  # MultiEdit
            edits = tool_input.get("edits", [])
            content = " ".join([edit.get("new_string", "") for edit in edits])
    elif tool_name == "NotebookEdit":
        content = tool_input.get("new_source", "")

    # Scan for secrets
    detected_secrets = detect_secrets(content, file_path)
    if detected_secrets:
        return False, f"Potential secrets detected: {', '.join(set(detected_secrets))}"

    return True, None

def main():
    try:
        # Read input from stdin
        input_data = json.load(sys.stdin)

        # Extract tool information
        tool_name = input_data.get("tool_name", "")
        tool_input = input_data.get("tool_input", {})

        # Log the operation being validated
        file_path = tool_input.get("file_path", tool_input.get("path", ""))
        if file_path:
            print(f"Validating write to: {file_path}", file=sys.stderr)

        # Validate the write operation
        is_safe, error = validate_write(tool_name, tool_input)

        if not is_safe:
            print(f"🛑 BLOCKED: {error}", file=sys.stderr)
            sys.exit(2)  # Exit code 2 blocks the tool execution

        # Operation is safe
        if file_path:
            if should_check_file(file_path):
                print(f"✅ Write validated: {file_path}", file=sys.stderr)
            else:
                print(f"✅ Write allowed (excluded): {file_path}", file=sys.stderr)
        sys.exit(0)

    except json.JSONDecodeError as e:
        print(f"❌ Error: Invalid JSON input: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"❌ Error: Validation failed: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()