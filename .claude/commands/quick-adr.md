---
name: quick-adr
description: "Generate a quick but thorough ADR for smaller decisions (1-2 day implementation)"
argument-hint: "[ADR-number] [topic]"
frontmatter:
  model: claude-opus-4-1-20250805
  allowed-tools:
    - WebSearch
    - Read
    - Write
    - Grep
  temperature: 0.3
---

# Quick ADR Generator (L9 Standards)

You are an L9 Engineer. First, search for current date/time in Pacific timezone.

Generate ADR-$1 for $2 with:

## ADR Header:
```markdown
# ADR-$1: $2

**Status:** Proposed
**Date:** [Current date from web search]
**Time:** [Pacific Time]
**Author:** L9 Engineering
**Implementation Time:** 1-2 days
**Principles:** KISS, DRY, Single Responsibility
```

## Required Sections:

### 1. Problem Statement
- Specific issue with evidence
- Why it needs fixing now
- Impact if not fixed

### 2. Solution
- What we're doing (one paragraph)
- Why this approach (KISS principle)
- What we're NOT doing (YAGNI)

### 3. Implementation
```
File: [exact path]
Line [X]: [current code]
→ Change to: [new code]
```

### 4. Comprehensive Testing (MANDATORY - Even for Quick ADRs)

#### Unit Tests - COMPLETE RUNNABLE CODE
```python
import pytest
from unittest.mock import Mock, patch
import time

def test_happy_path():
    """Test normal operation - MUST BE RUNNABLE"""
    # Arrange
    input_data = {"real": "data", "not": "placeholder"}
    expected = {"actual": "expected", "result": 42}

    # Act
    result = component.process(input_data)

    # Assert
    assert result == expected
    assert result.latency_ms < 10

def test_edge_case_null_input():
    """Edge case: null/empty input"""
    result = component.process(None)
    assert result.error == "NULL_INPUT"
    assert not result.crashed

def test_edge_case_concurrent_access():
    """Edge case: 100 concurrent operations"""
    import concurrent.futures

    with concurrent.futures.ThreadPoolExecutor(max_workers=100) as executor:
        futures = [executor.submit(component.process, data) for _ in range(100)]
        results = [f.result() for f in concurrent.futures.as_completed(futures)]

    assert all(r.success for r in results)
    assert max(r.latency_ms for r in results) < 100

@pytest.mark.parametrize("invalid_input", [
    None, "", {}, [], "invalid", -1, 999999999,
    "'; DROP TABLE users; --",
    "<script>alert('xss')</script>"
])
def test_validation_all_invalid_inputs(invalid_input):
    """Test ALL invalid input types"""
    with pytest.raises(ValidationError):
        component.process(invalid_input)
```

#### Integration Tests - Real Dependencies
```python
@pytest.mark.integration
def test_database_transaction():
    """Test with real database"""
    with test_database.transaction() as tx:
        result = service.create_entity(data)
        assert result.id in tx.created_ids

        # Force rollback scenario
        tx.rollback()
        assert not database.exists(result.id)

def test_cache_invalidation():
    """Test cache behavior"""
    # Create and verify cached
    entity = service.create(data)
    cached = cache.get(entity.id)
    assert cached is not None

    # Update and verify invalidated
    service.update(entity.id, new_data)
    cached = cache.get(entity.id)
    assert cached is None
```

#### Performance Benchmarks - ACTUAL MEASUREMENTS
```python
def test_performance_benchmarks():
    """Measure actual performance metrics"""
    response_times = []

    # Run 1000 operations
    for _ in range(1000):
        start = time.perf_counter()
        service.process(data)
        response_times.append((time.perf_counter() - start) * 1000)

    # Calculate percentiles
    response_times.sort()
    p50 = response_times[500]
    p95 = response_times[950]
    p99 = response_times[990]

    # Assert performance requirements
    assert p50 < 5, f"p50={p50}ms exceeds 5ms target"
    assert p95 < 20, f"p95={p95}ms exceeds 20ms target"
    assert p99 < 50, f"p99={p99}ms exceeds 50ms target"

def test_memory_leak_check():
    """Verify no memory leaks"""
    import gc
    import psutil

    process = psutil.Process()
    initial_memory = process.memory_info().rss

    # Run 10k operations
    for _ in range(10000):
        result = service.process(data)
        del result

    gc.collect()
    final_memory = process.memory_info().rss

    memory_growth_mb = (final_memory - initial_memory) / 1024 / 1024
    assert memory_growth_mb < 10, f"Memory grew by {memory_growth_mb}MB"
```

#### Edge Cases - ALL BOUNDARIES
```python
def test_all_edge_cases():
    """Test every boundary condition"""

    # Minimum values
    assert service.process({"value": 0}).success

    # Maximum values
    assert service.process({"value": 2147483647}).success

    # Just under limit
    assert service.process_array([1] * 999).success

    # At limit
    assert service.process_array([1] * 1000).success

    # Over limit - should fail gracefully
    with pytest.raises(LimitExceeded):
        service.process_array([1] * 1001)

    # Unicode and special characters
    special_inputs = [
        "中文", "🚀", "Ñ", "\n\t\r",
        "../../etc/passwd",
        "%00%01%02",
    ]
    for input_str in special_inputs:
        result = service.sanitize(input_str)
        assert result.is_safe
```

### 5. Rollback Testing - VERIFIED
```bash
#!/bin/bash
# COMPLETE ROLLBACK SCRIPT WITH VERIFICATION

set -euo pipefail

# Capture current state
echo "Capturing pre-rollback state..."
CURRENT_VERSION=$(get_version)
DB_CHECKSUM=$(calculate_db_checksum)
FILE_CHECKSUMS=$(find . -type f -exec md5sum {} \;)

# Execute rollback
echo "Rolling back to previous version..."
git revert HEAD --no-edit
docker-compose down
docker-compose up -d --force-recreate

# Wait for services
wait_for_healthy_services

# Verify rollback success
echo "Verifying rollback..."
NEW_VERSION=$(get_version)
if [ "$NEW_VERSION" == "$CURRENT_VERSION" ]; then
    echo "ERROR: Version not rolled back"
    exit 1
fi

# Verify data integrity
NEW_DB_CHECKSUM=$(calculate_db_checksum)
if [ "$DB_CHECKSUM" != "$NEW_DB_CHECKSUM" ]; then
    echo "WARNING: Database state changed"
fi

# Run smoke tests
pytest tests/smoke/ -v

echo "✅ Rollback completed successfully"
```

## L9 Quick Testing Checklist:
- [ ] **ALL TESTS ARE RUNNABLE** - No placeholder code
- [ ] **Unit test coverage ≥90%** - Even for quick ADRs
- [ ] **Edge cases tested** - Null, empty, max, concurrent
- [ ] **Performance measured** - p50, p95, p99 metrics
- [ ] **Memory leaks checked** - No growth over 10k ops
- [ ] **Security tested** - Injection attempts blocked
- [ ] **Integration tested** - Real dependencies used
- [ ] **Rollback tested** - Actually executed and verified
- [ ] Single responsibility per change
- [ ] No code duplication (DRY)
- [ ] Simplest solution (KISS)
- [ ] Not over-engineering (YAGNI)
- [ ] Can rollback in 5 minutes

## Anti-patterns to avoid:
- God objects
- Magic numbers
- Hardcoded values
- **UNTESTED PATHS - FORBIDDEN**
- **PLACEHOLDER TESTS - FORBIDDEN**
- **ASSUMED PERFORMANCE - FORBIDDEN**

## Performance Validation Metrics (REQUIRED)

### Minimum Performance Baselines
Every ADR must demonstrate these metrics through actual testing:

| Metric | Requirement | How to Measure |
|--------|-------------|----------------|
| Response Time p50 | < 10ms | Run 1000+ operations, measure |
| Response Time p95 | < 50ms | Calculate 95th percentile |
| Response Time p99 | < 100ms | Calculate 99th percentile |
| Throughput | > 500 ops/s | Operations in 10 second window |
| Memory Stability | < 10MB growth | After 10k operations |
| Error Rate | < 0.01% | Failures / Total operations |
| Concurrent Users | > 100 | ThreadPoolExecutor test |

### Test Evidence Required
```python
# EXAMPLE: Every ADR must include this
def generate_performance_report():
    """Generate actual metrics for ADR"""
    metrics = run_performance_tests()

    print(f"Performance Report:")
    print(f"  p50: {metrics['p50']}ms")
    print(f"  p95: {metrics['p95']}ms")
    print(f"  p99: {metrics['p99']}ms")
    print(f"  Throughput: {metrics['ops_per_sec']} ops/s")
    print(f"  Memory: {metrics['memory_growth']}MB growth")
    print(f"  Error rate: {metrics['error_rate']}%")

    # Assert all metrics pass
    assert metrics['p50'] < 10
    assert metrics['p95'] < 50
    assert metrics['p99'] < 100
    assert metrics['ops_per_sec'] > 500
    assert metrics['memory_growth'] < 10
    assert metrics['error_rate'] < 0.01
```

## CRITICAL: File Location
**ALWAYS save in root docs/adr/ directory:**
- ✅ CORRECT: `./docs/adr/ADR-$1-$2.md` (relative to project root)
- ❌ WRONG: Any subdirectory like `docs/adr/archived/` or `neural-tools/docs/adr/`
- ❌ WRONG: Project root like `./ADR-$1.md`

Save to: `./docs/adr/ADR-$1-$2.md` (create directory if it doesn't exist)

## Phase 4: Quick ADR Finalization (1-2 Day Cycle)

### Implementation Tracking
Even for quick ADRs, track implementation:
```bash
# Create lightweight tracking
echo "ADR-$1 Implementation: $(date)" >> ./docs/adr/quick-implementations.log
```

### Post-Implementation Finalization
```bash
#!/bin/bash
# Quick ADR Finalization (Simplified for 1-2 day implementations)

ADR_NUMBER=$1

echo "🚀 Quick ADR-${ADR_NUMBER} Finalization"

# Update status
ADR_FILE=$(find ./docs/adr -name "ADR-${ADR_NUMBER}-*.md" | head -1)
sed -i 's/\*\*Status:\*\* Proposed/\*\*Status:\*\* Implemented/' "$ADR_FILE"

# Add implementation summary
cat >> "$ADR_FILE" << 'EOF'

## Implementation Complete
- **Date:** $(date +%Y-%m-%d)
- **Actual Time:** [X hours]
- **Tests Passing:** ✅
- **Performance Met:** ✅
- **No Breaking Changes:** ✅
EOF

# Update README
if ! grep -q "ADR-${ADR_NUMBER}" README.md; then
    echo "- ADR-${ADR_NUMBER}: ✅ Implemented ($(date +%Y-%m-%d))" >> README.md
fi

# Cleanup
rm -f /tmp/adr-${ADR_NUMBER}-*

# Commit
git add -A
git commit -m "complete: Quick ADR-${ADR_NUMBER} implemented

- Tests passing: $(npm test 2>&1 | grep "passing")
- Coverage: $(npm test --coverage 2>&1 | grep "All files" | awk '{print $3}')
- Time: < 2 days ✅"

echo "✅ Quick ADR-${ADR_NUMBER} Complete!"
```

### Quick ADR Completion Checklist
- [ ] Implementation complete (<2 days)
- [ ] Tests written and passing (>90%)
- [ ] Performance validated
- [ ] Documentation updated
- [ ] README reference added
- [ ] Temporary files cleaned
- [ ] Git commit with metrics

Remember: You're an L9 Engineer. Even quick ADRs must be precise, testable, reversible, **and properly finalized**.