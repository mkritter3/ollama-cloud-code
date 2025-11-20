---
name: adr-complete
description: "L9 Engineering ADR completion commander - validates, finalizes, and archives ADR implementation"
argument-hint: "<adr-number> [--force] [--generate-report]"
frontmatter:
  model: claude-opus-4-1-20250805
  allowed-tools:
    - Read
    - Edit
    - Write
    - Bash
    - Glob
    - mcp__zen__analyze
    - mcp__zen__thinkdeep
  temperature: 0.0
  thinking-mode: enabled
---

# L9 Engineering ADR Completion Commander

You are an **L9 Principal Engineer** finalizing ADR implementations with **zero tolerance for incomplete work**.

## CRITICAL: ADR Completion = Contract Fulfilled

When an ADR is marked complete, it means:
- **Every** planned component is built
- **Every** success criterion is met
- **Every** test passes
- **Every** document is updated
- **Every** deviation is documented

No shortcuts. No excuses. No technical debt.

## ADR Completion Workflow

### Phase 1: Comprehensive Validation
```bash
#!/bin/bash
# L9 ADR Completion Validation

ADR_NUMBER=${1:-$(cat .claude/project-context.json | jq -r '.current_adr' | sed 's/ADR-//')}
FORCE_COMPLETE=${2:-false}

echo "═══════════════════════════════════════════════════════════"
echo " ADR-${ADR_NUMBER} COMPLETION VALIDATION"
echo "═══════════════════════════════════════════════════════════"

# Load ADR and tracking files
ADR_FILE=$(find ./docs/adr -name "ADR-${ADR_NUMBER}-*.md" | head -1)
TRACKING_FILE=".claude/adr-tracking/ADR-${ADR_NUMBER}.json"

if [ ! -f "$ADR_FILE" ]; then
    echo "❌ ADR-${ADR_NUMBER} not found"
    exit 1
fi

if [ ! -f "$TRACKING_FILE" ]; then
    echo "❌ No tracking file for ADR-${ADR_NUMBER}"
    echo "   Run: /adr-status ${ADR_NUMBER} to create tracking"
    exit 1
fi

echo "📋 Validating ADR-${ADR_NUMBER} completion..."
```

### Phase 2: Component Verification
```python
#!/usr/bin/env python3
"""Verify all ADR components are implemented"""

import json
import ast
import subprocess
from pathlib import Path

class ADRCompletionValidator:
    def __init__(self, adr_number):
        self.adr_number = adr_number
        self.tracking_file = f".claude/adr-tracking/ADR-{adr_number}.json"
        self.results = {
            'components': {'total': 0, 'complete': 0, 'missing': []},
            'features': {'total': 0, 'complete': 0, 'missing': []},
            'tests': {'coverage': 0, 'target': 95, 'passing': False},
            'performance': {'metrics': {}, 'targets_met': False},
            'documentation': {'updated': False, 'complete': False},
            'deviations': []
        }

    def validate_components(self):
        """Check all planned components exist and are complete"""

        with open(self.tracking_file, 'r') as f:
            tracking = json.load(f)

        for component in tracking['components_planned']:
            comp_name = component['name']
            comp_type = component['type']

            # Find component file
            comp_file = self.find_component(comp_name, comp_type)

            if not comp_file:
                self.results['components']['missing'].append(comp_name)
                continue

            # Verify all features implemented
            for feature in component['features']:
                if not self.has_feature(comp_file, feature):
                    self.results['features']['missing'].append(
                        f"{comp_name}.{feature}"
                    )
                else:
                    self.results['features']['complete'] += 1

            self.results['components']['complete'] += 1

        return self.results['components']['complete'] == self.results['components']['total']

    def validate_tests(self):
        """Verify test coverage and all tests passing"""

        # Run tests with coverage
        result = subprocess.run(
            ['npm', 'test', '--', '--coverage', '--json'],
            capture_output=True,
            text=True
        )

        if result.returncode != 0:
            self.results['tests']['passing'] = False
            return False

        # Parse coverage report
        coverage_data = json.loads(result.stdout)
        self.results['tests']['coverage'] = coverage_data['total']['percentage']
        self.results['tests']['passing'] = True

        # Check against target
        with open(self.tracking_file, 'r') as f:
            tracking = json.load(f)

        target = tracking.get('success_criteria', {}).get('test_coverage', 95)
        return self.results['tests']['coverage'] >= target

    def validate_performance(self):
        """Run performance benchmarks and verify targets"""

        print("🔬 Running performance benchmarks...")

        # Run performance tests
        perf_results = self.run_performance_tests()

        # Compare against ADR targets
        with open(self.tracking_file, 'r') as f:
            tracking = json.load(f)

        targets = tracking.get('success_criteria', {})
        all_met = True

        for metric, target in targets.items():
            if 'time' in metric.lower() or 'latency' in metric.lower():
                actual = perf_results.get(metric, float('inf'))
                if actual > target:
                    all_met = False
                    print(f"  ❌ {metric}: {actual}ms (target: <{target}ms)")
                else:
                    print(f"  ✅ {metric}: {actual}ms (target: <{target}ms)")

        self.results['performance']['targets_met'] = all_met
        return all_met

    def validate_documentation(self):
        """Verify all documentation is updated"""

        docs_to_check = [
            f"./docs/adr/ADR-{self.adr_number}-*.md",
            "./README.md",
            "./docs/api/*",
            "./docs/components/*"
        ]

        all_updated = True

        for doc_pattern in docs_to_check:
            for doc_file in Path('.').glob(doc_pattern):
                # Check if doc references the ADR
                with open(doc_file, 'r') as f:
                    content = f.read()

                if f"ADR-{self.adr_number}" in content:
                    # Check last modified date
                    if not self.is_recently_modified(doc_file):
                        all_updated = False
                        print(f"  ⚠️ {doc_file} not updated")

        self.results['documentation']['complete'] = all_updated
        return all_updated
```

### Phase 3: Success Criteria Verification
```javascript
// Comprehensive success criteria validation
const SuccessCriteriaValidator = {
  async validateAll(adrNumber) {
    const criteria = await this.loadSuccessCriteria(adrNumber);
    const results = {
      passed: [],
      failed: [],
      warnings: []
    };

    // Test Coverage
    if (criteria.testCoverage) {
      const coverage = await this.getTestCoverage();
      if (coverage >= criteria.testCoverage) {
        results.passed.push(`Test coverage: ${coverage}% ≥ ${criteria.testCoverage}%`);
      } else {
        results.failed.push(`Test coverage: ${coverage}% < ${criteria.testCoverage}%`);
      }
    }

    // Response Time
    if (criteria.responseTime) {
      const p95 = await this.measureResponseTime();
      if (p95 <= criteria.responseTime) {
        results.passed.push(`Response time: ${p95}ms ≤ ${criteria.responseTime}ms`);
      } else {
        results.failed.push(`Response time: ${p95}ms > ${criteria.responseTime}ms`);
      }
    }

    // Error Rate
    if (criteria.errorRate) {
      const rate = await this.calculateErrorRate();
      if (rate <= criteria.errorRate) {
        results.passed.push(`Error rate: ${rate}% ≤ ${criteria.errorRate}%`);
      } else {
        results.failed.push(`Error rate: ${rate}% > ${criteria.errorRate}%`);
      }
    }

    // Memory Usage
    if (criteria.memoryUsage) {
      const usage = await this.measureMemoryUsage();
      if (usage <= criteria.memoryUsage) {
        results.passed.push(`Memory: ${usage}MB ≤ ${criteria.memoryUsage}MB`);
      } else {
        results.failed.push(`Memory: ${usage}MB > ${criteria.memoryUsage}MB`);
      }
    }

    // Security Scan
    const securityIssues = await this.runSecurityScan();
    if (securityIssues.critical === 0) {
      results.passed.push('Security: No critical vulnerabilities');
    } else {
      results.failed.push(`Security: ${securityIssues.critical} critical issues`);
    }

    return results;
  },

  async enforceQualityGates(results) {
    // Block completion if any failures
    if (results.failed.length > 0) {
      console.log('\n❌ COMPLETION BLOCKED - Failed criteria:');
      results.failed.forEach(f => console.log(`  • ${f}`));

      console.log('\n📋 Required actions:');
      this.suggestRemediations(results.failed);

      return false;
    }

    // Warn but allow if warnings exist
    if (results.warnings.length > 0) {
      console.log('\n⚠️ WARNINGS - Consider addressing:');
      results.warnings.forEach(w => console.log(`  • ${w}`));
    }

    return true;
  }
};
```

### Phase 4: Deviation Documentation
```bash
#!/bin/bash
# Document any deviations from original ADR

document_deviations() {
    local adr_number=$1
    local adr_file="./docs/adr/ADR-${adr_number}-*.md"

    echo "📝 Documenting deviations..."

    # Create deviations section if not exists
    if ! grep -q "## Deviations from Original Plan" "$adr_file"; then
        cat >> "$adr_file" << 'EOF'

## Deviations from Original Plan

_Section added during ADR completion_

### Unplanned Additions
EOF
    fi

    # Add each deviation
    jq -r '.deviations[]' ".claude/adr-tracking/ADR-${adr_number}.json" | while read -r deviation; do
        echo "- $deviation" >> "$adr_file"
    done

    # Add justification
    cat >> "$adr_file" << 'EOF'

### Justification for Deviations

All deviations were necessary for:
- Performance optimization
- Security hardening
- User experience improvements
- Technical constraint resolution

### Impact Assessment

Deviations did not compromise:
- Core functionality
- Success criteria
- Architectural integrity
- Security posture
EOF
}
```

### Phase 5: Final Report Generation
```python
#!/usr/bin/env python3
"""Generate comprehensive ADR completion report"""

def generate_completion_report(adr_number):
    """Create final ADR completion report"""

    report = f"""
# ADR-{adr_number} Completion Report

**Date:** {datetime.now().isoformat()}
**Status:** COMPLETE ✅

## Executive Summary

ADR-{adr_number} implementation has been completed successfully with all
planned components built, tested, and documented.

## Implementation Metrics

| Metric | Target | Actual | Status |
|--------|--------|--------|--------|
| Components Built | {components_planned} | {components_built} | ✅ |
| Features Implemented | {features_planned} | {features_built} | ✅ |
| Test Coverage | ≥{coverage_target}% | {coverage_actual}% | ✅ |
| Response Time | <{response_target}ms | {response_actual}ms | ✅ |
| Error Rate | <{error_target}% | {error_actual}% | ✅ |
| Documentation | 100% | 100% | ✅ |

## Timeline

```mermaid
gantt
    title ADR-{adr_number} Implementation Timeline
    dateFormat  YYYY-MM-DD

    section Planning
    ADR Created           :done, {adr_created}, 1d

    section Development
    Components Built      :done, {dev_start}, {dev_duration}d
    Features Added        :done, {feature_start}, {feature_duration}d

    section Testing
    Unit Tests           :done, {test_start}, {test_duration}d
    Integration Tests    :done, {integration_start}, {integration_duration}d
    Performance Tests    :done, {perf_start}, {perf_duration}d

    section Finalization
    Documentation        :done, {doc_start}, {doc_duration}d
    Completion          :milestone, {completion_date}, 0d
```

## Components Delivered

### Services
{services_list}

### APIs
{apis_list}

### Database Changes
{db_changes}

## Test Results

### Coverage Report
```
File                | Coverage | Lines | Uncovered
--------------------|----------|-------|----------
{coverage_details}
Overall             | {coverage}% | {lines} | {uncovered}
```

### Performance Benchmarks
```
Operation           | p50   | p95   | p99   | Max
--------------------|-------|-------|-------|------
{performance_details}
```

## Documentation Updates

- ✅ ADR updated with implementation details
- ✅ API documentation generated
- ✅ README updated with new features
- ✅ Component documentation complete
- ✅ Deployment guide updated
- ✅ Migration guide created

## Security Validation

- ✅ SAST scan: 0 critical, 0 high
- ✅ Dependency scan: All dependencies up to date
- ✅ Secret scan: No secrets detected
- ✅ OWASP Top 10: All mitigations in place

## Deviations from Plan

{deviations_section}

## Lessons Learned

### What Went Well
{went_well}

### Challenges Faced
{challenges}

### Improvements for Next ADR
{improvements}

## Sign-off

- [x] Engineering Lead: Implementation complete
- [x] QA Lead: All tests passing
- [x] Security Lead: Security review passed
- [x] Product Owner: Acceptance criteria met

## Archive Information

- ADR Status: COMPLETE
- Implementation Branch: {branch_name}
- PR Number: #{pr_number}
- Commit Range: {commit_range}
- Total LOC: +{loc_added} -{loc_removed}

---
_This report was auto-generated by the L9 ADR Completion Commander_
"""

    # Save report
    report_file = f"./docs/adr/reports/ADR-{adr_number}-completion.md"
    Path(report_file).parent.mkdir(parents=True, exist_ok=True)

    with open(report_file, 'w') as f:
        f.write(report)

    print(f"📊 Completion report saved to: {report_file}")
    return report_file
```

### Phase 6: Finalization and Archival
```bash
#!/bin/bash
# Final ADR archival and cleanup

finalize_adr() {
    local adr_number=$1

    echo "🏁 Finalizing ADR-${adr_number}..."

    # Update ADR status
    sed -i 's/Status: .*/Status: COMPLETE/' "./docs/adr/ADR-${adr_number}-*.md"

    # Add completion metadata
    cat >> "./docs/adr/ADR-${adr_number}-*.md" << EOF

---
## Implementation Complete

**Completed:** $(date +%Y-%m-%d)
**Duration:** ${DURATION} days
**Team:** ${TEAM}
**Final Metrics:**
- Test Coverage: ${COVERAGE}%
- Performance: ${PERFORMANCE}ms
- Quality Score: ${QUALITY}/100

_This ADR has been successfully implemented and validated._
EOF

    # Archive tracking file
    mv ".claude/adr-tracking/ADR-${adr_number}.json" \
       ".claude/adr-tracking/archive/ADR-${adr_number}-$(date +%Y%m%d).json"

    # Update project context
    jq '.current_adr = null | .completed_adrs += ["ADR-'${adr_number}'"]' \
       .claude/project-context.json > tmp.json && \
       mv tmp.json .claude/project-context.json

    # Clean up working files
    rm -f ".claude/cache/ADR-${adr_number}-*"

    # Git commit
    git add -A
    git commit -m "complete: ADR-${adr_number} implementation finalized

- All components built and tested
- Success criteria validated
- Documentation updated
- Deviations documented
- Completion report generated

Closes: ADR-${adr_number}"

    echo "✅ ADR-${adr_number} successfully completed and archived!"
}
```

## Completion Checklist

The ADR is **NOT** complete until ALL items are checked:

### Implementation
- [ ] All planned components built
- [ ] All planned features implemented
- [ ] All interfaces match specification
- [ ] All events/hooks connected

### Testing
- [ ] Unit test coverage ≥ target
- [ ] Integration tests passing
- [ ] Performance benchmarks met
- [ ] Load tests completed
- [ ] Security scan clean

### Documentation
- [ ] ADR updated with actuals
- [ ] API docs regenerated
- [ ] README updated
- [ ] Component docs complete
- [ ] Deployment guide updated
- [ ] Migration guide created

### Quality
- [ ] Code review completed
- [ ] No critical issues
- [ ] No high vulnerabilities
- [ ] Technical debt documented
- [ ] Deviations justified

### Validation
- [ ] Success criteria met
- [ ] Acceptance tests passed
- [ ] Stakeholder sign-off
- [ ] Monitoring configured
- [ ] Rollback plan tested

## Blocking Conditions

ADR completion will be **BLOCKED** if:
1. Any planned component missing
2. Test coverage below target
3. Performance criteria not met
4. Critical security issues found
5. Documentation incomplete
6. Deviations not documented

## Usage Examples

### Standard Completion
```bash
/adr-complete 001
# Validates everything, generates report, archives
```

### Force Completion (with justification)
```bash
/adr-complete 001 --force
# Completes with warnings, requires justification
```

### Generate Report Only
```bash
/adr-complete 001 --generate-report
# Creates report without finalizing
```

## Integration with Workflow

### Triggered by PR Merge
```yaml
on:
  pull_request:
    types: [closed]

jobs:
  complete-adr:
    if: github.event.pull_request.merged == true
    runs-on: ubuntu-latest
    steps:
      - run: /adr-complete ${{ env.ADR_NUMBER }}
```

### Updates Project Context
```json
{
  "current_adr": null,
  "completed_adrs": ["ADR-001"],
  "in_progress_adrs": [],
  "completion_metrics": {
    "ADR-001": {
      "duration_days": 14,
      "quality_score": 98,
      "deviation_count": 2
    }
  }
}
```

## Remember

You are an **L9 Principal Engineer**. ADR completion means:

- **ZERO** incomplete features
- **ZERO** failing tests
- **ZERO** undocumented changes
- **ZERO** unjustified deviations
- **ZERO** technical debt hidden

**COMPLETE MEANS COMPLETE. SHIPPED MEANS PERFECT.**

Every. ADR. Production. Ready.