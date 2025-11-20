"""Unit tests for circuit breaker pattern

Tests state transitions, fault tolerance, and recovery behavior.
"""
import pytest
import asyncio
import time
from proxy.resilience.circuit_breaker import (
    CircuitBreaker,
    CircuitBreakerConfig,
    CircuitBreakerError,
    CircuitState,
)


class TestCircuitBreakerConfig:
    """Test circuit breaker configuration validation"""

    def test_valid_config(self):
        """Test valid configuration"""
        config = CircuitBreakerConfig(
            failure_threshold=5,
            success_threshold=2,
            timeout=60.0,
            window_size=10,
        )
        assert config.failure_threshold == 5
        assert config.success_threshold == 2
        assert config.timeout == 60.0
        assert config.window_size == 10

    def test_invalid_failure_threshold(self):
        """Test invalid failure threshold"""
        with pytest.raises(ValueError, match="failure_threshold must be >= 1"):
            CircuitBreakerConfig(failure_threshold=0)

    def test_invalid_success_threshold(self):
        """Test invalid success threshold"""
        with pytest.raises(ValueError, match="success_threshold must be >= 1"):
            CircuitBreakerConfig(success_threshold=0)

    def test_invalid_timeout(self):
        """Test invalid timeout"""
        with pytest.raises(ValueError, match="timeout must be > 0"):
            CircuitBreakerConfig(timeout=0.0)

    def test_window_smaller_than_threshold(self):
        """Test window size validation"""
        with pytest.raises(ValueError, match="window_size must be >= failure_threshold"):
            CircuitBreakerConfig(failure_threshold=10, window_size=5)


class TestCircuitBreakerStates:
    """Test circuit breaker state machine"""

    def test_initial_state_closed(self):
        """Test circuit breaker starts in CLOSED state"""
        cb = CircuitBreaker("test", CircuitBreakerConfig())
        assert cb.state == CircuitState.CLOSED
        assert cb.is_closed
        assert not cb.is_open
        assert not cb.is_half_open

    def test_successful_calls_stay_closed(self):
        """Test successful calls keep circuit closed"""
        cb = CircuitBreaker("test", CircuitBreakerConfig(failure_threshold=3))

        for i in range(10):
            result = cb.call(lambda: f"success-{i}")
            assert result == f"success-{i}"
            assert cb.is_closed

        assert cb.stats.successful_calls == 10
        assert cb.stats.failed_calls == 0

    def test_transition_to_open_after_failures(self):
        """Test circuit opens after failure threshold"""
        cb = CircuitBreaker("test", CircuitBreakerConfig(failure_threshold=3, window_size=5))

        # Cause 3 failures
        for i in range(3):
            with pytest.raises(ValueError):
                cb.call(lambda: (_ for _ in ()).throw(ValueError("fail")))

        # Circuit should now be OPEN
        assert cb.is_open
        assert cb.stats.failed_calls == 3

    def test_reject_calls_when_open(self):
        """Test circuit rejects calls when OPEN"""
        cb = CircuitBreaker("test", CircuitBreakerConfig(failure_threshold=2))

        # Trigger open state
        for i in range(2):
            with pytest.raises(ValueError):
                cb.call(lambda: (_ for _ in ()).throw(ValueError("fail")))

        assert cb.is_open

        # Next call should be rejected
        with pytest.raises(CircuitBreakerError, match="is OPEN"):
            cb.call(lambda: "should not execute")

        assert cb.stats.rejected_calls == 1

    def test_transition_to_half_open_after_timeout(self):
        """Test circuit transitions to HALF_OPEN after timeout"""
        cb = CircuitBreaker("test", CircuitBreakerConfig(
            failure_threshold=2,
            timeout=0.1  # 100ms timeout
        ))

        # Trigger open state
        for i in range(2):
            with pytest.raises(ValueError):
                cb.call(lambda: (_ for _ in ()).throw(ValueError("fail")))

        assert cb.is_open

        # Wait for timeout
        time.sleep(0.15)

        # Check state (should auto-transition to HALF_OPEN)
        assert cb.is_half_open

    def test_half_open_to_closed_on_success(self):
        """Test circuit closes after successes in HALF_OPEN"""
        cb = CircuitBreaker("test", CircuitBreakerConfig(
            failure_threshold=2,
            success_threshold=2,
            timeout=0.1
        ))

        # Open the circuit
        for i in range(2):
            with pytest.raises(ValueError):
                cb.call(lambda: (_ for _ in ()).throw(ValueError("fail")))

        assert cb.is_open

        # Wait and transition to HALF_OPEN
        time.sleep(0.15)
        assert cb.is_half_open

        # Two successful calls should close it
        cb.call(lambda: "success1")
        assert cb.is_half_open  # Still half-open after 1 success

        cb.call(lambda: "success2")
        assert cb.is_closed  # Closed after 2 successes

    def test_half_open_to_open_on_failure(self):
        """Test circuit reopens on failure in HALF_OPEN"""
        cb = CircuitBreaker("test", CircuitBreakerConfig(
            failure_threshold=2,
            timeout=0.1
        ))

        # Open the circuit
        for i in range(2):
            with pytest.raises(ValueError):
                cb.call(lambda: (_ for _ in ()).throw(ValueError("fail")))

        # Wait and transition to HALF_OPEN
        time.sleep(0.15)
        assert cb.is_half_open

        # Any failure should reopen
        with pytest.raises(ValueError):
            cb.call(lambda: (_ for _ in ()).throw(ValueError("fail again")))

        assert cb.is_open


class TestCircuitBreakerAsync:
    """Test async circuit breaker functionality"""

    @pytest.mark.asyncio
    async def test_async_successful_call(self):
        """Test successful async call"""
        cb = CircuitBreaker("test-async", CircuitBreakerConfig())

        async def async_success():
            await asyncio.sleep(0.01)
            return "async result"

        result = await cb.call_async(async_success)
        assert result == "async result"
        assert cb.stats.successful_calls == 1

    @pytest.mark.asyncio
    async def test_async_failed_call(self):
        """Test failed async call"""
        cb = CircuitBreaker("test-async", CircuitBreakerConfig())

        async def async_fail():
            await asyncio.sleep(0.01)
            raise ValueError("async failure")

        with pytest.raises(ValueError, match="async failure"):
            await cb.call_async(async_fail)

        assert cb.stats.failed_calls == 1

    @pytest.mark.asyncio
    async def test_async_circuit_opens(self):
        """Test circuit opens after async failures"""
        cb = CircuitBreaker("test-async", CircuitBreakerConfig(failure_threshold=3))

        async def async_fail():
            raise ValueError("fail")

        # Trigger failures
        for i in range(3):
            with pytest.raises(ValueError):
                await cb.call_async(async_fail)

        assert cb.is_open

        # Next call should be rejected
        with pytest.raises(CircuitBreakerError):
            await cb.call_async(async_fail)


class TestCircuitBreakerStats:
    """Test circuit breaker statistics and health"""

    def test_stats_tracking(self):
        """Test statistics are tracked correctly"""
        cb = CircuitBreaker("test", CircuitBreakerConfig(failure_threshold=5))

        # 3 successes
        for i in range(3):
            cb.call(lambda: "ok")

        # 2 failures
        for i in range(2):
            with pytest.raises(ValueError):
                cb.call(lambda: (_ for _ in ()).throw(ValueError()))

        assert cb.stats.total_calls == 5
        assert cb.stats.successful_calls == 3
        assert cb.stats.failed_calls == 2

    def test_get_health(self):
        """Test health status reporting"""
        cb = CircuitBreaker("test", CircuitBreakerConfig(
            failure_threshold=3,
            success_threshold=2,
            timeout=60.0
        ))

        health = cb.get_health()

        assert health["name"] == "test"
        assert health["state"] == "closed"
        assert health["is_healthy"] is True
        assert "stats" in health
        assert "config" in health
        assert health["config"]["failure_threshold"] == 3
        assert health["config"]["success_threshold"] == 2

    def test_health_when_open(self):
        """Test health status when circuit is open"""
        cb = CircuitBreaker("test", CircuitBreakerConfig(failure_threshold=2, timeout=60.0))

        # Open the circuit
        for i in range(2):
            with pytest.raises(ValueError):
                cb.call(lambda: (_ for _ in ()).throw(ValueError()))

        health = cb.get_health()
        assert health["state"] == "open"
        assert health["is_healthy"] is False
        assert "time_until_retry" in health
        assert health["time_until_retry"] <= 60.0

    def test_failure_rate_calculation(self):
        """Test failure rate calculation"""
        cb = CircuitBreaker("test", CircuitBreakerConfig())

        # 7 successes, 3 failures = 30% failure rate
        for i in range(7):
            cb.call(lambda: "ok")
        for i in range(3):
            with pytest.raises(ValueError):
                cb.call(lambda: (_ for _ in ()).throw(ValueError()))

        health = cb.get_health()
        assert health["stats"]["failure_rate"] == 0.3


class TestCircuitBreakerReset:
    """Test manual reset functionality"""

    def test_manual_reset(self):
        """Test manual reset clears state"""
        cb = CircuitBreaker("test", CircuitBreakerConfig(failure_threshold=2))

        # Open the circuit
        for i in range(2):
            with pytest.raises(ValueError):
                cb.call(lambda: (_ for _ in ()).throw(ValueError()))

        assert cb.is_open

        # Manual reset
        cb.reset()

        assert cb.is_closed
        assert cb.stats.state_transitions >= 2  # CLOSED→OPEN→CLOSED


class TestCircuitBreakerEdgeCases:
    """Test edge cases and error conditions"""

    def test_exception_propagation(self):
        """Test original exceptions are propagated"""
        cb = CircuitBreaker("test", CircuitBreakerConfig())

        class CustomError(Exception):
            pass

        with pytest.raises(CustomError):
            cb.call(lambda: (_ for _ in ()).throw(CustomError("custom")))

    def test_rolling_window(self):
        """Test rolling window behavior"""
        cb = CircuitBreaker("test", CircuitBreakerConfig(
            failure_threshold=3,
            window_size=5
        ))

        # 2 failures, 3 successes (in window: F F S S S)
        for i in range(2):
            with pytest.raises(ValueError):
                cb.call(lambda: (_ for _ in ()).throw(ValueError()))

        for i in range(3):
            cb.call(lambda: "ok")

        # Circuit should still be closed (only 2 failures in window)
        assert cb.is_closed

        # 3 more failures (in window: S S F F F) - should open
        for i in range(3):
            with pytest.raises(ValueError):
                cb.call(lambda: (_ for _ in ()).throw(ValueError()))

        assert cb.is_open
