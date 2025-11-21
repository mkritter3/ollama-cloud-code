---
name: adr
description: "Document an architectural decision that was made"
argument-hint: "[decision-name]"
frontmatter:
  model: claude-sonnet-4-5-20250929
  allowed-tools:
    - WebSearch
    - Read
    - Write
    - Grep
    - Glob
  temperature: 0.3
---

# Architecture Decision Record (ADR) Generator

Document a significant architectural decision, including context, alternatives, and consequences.

## When to Create an ADR

- Choosing between significant technical alternatives (e.g., database, framework, architecture pattern)
- Making decisions with long-term consequences
- Decisions that are hard to reverse
- Choices that affect multiple team members

**Important:** ADRs document decisions that have been made (or are being made), not future planning.

## Instructions

1. **Understand the decision** - What was decided and why?
2. **Research alternatives** - What other options were considered?
3. **Document consequences** - What are the trade-offs?

### ADR Template (based on Michael Nygard format)

```markdown
# ADR-[number]: [Decision Title]

**Date:** [YYYY-MM-DD]
**Status:** [Proposed | Accepted | Deprecated | Superseded]
**Deciders:** [List of people involved in the decision]

## Context

What is the issue we're trying to solve? What factors are driving this decision?

Include relevant background:
- Current situation
- Requirements or constraints
- Technical/business drivers

## Decision

What did we decide to do?

Be specific and concise. This should be a clear statement of the decision.

## Alternatives Considered

What other options did we evaluate?

### Alternative 1: [Name]
- **Pros:**
  - Pro 1
  - Pro 2
- **Cons:**
  - Con 1
  - Con 2
- **Why not chosen:** Reason for rejection

### Alternative 2: [Name]
- **Pros:** ...
- **Cons:** ...
- **Why not chosen:** ...

## Consequences

What are the trade-offs and implications of this decision?

### Positive Consequences
- Benefit 1
- Benefit 2

### Negative Consequences
- Drawback 1
- Drawback 2

### Neutral Consequences
- Change 1
- Change 2

## Implementation Notes

Any key details about how to implement this decision.

## References

- Links to relevant docs, RFCs, or discussions
- Related ADRs
```

## Output

- Create the ADR at `docs/adr/YYYYMMDD-[decision-name].md`
- Create `docs/adr/` directory if it doesn't exist
- Use date prefix (YYYYMMDD) for chronological ordering
- Use kebab-case for decision name
- Auto-number if there's an existing ADR index

## ADR Numbering

If an `docs/adr/README.md` exists with an index, use the next sequential number.
Otherwise, use the date as the primary identifier.

## Best Practices

- **One decision per ADR** - Don't combine multiple unrelated decisions
- **Record the decision, not the implementation** - Focus on WHAT and WHY, not detailed HOW
- **Be honest about trade-offs** - Document both pros and cons
- **Keep it concise** - Aim for 1-3 pages
- **Update status** - Mark as Deprecated/Superseded when decision changes
- **Link related ADRs** - Reference earlier decisions that led to this one

Remember: ADRs are historical records. They capture the context at the time of the decision, helping future you (and your team) understand why things are the way they are.
