#!/usr/bin/env python3
"""
Optimized function name drift detection with caching.
Based on Gemini's performance recommendations.
"""

import json
import sys
import re
import os
import ast
from pathlib import Path
from collections import Counter, defaultdict
from datetime import datetime
import hashlib

CACHE_FILE = ".claude/cache/codebase_patterns.json"
IGNORED_DIRS = {
    '.git', 'node_modules', 'venv', '__pycache__',
    'dist', 'build', 'coverage', 'target', '.next',
    '.pytest_cache', '.tox', 'htmlcov', 'docs'
}

class OptimizedDriftDetector:
    def __init__(self):
        self.cache = self.load_cache()
        self.patterns = self.cache.get('patterns', {})
        self.function_prefixes = Counter(self.cache.get('prefixes', {}))
        self.naming_styles = Counter(self.cache.get('styles', {}))
        self.file_mtimes = self.cache.get('mtimes', {})
        self.cache_updated = False

    def load_cache(self):
        """Load cached patterns from disk."""
        cache_path = Path(CACHE_FILE)
        if cache_path.exists():
            try:
                with open(cache_path, 'r') as f:
                    return json.load(f)
            except:
                pass
        return {}

    def save_cache(self):
        """Save patterns to cache file."""
        if not self.cache_updated:
            return

        cache_path = Path(CACHE_FILE)
        cache_path.parent.mkdir(parents=True, exist_ok=True)

        cache_data = {
            'patterns': dict(self.patterns),
            'prefixes': dict(self.function_prefixes),
            'styles': dict(self.naming_styles),
            'mtimes': self.file_mtimes,
            'last_updated': datetime.now().isoformat()
        }

        with open(cache_path, 'w') as f:
            json.dump(cache_data, f, indent=2)

    def should_ignore_path(self, path):
        """Check if path should be ignored."""
        path_parts = set(Path(path).parts)
        return bool(path_parts & IGNORED_DIRS)

    def incremental_scan(self, root_dir="."):
        """Incrementally scan only modified files."""
        extensions = ['.js', '.jsx', '.ts', '.tsx', '.py', '.sh']
        scanned = 0
        skipped = 0

        for ext in extensions:
            for file_path in Path(root_dir).rglob(f"*{ext}"):
                str_path = str(file_path)

                # Skip ignored directories
                if self.should_ignore_path(str_path):
                    continue

                # Skip minified files
                if '.min.' in str_path:
                    continue

                # Check if file needs rescanning
                try:
                    current_mtime = os.path.getmtime(str_path)
                    cached_mtime = self.file_mtimes.get(str_path, 0)

                    if current_mtime <= cached_mtime:
                        skipped += 1
                        continue  # File hasn't changed

                    # File is new or modified
                    with open(file_path, 'r', encoding='utf-8') as f:
                        content = f.read()
                        self.analyze_file(str_path, content, ext)
                        self.file_mtimes[str_path] = current_mtime
                        self.cache_updated = True
                        scanned += 1

                except Exception:
                    continue

        return scanned, skipped

    def analyze_file(self, file_path, content, ext):
        """Analyze naming patterns in a file."""
        if ext in ['.js', '.jsx', '.ts', '.tsx']:
            functions = self.extract_js_functions(content)
            for func in functions:
                if self.is_camel_case(func):
                    self.naming_styles['camelCase'] += 1
                elif self.is_pascal_case(func):
                    self.naming_styles['PascalCase'] += 1
                elif self.is_snake_case(func):
                    self.naming_styles['snake_case'] += 1
        elif ext == '.py':
            functions = self.extract_py_functions_ast(content)
            for func in functions:
                if self.is_snake_case(func):
                    self.naming_styles['snake_case'] += 1
                elif self.is_camel_case(func):
                    self.naming_styles['camelCase'] += 1

        # Count prefixes
        for func in functions:
            prefix = self.get_prefix(func)
            if prefix:
                self.function_prefixes[prefix] += 1
                if ext not in self.patterns:
                    self.patterns[ext] = Counter()
                self.patterns[ext][prefix] += 1

    def extract_py_functions_ast(self, content):
        """Extract Python functions using AST parsing (more accurate)."""
        functions = []
        try:
            tree = ast.parse(content)
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    # Skip private/dunder methods
                    if not node.name.startswith('_'):
                        functions.append(node.name)
        except:
            # Fallback to regex if AST parsing fails
            functions = self.extract_py_functions_regex(content)
        return functions

    def extract_py_functions_regex(self, content):
        """Fallback regex extraction for Python."""
        patterns = [
            r'def\s+([a-zA-Z][a-zA-Z0-9_]*)',
            r'async\s+def\s+([a-zA-Z][a-zA-Z0-9_]*)'
        ]
        functions = []
        for pattern in patterns:
            matches = re.finditer(pattern, content)
            functions.extend(match.group(1) for match in matches)
        return functions

    def extract_js_functions(self, content):
        """Extract JavaScript function names with improved patterns."""
        # Remove comments to reduce false positives
        content = re.sub(r'//.*?$|/\*.*?\*/', '', content, flags=re.MULTILINE | re.DOTALL)

        patterns = [
            # Standard function declaration
            r'(?:async\s+)?function\s+([a-zA-Z_$][a-zA-Z0-9_$]*)',
            # Arrow function assigned to const/let/var
            r'(?:const|let|var)\s+([a-zA-Z_$][a-zA-Z0-9_$]*)\s*=\s*(?:async\s+)?(?:\([^)]*\)|[a-zA-Z_$][a-zA-Z0-9_$]*)\s*=>',
            # Method in object literal
            r'([a-zA-Z_$][a-zA-Z0-9_$]*)\s*:\s*(?:async\s+)?function',
            # ES6 method shorthand
            r'^[\s]*([a-zA-Z_$][a-zA-Z0-9_$]*)\s*\([^)]*\)\s*\{',
            # Class methods
            r'(?:async\s+)?([a-zA-Z_$][a-zA-Z0-9_$]*)\s*\([^)]*\)\s*\{(?!\s*if\s*\()'
        ]

        functions = []
        for pattern in patterns:
            matches = re.finditer(pattern, content, re.MULTILINE)
            for match in matches:
                func_name = match.group(1)
                # Filter out common false positives
                if func_name not in ['if', 'for', 'while', 'switch', 'catch']:
                    functions.append(func_name)
        return list(set(functions))  # Remove duplicates

    def get_prefix(self, func_name):
        """Extract verb prefix from function name."""
        # Handle snake_case
        if '_' in func_name:
            parts = func_name.split('_')
            potential_prefix = parts[0]
        else:
            # Handle camelCase/PascalCase
            # Extract first word (lowercase part before first capital)
            match = re.match(r'^([a-z]+)', func_name)
            potential_prefix = match.group(1) if match else None

        # Common verb prefixes
        prefixes = [
            'get', 'set', 'create', 'update', 'delete', 'remove',
            'validate', 'process', 'handle', 'parse', 'format',
            'is', 'has', 'can', 'should', 'check', 'verify',
            'init', 'setup', 'cleanup', 'destroy', 'dispose',
            'fetch', 'load', 'save', 'store', 'cache',
            'render', 'display', 'show', 'hide', 'toggle',
            'add', 'find', 'filter', 'sort', 'map', 'reduce'
        ]

        if potential_prefix in prefixes:
            return potential_prefix
        return None

    def is_camel_case(self, name):
        """Check if name is camelCase."""
        return bool(re.match(r'^[a-z][a-zA-Z0-9]*$', name))

    def is_pascal_case(self, name):
        """Check if name is PascalCase."""
        return bool(re.match(r'^[A-Z][a-zA-Z0-9]*$', name))

    def is_snake_case(self, name):
        """Check if name is snake_case."""
        return bool(re.match(r'^[a-z][a-z0-9_]*$', name))

    def detect_drift(self, new_function, file_ext):
        """Detect if a new function drifts from established patterns."""
        drift_issues = []

        # Check naming style consistency
        if file_ext in ['.js', '.jsx', '.ts', '.tsx']:
            # For React components, PascalCase is acceptable
            if file_ext in ['.jsx', '.tsx'] and self.is_pascal_case(new_function):
                return []  # React component, no drift

            if self.naming_styles['camelCase'] > self.naming_styles['snake_case']:
                if not self.is_camel_case(new_function):
                    drift_issues.append(f"Function '{new_function}' doesn't match dominant camelCase pattern")

        elif file_ext == '.py':
            if self.naming_styles['snake_case'] > self.naming_styles['camelCase']:
                if not self.is_snake_case(new_function):
                    drift_issues.append(f"Function '{new_function}' doesn't match dominant snake_case pattern")

        # Check prefix patterns (as warning only, not error)
        prefix = self.get_prefix(new_function)
        if not prefix and self.function_prefixes:
            # Skip components and special functions
            if not self.is_pascal_case(new_function) and new_function not in ['constructor', 'render', 'componentDidMount']:
                top_prefixes = self.function_prefixes.most_common(5)
                drift_issues.append(f"Function '{new_function}' lacks verb prefix. Common: {[p[0] for p in top_prefixes]}")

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

        # Initialize detector
        detector = OptimizedDriftDetector()

        # Quick incremental scan of project
        scanned, skipped = detector.incremental_scan()

        # Get content
        content = ""
        if tool_name == "Write":
            content = tool_input.get("content", "")
        elif tool_name == "Edit":
            # For edit, we should read the original file and apply the change
            # For now, just analyze the new content
            content = tool_input.get("new_string", "")

        # Extract functions from new content
        if ext == '.py':
            new_functions = detector.extract_py_functions_ast(content)
        elif ext in ['.js', '.jsx', '.ts', '.tsx']:
            new_functions = detector.extract_js_functions(content)
        else:
            new_functions = []

        # Check each new function for drift
        all_drift_issues = []
        for func in new_functions:
            issues = detector.detect_drift(func, ext)
            all_drift_issues.extend(issues)

        # Save updated cache
        detector.save_cache()

        # Report findings
        if all_drift_issues:
            print("🚨 Function Name Drift Detected:", file=sys.stderr)
            for issue in all_drift_issues:
                print(f"  - {issue}", file=sys.stderr)

            # Show statistics
            if detector.function_prefixes:
                print(f"\n📊 Codebase Statistics (scanned: {scanned}, cached: {skipped}):", file=sys.stderr)
                dominant_style = max(detector.naming_styles, key=detector.naming_styles.get) if detector.naming_styles else 'unknown'
                print(f"  - Dominant style: {dominant_style}", file=sys.stderr)
                top_prefixes = detector.function_prefixes.most_common(5)
                if top_prefixes:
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