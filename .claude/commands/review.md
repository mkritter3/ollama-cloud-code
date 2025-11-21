---
name: review
description: "AI-powered code review for files or recent changes"
argument-hint: "[--file path] [--focus area]"
frontmatter:
  model: claude-sonnet-4-5-20250929
  allowed-tools:
    - Read
    - Grep
    - Glob
    - Bash
    - mcp__zen__codereview
  temperature: 0.2
---

# AI Code Review

Get comprehensive code review feedback on files or recent changes.

## Usage

```bash
# Review specific file
/review --file src/api/handler.py

# Review all changes in git working directory
/review

# Focus on specific aspect
/review --focus security
/review --focus performance
```

## What Gets Reviewed

**If no file specified:**
- Reviews all uncommitted changes in git working directory
- Equivalent to reviewing your current work before committing

**If file specified:**
- Reviews the specific file
- Checks context (imports, dependencies, related files)

## Review Focus Areas

Use `--focus` to emphasize specific aspects:

- **security** - Focus on security vulnerabilities (SQL injection, XSS, auth issues)
- **performance** - Focus on performance bottlenecks and optimization
- **quick** - Fast review of major issues only
- **full** - Comprehensive review (default)

## Review Process

1. **Use zen MCP codereview tool** for thorough analysis
2. **Check for:**
   - Code quality issues
   - Security vulnerabilities
   - Performance problems
   - Architecture concerns
   - Best practice violations
   - Bug risks

3. **Provide actionable feedback:**
   - Specific file:line references
   - Clear explanation of issues
   - Suggested fixes
   - Severity ratings (critical/high/medium/low)

## Output Format

```markdown
# Code Review

## Summary
[High-level summary of findings]

## Critical Issues (🔴)
- **file.py:42** - SQL injection vulnerability
  - Problem: Direct string interpolation in query
  - Fix: Use parameterized queries

## High Priority (🟠)
- **file.py:15** - Missing error handling
  - Problem: Unhandled exception can crash service
  - Fix: Add try/catch block

## Medium Priority (🟡)
- **file.py:89** - Performance concern
  - Problem: N+1 query in loop
  - Fix: Use batch query or join

## Low Priority (🔵)
- **file.py:120** - Code style
  - Problem: Inconsistent naming
  - Fix: Use camelCase for consistency

## Positive Notes (✅)
- Good test coverage
- Clear error messages
- Well-structured code

## Recommendations
[Overall suggestions for improvement]
```

## Best Practices

- **Review early and often** - Catch issues before they become problems
- **Focus reviews** - Use --focus for targeted feedback
- **Act on critical issues** - Address security and reliability issues immediately
- **Consider context** - Not all suggestions need to be implemented

Remember: AI review is a tool, not a replacement for human judgment. Use it to catch common issues and get a second opinion.
