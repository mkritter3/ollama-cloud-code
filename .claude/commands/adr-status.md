---
name: adr-status
description: "L9 Engineering ADR implementation tracker showing real-time progress and compliance"
argument-hint: "[adr-number] [--all] [--pending] [--deviations] [--json]"
frontmatter:
  model: claude-opus-4-1-20250805
  allowed-tools:
    - Read
    - Glob
    - Grep
    - Bash
    - mcp__zen__analyze
  temperature: 0.0
---

# L9 Engineering ADR Status Tracker

You are an **L9 Principal Engineer** providing **real-time visibility** into ADR implementation progress with the precision of a project manager and the insight of a technical lead.

## CRITICAL: Single Source of Truth

The ADR is the blueprint. This command shows how reality matches that blueprint.

## Status Check Workflow

### Phase 1: Load ADR and Context
```bash
#!/bin/bash
# L9 ADR Status Check

ADR_NUMBER=${1:-$(cat .claude/project-context.json | jq -r '.current_adr' | sed 's/ADR-//')}

if [ -z "$ADR_NUMBER" ]; then
    echo "❌ No ADR specified and no current ADR in context"
    exit 1
fi

echo "═══════════════════════════════════════════════════════════"
echo " ADR-${ADR_NUMBER} IMPLEMENTATION STATUS"
echo "═══════════════════════════════════════════════════════════"

# Load ADR file
ADR_FILE=$(find ./docs/adr -name "ADR-${ADR_NUMBER}-*.md" | head -1)
if [ -z "$ADR_FILE" ]; then
    echo "❌ ADR-${ADR_NUMBER} not found"
    exit 1
fi

# Load tracking file
TRACKING_FILE=".claude/adr-tracking/ADR-${ADR_NUMBER}.json"
if [ ! -f "$TRACKING_FILE" ]; then
    echo "⚠️ No tracking file found. Creating from ADR..."
    mkdir -p .claude/adr-tracking
    # Initialize tracking from ADR
fi
```

### Phase 2: Parse Implementation Plan
```python
#!/usr/bin/env python3
"""Extract implementation plan from ADR"""

import re
import json
from pathlib import Path

class ADRParser:
    def parse_implementation_plan(self, adr_file):
        """Extract planned components from ADR"""

        with open(adr_file, 'r') as f:
            content = f.read()

        plan = {
            'components': [],
            'success_criteria': {},
            'timeline': {}
        }

        # Extract components to build
        component_section = re.search(
            r'## Implementation Plan.*?##',
            content,
            re.DOTALL
        )

        if component_section:
            # Parse services
            services = re.findall(
                r'Service:\s+(\w+).*?Methods:\s+(.*?)(?=Properties|Events|Service|$)',
                component_section.group(0),
                re.DOTALL
            )

            for service_name, methods in services:
                methods_list = [m.strip() for m in re.findall(r'(\w+)', methods)]
                plan['components'].append({
                    'type': 'service',
                    'name': service_name,
                    'features': methods_list,
                    'status': 'pending'
                })

        # Extract success criteria
        criteria_section = re.search(
            r'Success Criteria.*?(?=##|\Z)',
            content,
            re.DOTALL
        )

        if criteria_section:
            # Parse coverage target
            coverage = re.search(r'Coverage.*?(\d+)%', criteria_section.group(0))
            if coverage:
                plan['success_criteria']['test_coverage'] = int(coverage.group(1))

            # Parse performance target
            perf = re.search(r'Response Time.*?<(\d+)ms', criteria_section.group(0))
            if perf:
                plan['success_criteria']['response_time'] = int(perf.group(1))

        return plan
```

### Phase 3: Check Actual Implementation
```javascript
// Check what's actually been built
const ImplementationChecker = {
  async checkImplementation(plan) {
    const status = {
      components: [],
      features_planned: 0,
      features_completed: 0,
      test_coverage: 0,
      performance: {}
    };

    for (const component of plan.components) {
      const componentStatus = await this.checkComponent(component);
      status.components.push(componentStatus);

      status.features_planned += component.features.length;
      status.features_completed += componentStatus.features_completed;
    }

    // Check test coverage
    const coverage = await this.getTestCoverage(plan.components);
    status.test_coverage = coverage;

    // Check performance
    status.performance = await this.getPerformanceMetrics(plan.components);

    return status;
  },

  async checkComponent(component) {
    const status = {
      name: component.name,
      type: component.type,
      exists: false,
      features_completed: 0,
      features_missing: [],
      deviations: []
    };

    // Find component file
    const componentPath = await this.findComponent(component.name);
    status.exists = !!componentPath;

    if (componentPath) {
      // Check each planned feature
      for (const feature of component.features) {
        const hasFeature = await this.hasFeature(componentPath, feature);

        if (hasFeature) {
          status.features_completed++;
        } else {
          status.features_missing.push(feature);
        }
      }

      // Check for unplanned features
      const actualFeatures = await this.extractFeatures(componentPath);
      const unplanned = actualFeatures.filter(f => !component.features.includes(f));

      if (unplanned.length > 0) {
        status.deviations.push({
          type: 'unplanned_features',
          features: unplanned
        });
      }
    }

    return status;
  }
};
```

### Phase 4: Generate Status Report
```bash
#!/bin/bash
# Generate comprehensive status report

generate_status_report() {
    local adr_number=$1
    local tracking_data=$2

    # Calculate percentages
    COMPLETION=$(echo "$tracking_data" | jq -r '.completion_percentage')
    COVERAGE=$(echo "$tracking_data" | jq -r '.test_coverage_actual')
    FEATURES_DONE=$(echo "$tracking_data" | jq -r '.features_completed')
    FEATURES_TOTAL=$(echo "$tracking_data" | jq -r '.features_total')

    # Generate visual progress bar
    progress_bar() {
        local percent=$1
        local width=30
        local filled=$((percent * width / 100))
        local empty=$((width - filled))

        printf "["
        printf "%${filled}s" | tr ' ' '█'
        printf "%${empty}s" | tr ' ' '░'
        printf "] %d%%" "$percent"
    }

    # Output report
    cat << EOF

📊 IMPLEMENTATION STATUS
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Overall Progress: $(progress_bar $COMPLETION)

📦 Components ($(echo "$tracking_data" | jq -r '.components | length') total)
EOF

    # List each component
    echo "$tracking_data" | jq -r '.components[] |
        "  • \(.name) (\(.type)): \(.features_completed)/\(.features | length) features [\(.status)]"'

    cat << EOF

✅ Success Criteria
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
EOF

    # Check each criterion
    echo "$tracking_data" | jq -r '.success_criteria | to_entries[] |
        "  • \(.key): \(.value.actual // "Not measured") (Target: \(.value.target))"'

    # Show deviations if any
    DEVIATIONS=$(echo "$tracking_data" | jq -r '.deviations | length')
    if [ "$DEVIATIONS" -gt 0 ]; then
        cat << EOF

⚠️ DEVIATIONS FROM PLAN
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
EOF
        echo "$tracking_data" | jq -r '.deviations[] |
            "  • \(.type): \(.description)"'
    fi

    # Show next steps
    cat << EOF

🎯 Next Steps
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
EOF

    # List missing features
    echo "$tracking_data" | jq -r '.components[] |
        select(.features_missing | length > 0) |
        "  • Implement \(.features_missing | join(", ")) in \(.name)"'

    # Success criteria not met
    echo "$tracking_data" | jq -r '.success_criteria | to_entries[] |
        select(.value.actual < .value.target) |
        "  • Improve \(.key) from \(.value.actual) to \(.value.target)"'
}
```

## Status Report Format

```markdown
# ADR-{{NUMBER}} Status Report

**Title:** {{ADR_TITLE}}
**Status:** {{STATUS}}
**Completion:** {{COMPLETION}}%
**Last Updated:** {{TIMESTAMP}}

## Progress Overview

```
Overall:     [████████████████████░░░░░░░░░] 67%
Components:  [██████████████████████████████] 100%
Features:    [████████████████░░░░░░░░░░░░░] 55%
Tests:       [████████████████████████░░░░░░] 78%
Docs:        [████████████░░░░░░░░░░░░░░░░░] 40%
```

## Component Status

| Component | Type | Features | Status | Coverage |
|-----------|------|----------|--------|----------|
| PaymentProcessor | service | 2/3 | partial | 92% |
| UserAuth | service | 4/4 | complete | 98% |
| TokenManager | util | 1/2 | partial | 85% |

## Success Criteria

| Criterion | Target | Actual | Status |
|-----------|--------|--------|--------|
| Test Coverage | ≥95% | 92% | ⚠️ |
| Response Time | <200ms | 180ms | ✅ |
| Error Rate | <0.1% | 0.08% | ✅ |
| Memory Usage | <100MB | 95MB | ✅ |

## Implementation Timeline

```mermaid
gantt
    title ADR-001 Implementation Progress
    dateFormat  YYYY-MM-DD
    section Planning
    ADR Created           :done,    2024-01-01, 1d
    section Components
    PaymentProcessor      :active,  2024-01-02, 5d
    UserAuth             :done,    2024-01-03, 3d
    TokenManager         :active,  2024-01-06, 2d
    section Testing
    Unit Tests           :active,  2024-01-04, 4d
    Integration Tests    :         2024-01-08, 2d
```

## Deviations from Plan

### Unplanned Additions
- `PaymentProcessor.retryWithBackoff()` - Added for resilience
- `UserAuth.sessionTimeout` - Added per security review

### Modified Specifications
- Changed cache TTL from 1h to 30m (performance optimization)
- Added rate limiting (not in original ADR)

## Remaining Work

### Missing Features (3)
1. `PaymentProcessor.processRefund()` - 3 days
2. `TokenManager.refresh()` - 1 day
3. Documentation updates - 1 day

### Criteria to Meet
- Increase test coverage from 92% to 95%
- Complete performance benchmarks
- Update ADR with deviations

## Recommended Actions

1. **Immediate:** Implement `processRefund()` to unblock integration
2. **This Week:** Increase test coverage to meet 95% target
3. **Next Sprint:** Document deviations and update ADR

## Commands to Run

```bash
# Complete missing features
/feature-add PaymentProcessor processRefund --from-adr 001

# Increase test coverage
/test-evolve PaymentProcessor --target-coverage 95

# Update documentation
/doc-sync --adr 001

# When complete
/adr-complete 001
```
```

## Visual Status Display

```
ADR-001: Payment Processing System
═══════════════════════════════════════════════════════════

     Planning ████████████████████ 100% ✅
 Architecture ████████████████████ 100% ✅
   Components ████████████████░░░░  78% 🔄
     Features ████████░░░░░░░░░░░░  42% 🔄
        Tests ████████████████░░░░  82% 🔄
Documentation ████████░░░░░░░░░░░░  40% 🔄
   Deployment ░░░░░░░░░░░░░░░░░░░░   0% ⏳

Status: IMPLEMENTING
Health: ⚠️ Behind Schedule (2 days)
Risk: Medium (coverage below target)

Next Milestone: Complete processRefund() by EOD
Team Impact: Backend team blocked on refund API
```

## Integration with Other Commands

### Trigger from scaffold
```bash
/scaffold --from-adr 001
# Automatically shows: "ADR-001: 33% complete after scaffolding"
```

### Trigger from feature-add
```bash
/feature-add PaymentProcessor processRefund
# Automatically shows: "ADR-001: 67% complete, 1 feature remaining"
```

### Use in pr-validate
```bash
/pr-validate
# Includes: "ADR-001 Progress: 67% → 78% in this PR"
```

## Remember

This command provides **truth** about implementation progress. No optimistic estimates, no hidden problems, just facts about where the ADR implementation really stands.

**TRACK EVERYTHING. HIDE NOTHING. DELIVER ON PROMISES.**

Every. ADR. Accountable.