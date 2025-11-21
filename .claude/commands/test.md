---
name: test
description: "Generate comprehensive tests for code"
argument-hint: "[file-or-function]"
frontmatter:
  model: claude-sonnet-4-5-20250929
  allowed-tools:
    - Read
    - Write
    - Grep
    - Glob
    - Bash
    - mcp__zen__testgen
  temperature: 0.3
---

# Test Generator

Generate comprehensive test suites with edge case coverage.

## Usage

```bash
# Generate tests for a file
/test src/api/handler.py

# Generate tests for a specific function
/test src/api/handler.py::process_payment

# Generate tests for a class
/test src/models/user.py::UserModel
```

## What Gets Generated

**Uses zen MCP testgen for:**
- Comprehensive test coverage (happy path + edge cases)
- Framework-specific tests (Jest, pytest, etc.)
- Proper test structure and naming
- Mock/stub generation where needed
- Boundary condition tests
- Error handling tests

## Test Coverage Focus

The generator analyzes:

1. **Happy path** - Normal, expected usage
2. **Edge cases** - Boundary values, empty inputs, null/undefined
3. **Error conditions** - Invalid inputs, exceptions, failures
4. **Integration points** - API calls, database queries, external services
5. **State changes** - Before/after comparisons
6. **Concurrency** - Race conditions if applicable

## Output

Tests are created in the appropriate test directory:
- Python: `tests/test_[module].py`
- JavaScript: `__tests__/[module].test.js` or `[module].spec.js`
- TypeScript: `__tests__/[module].test.ts`

## Example Output

```python
# tests/test_handler.py

import pytest
from src.api.handler import process_payment

class TestProcessPayment:
    """Tests for process_payment function"""

    def test_successful_payment(self):
        """Should process valid payment successfully"""
        result = process_payment(amount=100, card="4111...")
        assert result.status == "success"

    def test_invalid_amount(self):
        """Should reject negative amounts"""
        with pytest.raises(ValueError, match="Amount must be positive"):
            process_payment(amount=-10, card="4111...")

    def test_invalid_card(self):
        """Should reject invalid card numbers"""
        with pytest.raises(ValidationError):
            process_payment(amount=100, card="invalid")

    def test_network_timeout(self, mocker):
        """Should handle payment gateway timeouts"""
        mocker.patch('src.api.gateway.charge', side_effect=TimeoutError)
        result = process_payment(amount=100, card="4111...")
        assert result.status == "error"
        assert result.retry_allowed is True
```

## Best Practices

- **Focus on one component at a time** - Don't try to test entire codebase at once
- **Review generated tests** - AI suggestions should be reviewed and refined
- **Run tests** - Make sure generated tests actually pass
- **Adjust coverage** - Add specific edge cases the AI might have missed
- **Integration tests** - Consider adding integration tests separately

## Test Quality Guidelines

Generated tests should:
- ✅ Have clear, descriptive names
- ✅ Test one thing per test
- ✅ Be independent (no test depends on another)
- ✅ Use proper assertions
- ✅ Include docstrings explaining what's being tested
- ✅ Cover happy path AND error cases

Remember: Tests are code too. Keep them maintainable, readable, and focused.
