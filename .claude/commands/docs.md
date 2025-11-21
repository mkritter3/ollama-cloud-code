---
name: docs
description: "Generate documentation for code"
argument-hint: "[file-or-directory]"
frontmatter:
  model: claude-sonnet-4-5-20250929
  allowed-tools:
    - Read
    - Write
    - Edit
    - Grep
    - Glob
    - Bash
    - mcp__zen__docgen
  temperature: 0.3
---

# Documentation Generator

Generate comprehensive documentation for functions, classes, and modules.

## Usage

```bash
# Document a file
/docs src/api/handler.py

# Document a directory
/docs src/api/

# Document a specific function
/docs src/api/handler.py::process_payment
```

## What Gets Generated

**Uses zen MCP docgen for:**
- JSDoc/docstrings for functions and classes
- Parameter descriptions
- Return value documentation
- Example usage
- Complexity analysis (optional)
- Call flow documentation (optional)

## Documentation Style

The generator creates idiomatic docs for each language:

**Python:**
```python
def process_payment(amount: float, card: str) -> PaymentResult:
    """Process a payment transaction.

    Args:
        amount: Payment amount in USD (must be positive)
        card: Credit card number (validated against Luhn algorithm)

    Returns:
        PaymentResult object with status and transaction ID

    Raises:
        ValueError: If amount is negative or zero
        ValidationError: If card number is invalid
        GatewayError: If payment gateway is unreachable

    Example:
        >>> result = process_payment(100.0, "4111111111111111")
        >>> print(result.status)
        'success'

    Note:
        This function makes an external API call to the payment gateway.
        Timeouts are handled gracefully with retry logic.
    """
```

**JavaScript/TypeScript:**
```typescript
/**
 * Process a payment transaction
 *
 * @param {number} amount - Payment amount in USD (must be positive)
 * @param {string} card - Credit card number
 * @returns {Promise<PaymentResult>} Payment result with status and ID
 * @throws {ValidationError} If card number is invalid
 * @throws {GatewayError} If payment gateway is unreachable
 *
 * @example
 * const result = await processPayment(100, "4111111111111111");
 * console.log(result.status); // 'success'
 */
async function processPayment(amount, card) {
  // ...
}
```

## Options

The command supports options for documentation detail:

- **--complexity** - Include algorithmic complexity (Big O) analysis
- **--flow** - Include call flow/dependency documentation
- **--examples** - Include more usage examples
- **--update** - Update existing docs instead of creating new ones

## Best Practices

- **Document public APIs first** - Focus on functions/classes used by other modules
- **Keep it current** - Update docs when code changes
- **Be precise** - Document actual behavior, not intended behavior
- **Include edge cases** - Document special cases and limitations
- **Add examples** - Real-world usage examples are invaluable

## What Makes Good Documentation

✅ **Clear descriptions** - Explain what the code does, not how
✅ **Parameter details** - Type, purpose, constraints, default values
✅ **Return values** - What's returned and when
✅ **Exceptions/errors** - What can go wrong and why
✅ **Examples** - Show common usage patterns
✅ **Context** - When to use this vs alternatives

❌ **Avoid:**
- Restating the obvious (`// Adds 1 to x`)
- Outdated information
- Implementation details in public API docs
- Overly verbose explanations

## Documentation Workflow

1. **Run /docs on new code** - Generate initial documentation
2. **Review and refine** - AI suggestions are a starting point
3. **Add context** - Include business logic reasoning
4. **Update regularly** - Keep docs in sync with code

Remember: Good documentation saves time for future you and your team. Write docs you'd want to read.
