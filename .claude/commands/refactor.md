---
name: refactor
description: "Get refactoring suggestions for code"
argument-hint: "[file] [--type codesmells|decompose|modernize]"
frontmatter:
  model: claude-sonnet-4-5-20250929
  allowed-tools:
    - Read
    - Write
    - Edit
    - Grep
    - Glob
    - Bash
    - mcp__zen__refactor
  temperature: 0.3
---

# Code Refactoring Assistant

Analyze code and get actionable refactoring suggestions.

## Usage

```bash
# General refactoring analysis
/refactor src/api/handler.py

# Focus on specific refactoring type
/refactor src/api/handler.py --type codesmells
/refactor src/api/handler.py --type decompose
/refactor src/api/handler.py --type modernize
```

## Refactoring Types

### Code Smells (`--type codesmells`)
Detect and fix common code smells:
- Long methods/functions
- Large classes
- Duplicate code
- Complex conditionals
- Magic numbers/strings
- Poor naming
- Tight coupling

### Decompose (`--type decompose`)
Break down complex code:
- Extract methods from long functions
- Split large classes
- Separate concerns
- Create meaningful abstractions
- Reduce cyclomatic complexity

### Modernize (`--type modernize`)
Update to modern patterns:
- Use latest language features
- Replace deprecated APIs
- Apply modern idioms
- Improve type annotations
- Update to current best practices

## What Gets Analyzed

**Uses zen MCP refactor for:**
1. **Code smell detection** - Find problematic patterns
2. **Complexity analysis** - Identify overly complex code
3. **Duplication detection** - Find repeated code
4. **Naming issues** - Suggest better names
5. **Architecture concerns** - Spot structural issues

## Output Format

```markdown
# Refactoring Suggestions

## Summary
Found 5 refactoring opportunities (2 high priority, 3 medium priority)

## High Priority Issues

### 1. Long Method - `process_order` (handler.py:45)
**Issue:** Method is 150 lines long with multiple responsibilities

**Suggestion:** Extract into smaller methods:
```python
def process_order(order):
    validate_order(order)
    calculate_totals(order)
    process_payment(order)
    send_confirmation(order)
```

**Benefits:**
- Easier to test
- Clearer responsibilities
- Better reusability

---

### 2. Duplicate Code (handler.py:120, utils.py:45)
**Issue:** Same validation logic repeated in two places

**Suggestion:** Extract to shared function:
```python
def validate_email(email):
    if not email or '@' not in email:
        raise ValidationError("Invalid email")
    return email.lower()
```

## Medium Priority Issues

### 3. Magic Numbers (calculator.py:30)
**Issue:** Hardcoded numbers without context
```python
total = amount * 1.0825  # What is 1.0825?
```

**Suggestion:** Use named constants:
```python
TAX_RATE = 0.0825
total = amount * (1 + TAX_RATE)
```

## Recommendations
[Overall suggestions for codebase improvement]
```

## Refactoring Workflow

1. **Run analysis** - Use /refactor to identify issues
2. **Prioritize** - Start with high-priority, high-impact changes
3. **Make small changes** - Refactor incrementally
4. **Test after each change** - Ensure behavior is preserved
5. **Commit frequently** - Each refactoring should be a separate commit

## Best Practices

✅ **One refactoring at a time** - Don't mix refactoring with feature changes
✅ **Keep tests green** - Behavior should not change
✅ **Use version control** - Easy to revert if needed
✅ **Review before applying** - Not all suggestions need to be implemented
✅ **Consider context** - Sometimes "code smells" are justified

❌ **Avoid:**
- Refactoring without tests
- Mixing refactoring with bug fixes
- Over-engineering simple code
- Premature optimization
- Changing behavior accidentally

## When to Refactor

**Good times:**
- Before adding new features (clean the area you'll work in)
- After code review feedback
- When you notice code smells
- During bug fixes (improve code while you're there)

**Bad times:**
- Right before a deadline
- On code you don't understand yet
- When tests are failing
- Without stakeholder buy-in for large refactorings

Remember: Refactoring is about improving code structure without changing behavior. Keep changes focused and testable.
