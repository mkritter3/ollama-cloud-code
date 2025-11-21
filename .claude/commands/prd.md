---
name: prd
description: "Create a Product Requirements Document for a new feature"
argument-hint: "[feature-name]"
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

# Product Requirements Document Generator

Create a clear, concise PRD that defines what you're building and why.

## Instructions

1. **Understand the feature** - Ask clarifying questions if the feature name is vague
2. **Research context** - Check existing code/docs to understand current state
3. **Define clearly** - Write a PRD with these sections:

### PRD Template

```markdown
# PRD: [Feature Name]

**Author:** [Your name/team]
**Date:** [Current date]
**Status:** Draft

## Problem Statement

What problem are we solving? Why is it important?

## Goals

What are we trying to achieve?
- Goal 1
- Goal 2
- Goal 3

## Non-Goals

What are we explicitly NOT doing in this version?
- Non-goal 1
- Non-goal 2

## User Stories

As a [user type], I want [goal] so that [benefit].

## Success Metrics

How will we measure success?
- Metric 1: [target]
- Metric 2: [target]

## Technical Considerations

High-level technical notes (not detailed implementation):
- Considerations about scale, performance, security
- Integration points
- Dependencies

## Open Questions

- Question 1?
- Question 2?

## Timeline

Rough estimate (if applicable)
```

## Output

- Create the PRD at `docs/prd/[feature-name].md`
- Create `docs/prd/` directory if it doesn't exist
- Use kebab-case for filenames
- Keep it concise - aim for 1-2 pages
- Focus on WHAT and WHY, not HOW

## Best Practices

- **Be specific** - "Improve performance" is vague. "Reduce API response time to <200ms" is clear.
- **User-focused** - Start with user needs, not technical solutions
- **Measurable** - Include concrete success metrics
- **Realistic** - Set achievable goals for this iteration
- **Collaborative** - List open questions for team discussion

Remember: A PRD defines the problem and goals. Implementation details come later!
