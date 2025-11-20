#!/usr/bin/env python3
"""
Automated naming convention validator hook.
Runs on file modifications to detect and prevent function name drift.
"""

import json
import sys
import re
import os
from pathlib import Path

# Naming patterns by file type
NAMING_PATTERNS = {
    '.js': {
        'function': r'^[a-z][a-zA-Z0-9]*$',  # camelCase
        'class': r'^[A-Z][a-zA-Z0-9]*$',     # PascalCase
        'constant': r'^[A-Z][A-Z0-9_]*$',    # SCREAMING_SNAKE_CASE
        'file': r'^[a-z]+(-[a-z]+)*\.(js|jsx|ts|tsx)$'  # kebab-case
    },
    '.jsx': {
        'function': r'^[a-z][a-zA-Z0-9]*$',
        'component': r'^[A-Z][a-zA-Z0-9]*$',
        'constant': r'^[A-Z][A-Z0-9_]*$',
        'file': r'^[A-Z][a-zA-Z0-9]*\.(jsx|tsx)$'  # PascalCase for components
    },
    '.py': {
        'function': r'^[a-z_][a-z0-9_]*$',   # snake_case
        'class': r'^[A-Z][a-zA-Z0-9]*$',     # PascalCase
        'constant': r'^[A-Z][A-Z0-9_]*$',    # SCREAMING_SNAKE_CASE
        'file': r'^[a-z_]+\.py$'             # snake_case
    },
    '.sh': {
        'function': r'^[a-z_][a-z0-9_]*$',   # snake_case
        'variable': r'^[a-z_][a-z0-9_]*$',
        'constant': r'^[A-Z][A-Z0-9_]*$',
        'file': r'^[a-z]+(-[a-z]+)*\.sh$'    # kebab-case
    }
}

# Required function prefixes (verb-first pattern)
REQUIRED_PREFIXES = [
    'get', 'set', 'create', 'update', 'delete', 'remove',
    'validate', 'process', 'handle', 'parse', 'format',
    'is', 'has', 'can', 'should', 'check', 'verify',
    'init', 'setup', 'cleanup', 'destroy', 'dispose',
    'fetch', 'load', 'save', 'store', 'cache',
    'render', 'display', 'show', 'hide', 'toggle',
    'enable', 'disable', 'start', 'stop', 'restart',
    'add', 'subtract', 'multiply', 'divide', 'calculate',
    'open', 'close', 'read', 'write', 'append',
    'connect', 'disconnect', 'send', 'receive', 'emit'
]

# Patterns that indicate function definitions
FUNCTION_PATTERNS = {
    '.js': [
        r'function\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*\(',
        r'const\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*=\s*(?:async\s+)?\(',
        r'const\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*=\s*(?:async\s+)?(?:\w+\s+)?=>'
    ],
    '.py': [
        r'def\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*\(',
        r'async\s+def\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*\('
    ],
    '.sh': [
        r'^([a-zA-Z_][a-zA-Z0-9_]*)\s*\(\)\s*\{',
        r'^function\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*\{'
    ]
}

def detect_file_type(file_path):
    """Determine file type from extension."""
    ext = Path(file_path).suffix
    # Map TypeScript to JavaScript patterns
    if ext in ['.ts', '.tsx']:
        return '.jsx' if ext == '.tsx' else '.js'
    return ext if ext in NAMING_PATTERNS else None

def check_function_prefix(func_name, file_type):
    """Check if function follows verb-first pattern."""
    # Skip constructors and special methods
    if func_name in ['constructor', '__init__', '__del__', 'main', 'setup', 'teardown']:
        return True, None

    # Skip React lifecycle methods and hooks
    if func_name in ['render', 'componentDidMount', 'componentWillUnmount', 'componentDidUpdate']:
        return True, None

    # Skip React hooks (useXxx pattern)
    if func_name.startswith('use') and len(func_name) > 3 and func_name[3].isupper():
        return True, None

    # Skip React components (PascalCase in JSX/TSX files)
    if file_type in ['.jsx', '.tsx'] and func_name[0].isupper():
        return True, None  # Likely a React component

    # Check for verb prefix
    for prefix in REQUIRED_PREFIXES:
        if func_name.startswith(prefix):
            return True, None

    # Suggest a better name (but don't block)
    suggestion = f"consider: get{func_name[0].upper()}{func_name[1:]} or process{func_name[0].upper()}{func_name[1:]}"
    if file_type == '.py':
        suggestion = f"consider: get_{func_name} or process_{func_name}"

    return False, suggestion

def extract_functions(content, file_type):
    """Extract function names from file content."""
    functions = []
    patterns = FUNCTION_PATTERNS.get(file_type, [])

    for pattern in patterns:
        matches = re.finditer(pattern, content, re.MULTILINE)
        for match in matches:
            func_name = match.group(1)
            functions.append(func_name)

    return functions

def validate_naming(file_path, content):
    """
    Validate naming conventions in modified file.

    Returns:
        tuple: (is_valid, list of issues)
    """
    issues = []
    file_type = detect_file_type(file_path)

    if not file_type:
        return True, []  # Skip unsupported file types

    patterns = NAMING_PATTERNS[file_type]

    # Check filename
    filename = os.path.basename(file_path)
    if 'file' in patterns:
        if not re.match(patterns['file'], filename):
            issues.append(f"Filename '{filename}' doesn't match pattern: {patterns['file']}")

    # Check functions
    functions = extract_functions(content, file_type)
    pattern_key = 'function' if file_type != '.jsx' else 'function'

    for func_name in functions:
        # Check naming pattern
        if not re.match(patterns[pattern_key], func_name):
            expected = "camelCase" if file_type in ['.js', '.jsx'] else "snake_case"
            issues.append(f"Function '{func_name}' should use {expected}")

        # Check verb-first pattern
        has_prefix, suggestion = check_function_prefix(func_name, file_type)
        if not has_prefix:
            issues.append(f"Function '{func_name}' doesn't start with verb ({suggestion})")

    # Check for mixed naming styles
    if file_type in ['.js', '.jsx']:
        # Check for snake_case in JavaScript
        snake_funcs = re.findall(r'function\s+[a-z]+_[a-z]+', content)
        if snake_funcs:
            issues.append(f"Found snake_case in JavaScript: {snake_funcs}")

    elif file_type == '.py':
        # Check for camelCase in Python
        camel_funcs = re.findall(r'def\s+[a-z]+[A-Z]', content)
        if camel_funcs:
            issues.append(f"Found camelCase in Python: {camel_funcs}")

    # Check hook location (critical)
    if 'hook' in file_path.lower() and file_path.startswith('src/'):
        issues.append("❌ CRITICAL: Claude hooks must be in .claude/hooks/, not src/hooks/")

    return len(issues) == 0, issues

def suggest_corrections(issues):
    """Generate correction suggestions for found issues."""
    suggestions = []

    for issue in issues:
        if "should use camelCase" in issue:
            # Extract function name
            match = re.search(r"'([^']+)'", issue)
            if match:
                old_name = match.group(1)
                # Convert snake_case to camelCase
                parts = old_name.split('_')
                new_name = parts[0] + ''.join(p.capitalize() for p in parts[1:])
                suggestions.append(f"Rename: {old_name} → {new_name}")

        elif "should use snake_case" in issue:
            match = re.search(r"'([^']+)'", issue)
            if match:
                old_name = match.group(1)
                # Convert camelCase to snake_case
                new_name = re.sub(r'([a-z])([A-Z])', r'\1_\2', old_name).lower()
                suggestions.append(f"Rename: {old_name} → {new_name}")

    return suggestions

def main():
    try:
        # Read input from stdin
        input_data = json.load(sys.stdin)

        # Extract tool information
        tool_name = input_data.get("tool_name", "")
        tool_input = input_data.get("tool_input", {})

        # Only validate on write operations
        if tool_name not in ["Write", "Edit", "MultiEdit"]:
            sys.exit(0)

        # Get file path and content
        file_path = tool_input.get("file_path", tool_input.get("path", ""))

        # Skip non-code files
        if not file_path or not any(file_path.endswith(ext) for ext in ['.js', '.jsx', '.ts', '.tsx', '.py', '.sh']):
            sys.exit(0)

        # Get content for validation
        content = ""
        if tool_name == "Write":
            content = tool_input.get("content", "")
        elif tool_name == "Edit":
            # For edits, we'd need to read the file first
            # For now, just check the new content
            content = tool_input.get("new_string", "")

        # Validate naming
        is_valid, issues = validate_naming(file_path, content)

        if not is_valid:
            print("⚠️  Naming Convention Issues Detected:", file=sys.stderr)
            for issue in issues:
                print(f"  - {issue}", file=sys.stderr)

            # Suggest corrections
            suggestions = suggest_corrections(issues)
            if suggestions:
                print("\n💡 Suggested Corrections:", file=sys.stderr)
                for suggestion in suggestions:
                    print(f"  - {suggestion}", file=sys.stderr)

            # Separate critical issues from warnings
            critical_issues = [issue for issue in issues if "CRITICAL" in issue or "Claude hooks must be in" in issue]
            style_issues = [issue for issue in issues if issue not in critical_issues]

            # Check for critical issues
            if critical_issues:
                print("\n🛑 BLOCKING: Critical violations detected", file=sys.stderr)
                for issue in critical_issues:
                    print(f"  ❌ {issue}", file=sys.stderr)
                sys.exit(2)  # Block execution
            else:
                # Only style warnings, don't block
                print("\n⚠️  Style suggestions (non-blocking):", file=sys.stderr)
                print("Consider fixing these for better consistency", file=sys.stderr)
                # Don't block, just warn

        sys.exit(0)

    except json.JSONDecodeError as e:
        print(f"❌ Error: Invalid JSON input: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"❌ Error: Naming validation failed: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()