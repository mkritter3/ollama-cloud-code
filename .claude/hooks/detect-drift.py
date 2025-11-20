#!/usr/bin/env python3
"""
Function name drift detection hook.
Analyzes new functions against existing codebase patterns to prevent drift.
"""

import json
import sys
import re
import os
from pathlib import Path
from collections import Counter, defaultdict

class DriftDetector:
    def __init__(self):
        self.existing_patterns = defaultdict(Counter)
        self.function_prefixes = Counter()
        self.naming_styles = Counter()

    def scan_codebase(self, root_dir="."):
        """Scan existing codebase to learn current patterns."""
        extensions = ['.js', '.jsx', '.ts', '.tsx', '.py', '.sh']

        for ext in extensions:
            for file_path in Path(root_dir).rglob(f"*{ext}"):
                # Skip node_modules, .git, etc.
                if any(part in str(file_path.parts) for part in ['.git', 'node_modules', 'venv', '__pycache__']):
                    continue

                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        content = f.read()
                        self.analyze_file(str(file_path), content, ext)
                except:
                    continue

    def analyze_file(self, file_path, content, ext):
        """Analyze naming patterns in a file."""
        # Extract functions based on file type
        if ext in ['.js', '.jsx', '.ts', '.tsx']:
            functions = self.extract_js_functions(content)
            self.naming_styles['camelCase'] += len([f for f in functions if self.is_camel_case(f)])
            self.naming_styles['snake_case'] += len([f for f in functions if self.is_snake_case(f)])
        elif ext == '.py':
            functions = self.extract_py_functions(content)
            self.naming_styles['snake_case'] += len([f for f in functions if self.is_snake_case(f)])
            self.naming_styles['camelCase'] += len([f for f in functions if self.is_camel_case(f)])
        elif ext == '.sh':
            functions = self.extract_sh_functions(content)
            self.naming_styles['snake_case'] += len(functions)
        else:
            functions = []

        # Count function prefixes
        for func in functions:
            prefix = self.get_prefix(func)
            if prefix:
                self.function_prefixes[prefix] += 1
                self.existing_patterns[ext][prefix] += 1

    def extract_js_functions(self, content):
        """Extract JavaScript function names."""
        patterns = [
            r'function\s+([a-zA-Z_][a-zA-Z0-9_]*)',
            r'const\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*=\s*(?:async\s+)?(?:\([^)]*\)\s*)?=>',
            r'const\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*=\s*(?:async\s+)?function',
            r'(?:export\s+)?(?:async\s+)?function\s+([a-zA-Z_][a-zA-Z0-9_]*)',
            r'([a-zA-Z_][a-zA-Z0-9_]*)\s*:\s*(?:async\s+)?function',
            r'([a-zA-Z_][a-zA-Z0-9_]*)\s*\([^)]*\)\s*\{',  # Method syntax
        ]

        functions = []
        for pattern in patterns:
            matches = re.finditer(pattern, content)
            functions.extend(match.group(1) for match in matches)
        return functions

    def extract_py_functions(self, content):
        """Extract Python function names."""
        patterns = [
            r'def\s+([a-zA-Z_][a-zA-Z0-9_]*)',
            r'async\s+def\s+([a-zA-Z_][a-zA-Z0-9_]*)'
        ]

        functions = []
        for pattern in patterns:
            matches = re.finditer(pattern, content)
            functions.extend(match.group(1) for match in matches)
        return functions

    def extract_sh_functions(self, content):
        """Extract Shell function names."""
        patterns = [
            r'^([a-zA-Z_][a-zA-Z0-9_]*)\s*\(\)',
            r'^function\s+([a-zA-Z_][a-zA-Z0-9_]*)'
        ]

        functions = []
        for pattern in patterns:
            matches = re.finditer(pattern, content, re.MULTILINE)
            functions.extend(match.group(1) for match in matches)
        return functions

    def get_prefix(self, func_name):
        """Extract verb prefix from function name."""
        # Convert to camelCase for analysis if snake_case
        if '_' in func_name:
            parts = func_name.split('_')
            func_name = parts[0] + ''.join(p.capitalize() for p in parts[1:])

        # Common verb prefixes
        prefixes = [
            'get', 'set', 'create', 'update', 'delete', 'remove',
            'validate', 'process', 'handle', 'parse', 'format',
            'is', 'has', 'can', 'should', 'check', 'verify',
            'init', 'setup', 'cleanup', 'destroy', 'dispose',
            'fetch', 'load', 'save', 'store', 'cache',
            'render', 'display', 'show', 'hide', 'toggle'
        ]

        for prefix in prefixes:
            if func_name.startswith(prefix):
                return prefix
        return None

    def is_camel_case(self, name):
        """Check if name is camelCase."""
        return re.match(r'^[a-z][a-zA-Z0-9]*$', name) is not None

    def is_snake_case(self, name):
        """Check if name is snake_case."""
        return re.match(r'^[a-z_][a-z0-9_]*$', name) is not None

    def detect_drift(self, new_function, file_ext):
        """Detect if a new function drifts from established patterns."""
        drift_issues = []

        # Check naming style consistency
        if file_ext in ['.js', '.jsx', '.ts', '.tsx']:
            if self.naming_styles['camelCase'] > self.naming_styles['snake_case']:
                if not self.is_camel_case(new_function):
                    drift_issues.append(f"Function '{new_function}' doesn't match dominant camelCase pattern")
        elif file_ext == '.py':
            if self.naming_styles['snake_case'] > self.naming_styles['camelCase']:
                if not self.is_snake_case(new_function):
                    drift_issues.append(f"Function '{new_function}' doesn't match dominant snake_case pattern")

        # Check prefix patterns
        prefix = self.get_prefix(new_function)
        if not prefix and self.function_prefixes:
            top_prefixes = self.function_prefixes.most_common(5)
            drift_issues.append(f"Function '{new_function}' lacks verb prefix. Common: {[p[0] for p in top_prefixes]}")

        # Check for unusual patterns
        if prefix and self.existing_patterns[file_ext]:
            if prefix not in self.existing_patterns[file_ext]:
                similar = self.existing_patterns[file_ext].most_common(3)
                drift_issues.append(f"Uncommon prefix '{prefix}'. Consider: {[p[0] for p in similar]}")

        return drift_issues

def main():
    try:
        # Read input from stdin
        input_data = json.load(sys.stdin)

        # Extract tool information
        tool_name = input_data.get("tool_name", "")
        tool_input = input_data.get("tool_input", {})

        # Only check on write operations
        if tool_name not in ["Write", "Edit", "MultiEdit"]:
            sys.exit(0)

        file_path = tool_input.get("file_path", tool_input.get("path", ""))
        if not file_path:
            sys.exit(0)

        # Determine file type
        ext = Path(file_path).suffix
        if ext not in ['.js', '.jsx', '.ts', '.tsx', '.py', '.sh']:
            sys.exit(0)

        # Get content
        content = ""
        if tool_name == "Write":
            content = tool_input.get("content", "")
        elif tool_name == "Edit":
            content = tool_input.get("new_string", "")

        # Initialize detector and scan codebase
        detector = DriftDetector()

        # Quick scan of project (limit to src and .claude directories for speed)
        for search_dir in ['src', '.claude/hooks', 'lib', 'app']:
            if os.path.exists(search_dir):
                detector.scan_codebase(search_dir)

        # Extract new functions from content
        if ext in ['.js', '.jsx', '.ts', '.tsx']:
            new_functions = detector.extract_js_functions(content)
        elif ext == '.py':
            new_functions = detector.extract_py_functions(content)
        elif ext == '.sh':
            new_functions = detector.extract_sh_functions(content)
        else:
            new_functions = []

        # Check each new function for drift
        all_drift_issues = []
        for func in new_functions:
            issues = detector.detect_drift(func, ext)
            all_drift_issues.extend(issues)

        if all_drift_issues:
            print("🚨 Function Name Drift Detected:", file=sys.stderr)
            for issue in all_drift_issues:
                print(f"  - {issue}", file=sys.stderr)

            # Show statistics
            if detector.function_prefixes:
                print("\n📊 Codebase Statistics:", file=sys.stderr)
                print(f"  - Dominant style: {'camelCase' if detector.naming_styles['camelCase'] > detector.naming_styles['snake_case'] else 'snake_case'}", file=sys.stderr)
                top_prefixes = detector.function_prefixes.most_common(5)
                print(f"  - Top prefixes: {', '.join(p[0] for p in top_prefixes)}", file=sys.stderr)

            print("\n💡 Recommendation: Follow existing patterns to maintain consistency", file=sys.stderr)

        sys.exit(0)

    except json.JSONDecodeError as e:
        print(f"❌ Error: Invalid JSON input: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"❌ Error: Drift detection failed: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()