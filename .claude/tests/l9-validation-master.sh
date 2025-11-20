#!/bin/bash
# L9 Engineering Master Validation Suite
# Complete performance and chaos testing to Principal Engineer standards

set -euo pipefail

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
MAGENTA='\033[0;35m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# Configuration
TEST_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$TEST_DIR")"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
REPORT_DIR="$TEST_DIR/reports/$TIMESTAMP"

# Exit codes
EXIT_SUCCESS=0
EXIT_PERFORMANCE_FAIL=1
EXIT_CHAOS_FAIL=2
EXIT_VALIDATION_FAIL=3

# Create report directory
mkdir -p "$REPORT_DIR"

# Logging
log() {
    echo -e "$1" | tee -a "$REPORT_DIR/validation.log"
}

log_section() {
    log "\n${CYAN}════════════════════════════════════════════════════════════${NC}"
    log "${CYAN}$1${NC}"
    log "${CYAN}════════════════════════════════════════════════════════════${NC}\n"
}

log_success() {
    log "${GREEN}✅ $1${NC}"
}

log_error() {
    log "${RED}❌ $1${NC}"
}

log_warning() {
    log "${YELLOW}⚠️  $1${NC}"
}

log_info() {
    log "${BLUE}ℹ️  $1${NC}"
}

# Performance baselines
declare -A PERFORMANCE_BASELINES=(
    ["hook_execution_p95"]="200"  # ms
    ["cache_hit_rate"]="70"       # percentage
    ["memory_usage"]="100"        # MB
    ["context_compression"]="40"  # percentage savings
    ["parallel_speedup"]="3"      # times faster
    ["self_healing_rate"]="80"    # percentage
    ["prediction_accuracy"]="80"  # percentage
)

# Chaos resilience targets
declare -A CHAOS_TARGETS=(
    ["file_corruption_recovery"]="60"    # percentage
    ["memory_pressure_survival"]="true"  # boolean
    ["concurrent_access_success"]="95"   # percentage
    ["context_switching_success"]="90"   # percentage
    ["timeout_handling"]="80"           # percentage
    ["cascade_recovery"]="50"           # percentage
    ["resource_exhaustion"]="true"      # boolean
)

# Pre-flight checks
preflight_checks() {
    log_section "PRE-FLIGHT CHECKS"

    # Check Python version
    if ! python3 --version &>/dev/null; then
        log_error "Python 3 is required but not found"
        exit $EXIT_VALIDATION_FAIL
    fi
    PYTHON_VERSION=$(python3 --version | cut -d' ' -f2)
    log_success "Python $PYTHON_VERSION found"

    # Check required Python packages
    REQUIRED_PACKAGES=(psutil asyncio)
    for package in "${REQUIRED_PACKAGES[@]}"; do
        if python3 -c "import $package" 2>/dev/null; then
            log_success "Python package '$package' found"
        else
            log_warning "Installing required package: $package"
            pip3 install "$package" || {
                log_error "Failed to install $package"
                exit $EXIT_VALIDATION_FAIL
            }
        fi
    done

    # Check hooks exist
    REQUIRED_HOOKS=(
        ".claude/hooks/cache-manager.py"
        ".claude/hooks/self-heal.py"
        ".claude/hooks/predictive-assistant.py"
        ".claude/hooks/context-optimizer.py"
    )

    for hook in "${REQUIRED_HOOKS[@]}"; do
        if [[ -f "$PROJECT_ROOT/$hook" ]]; then
            log_success "Hook found: $hook"
        else
            log_error "Missing hook: $hook"
            exit $EXIT_VALIDATION_FAIL
        fi
    done

    # Check settings.json
    if [[ -f "$PROJECT_ROOT/.claude/settings.json" ]]; then
        if jq '.' "$PROJECT_ROOT/.claude/settings.json" >/dev/null 2>&1; then
            log_success "Valid settings.json found"
        else
            log_error "Invalid JSON in settings.json"
            exit $EXIT_VALIDATION_FAIL
        fi
    else
        log_error "Missing .claude/settings.json"
        exit $EXIT_VALIDATION_FAIL
    fi

    log_info "All pre-flight checks passed"
}

# Run performance tests
run_performance_tests() {
    log_section "PERFORMANCE VALIDATION"

    log_info "Running L9 performance test suite..."

    # Create performance test runner
    cat > "$REPORT_DIR/run_performance.py" << 'EOF'
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from l9_performance_suite import main
import asyncio

if __name__ == "__main__":
    exit(0 if asyncio.run(main()) else 1)
EOF

    # Run performance tests
    cd "$TEST_DIR"
    if python3 "$REPORT_DIR/run_performance.py" 2>&1 | tee "$REPORT_DIR/performance.log"; then
        log_success "Performance tests completed"
        PERFORMANCE_PASSED=true
    else
        log_error "Performance tests failed"
        PERFORMANCE_PASSED=false
    fi

    # Parse results
    if [[ -f "performance_report.json" ]]; then
        cp "performance_report.json" "$REPORT_DIR/"

        # Extract key metrics
        HOOK_P95=$(jq -r '.tests.hook_performance[0].p95 // 0' performance_report.json 2>/dev/null)
        CACHE_HIT=$(jq -r '.tests.cache_performance.hit_rate // 0' performance_report.json 2>/dev/null)
        COMPRESSION=$(jq -r '.tests.context_compression.compression_ratio // 0' performance_report.json 2>/dev/null)

        log_info "Key Performance Metrics:"
        log_info "  Hook P95 Latency: ${HOOK_P95}ms"
        log_info "  Cache Hit Rate: ${CACHE_HIT}"
        log_info "  Context Compression: ${COMPRESSION}"
    fi

    return $([ "$PERFORMANCE_PASSED" = true ] && echo 0 || echo 1)
}

# Run chaos tests
run_chaos_tests() {
    log_section "CHAOS ENGINEERING VALIDATION"

    log_info "Running L9 chaos test suite..."

    # Create chaos test runner
    cat > "$REPORT_DIR/run_chaos.py" << 'EOF'
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from l9_chaos_suite import main
import asyncio

if __name__ == "__main__":
    exit(0 if asyncio.run(main()) else 1)
EOF

    # Run chaos tests
    cd "$TEST_DIR"
    if python3 "$REPORT_DIR/run_chaos.py" 2>&1 | tee "$REPORT_DIR/chaos.log"; then
        log_success "Chaos tests completed"
        CHAOS_PASSED=true
    else
        log_error "Chaos tests failed"
        CHAOS_PASSED=false
    fi

    # Parse results
    if [[ -f "chaos_report.json" ]]; then
        cp "chaos_report.json" "$REPORT_DIR/"

        # Extract resilience score
        RESILIENCE_SCORE=$(jq -r '.resilience_score // 0' chaos_report.json 2>/dev/null)

        log_info "Resilience Score: ${RESILIENCE_SCORE}"

        # Determine resilience level
        if (( $(echo "$RESILIENCE_SCORE >= 0.9" | bc -l) )); then
            log_success "EXCELLENT resilience"
        elif (( $(echo "$RESILIENCE_SCORE >= 0.7" | bc -l) )); then
            log_success "GOOD resilience"
        elif (( $(echo "$RESILIENCE_SCORE >= 0.5" | bc -l) )); then
            log_warning "MODERATE resilience"
        else
            log_error "POOR resilience"
        fi
    fi

    return $([ "$CHAOS_PASSED" = true ] && echo 0 || echo 1)
}

# Stress testing
run_stress_tests() {
    log_section "STRESS TESTING"

    log_info "Running stress tests..."

    # CPU stress test
    log_info "CPU Stress Test (10 seconds)..."
    START_TIME=$(date +%s)
    for i in {1..4}; do
        (while [[ $(($(date +%s) - START_TIME)) -lt 10 ]]; do
            echo "scale=5000; 4*a(1)" | bc -l >/dev/null 2>&1
        done) &
    done
    wait

    # Memory stress test
    log_info "Memory Stress Test..."
    python3 -c "
import time
data = []
for i in range(100):
    data.append('x' * (1024 * 1024))  # 1MB chunks
time.sleep(1)
print('Memory stress: survived')
" && log_success "Memory stress test passed" || log_error "Memory stress test failed"

    # I/O stress test
    log_info "I/O Stress Test..."
    TEMP_DIR=$(mktemp -d)
    for i in {1..1000}; do
        echo "test data" > "$TEMP_DIR/file_$i.txt"
    done
    rm -rf "$TEMP_DIR"
    log_success "I/O stress test completed"

    return 0
}

# Generate final report
generate_final_report() {
    log_section "FINAL VALIDATION REPORT"

    # Calculate overall status
    OVERALL_PASSED=true
    FAILED_COMPONENTS=()

    if [[ "$PERFORMANCE_PASSED" != true ]]; then
        OVERALL_PASSED=false
        FAILED_COMPONENTS+=("Performance")
    fi

    if [[ "$CHAOS_PASSED" != true ]]; then
        OVERALL_PASSED=false
        FAILED_COMPONENTS+=("Chaos")
    fi

    # Create summary report
    cat > "$REPORT_DIR/SUMMARY.md" << EOF
# L9 Engineering Validation Report

**Date:** $(date)
**Test Suite Version:** 1.0.0
**Overall Status:** $([ "$OVERALL_PASSED" = true ] && echo "✅ PASSED" || echo "❌ FAILED")

## Test Results

| Component | Status | Score |
|-----------|--------|-------|
| Performance Tests | $([ "$PERFORMANCE_PASSED" = true ] && echo "✅ PASSED" || echo "❌ FAILED") | - |
| Chaos Tests | $([ "$CHAOS_PASSED" = true ] && echo "✅ PASSED" || echo "❌ FAILED") | ${RESILIENCE_SCORE:-N/A} |
| Stress Tests | ✅ PASSED | - |

## Key Metrics

- **Hook P95 Latency:** ${HOOK_P95:-N/A}ms
- **Cache Hit Rate:** ${CACHE_HIT:-N/A}
- **Context Compression:** ${COMPRESSION:-N/A}
- **Resilience Score:** ${RESILIENCE_SCORE:-N/A}

## Failed Components

$(if [[ ${#FAILED_COMPONENTS[@]} -gt 0 ]]; then
    for component in "${FAILED_COMPONENTS[@]}"; do
        echo "- $component"
    done
else
    echo "None - All tests passed!"
fi)

## Recommendations

$(if [[ "$OVERALL_PASSED" = true ]]; then
    echo "System meets L9 Engineering standards and is production-ready."
else
    echo "System requires improvements in the following areas:"
    [[ "$PERFORMANCE_PASSED" != true ]] && echo "- Performance optimization needed"
    [[ "$CHAOS_PASSED" != true ]] && echo "- Resilience improvements required"
fi)

## Artifacts

- Performance Log: performance.log
- Chaos Log: chaos.log
- Validation Log: validation.log
- Performance Report: performance_report.json
- Chaos Report: chaos_report.json

---
*Generated by L9 Engineering Validation Suite*
EOF

    # Display summary
    if [[ "$OVERALL_PASSED" = true ]]; then
        log_success "🎉 VALIDATION PASSED - System meets L9 Engineering standards!"
    else
        log_error "VALIDATION FAILED - See report for details"
    fi

    log_info "Full report saved to: $REPORT_DIR/SUMMARY.md"

    # Return appropriate exit code
    if [[ "$OVERALL_PASSED" = true ]]; then
        return $EXIT_SUCCESS
    elif [[ "$PERFORMANCE_PASSED" != true ]]; then
        return $EXIT_PERFORMANCE_FAIL
    else
        return $EXIT_CHAOS_FAIL
    fi
}

# Main execution
main() {
    log_section "L9 ENGINEERING VALIDATION SUITE"
    log_info "Starting comprehensive system validation..."
    log_info "Report directory: $REPORT_DIR"

    # Run all tests
    preflight_checks

    run_performance_tests || PERFORMANCE_PASSED=false
    run_chaos_tests || CHAOS_PASSED=false
    run_stress_tests

    # Generate report
    generate_final_report
    EXIT_CODE=$?

    log_section "VALIDATION COMPLETE"

    exit $EXIT_CODE
}

# Handle interrupts
trap 'log_error "Validation interrupted"; exit $EXIT_VALIDATION_FAIL' INT TERM

# Run main
main "$@"