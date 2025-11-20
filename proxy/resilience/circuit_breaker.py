"""Circuit Breaker pattern for fault tolerance

Prevents cascading failures by failing fast when a service is unavailable.
Uses a state machine with three states:
- CLOSED: Normal operation, requests pass through
- OPEN: Service failing, requests fail immediately
- HALF_OPEN: Testing if service recovered

Based on the original pattern by Michael Nygard (Release It!)
"""
import logging
import time
from enum import Enum
from typing import Callable, TypeVar, Any
from dataclasses import dataclass, field
from collections import deque

logger = logging.getLogger(__name__)

# Optional metrics integration (imported lazily to avoid circular deps)
_metrics_module = None

def _get_metrics():
    """Lazy import of metrics module"""
    global _metrics_module
    if _metrics_module is None:
        try:
            from proxy.monitoring import metrics as _metrics_module
        except ImportError:
            _metrics_module = False  # Mark as unavailable
    return _metrics_module if _metrics_module is not False else None

T = TypeVar('T')


class CircuitState(Enum):
    """Circuit breaker states"""
    CLOSED = "closed"  # Normal operation
    OPEN = "open"  # Failing, reject requests
    HALF_OPEN = "half_open"  # Testing recovery


@dataclass
class CircuitBreakerConfig:
    """Configuration for circuit breaker behavior"""
    failure_threshold: int = 5  # Failures before opening
    success_threshold: int = 2  # Successes in half-open to close
    timeout: float = 60.0  # Seconds before trying half-open
    window_size: int = 10  # Rolling window for failure tracking

    def __post_init__(self):
        """Validate configuration"""
        if self.failure_threshold < 1:
            raise ValueError("failure_threshold must be >= 1")
        if self.success_threshold < 1:
            raise ValueError("success_threshold must be >= 1")
        if self.timeout <= 0:
            raise ValueError("timeout must be > 0")
        if self.window_size < self.failure_threshold:
            raise ValueError("window_size must be >= failure_threshold")


@dataclass
class CircuitBreakerStats:
    """Statistics for monitoring circuit breaker health"""
    total_calls: int = 0
    successful_calls: int = 0
    failed_calls: int = 0
    rejected_calls: int = 0  # Calls rejected while OPEN
    state_transitions: int = 0
    last_failure_time: float | None = None
    last_state_change: float = field(default_factory=time.time)


class CircuitBreakerError(Exception):
    """Raised when circuit breaker is OPEN"""
    pass


class CircuitBreaker:
    """Circuit breaker for protecting against cascading failures

    Usage:
        cb = CircuitBreaker(
            name="ollama-api",
            config=CircuitBreakerConfig(failure_threshold=5, timeout=60.0)
        )

        # Synchronous
        try:
            result = cb.call(risky_function, arg1, arg2)
        except CircuitBreakerError:
            # Handle circuit open
            pass

        # Check state
        if cb.is_closed:
            # Safe to proceed
            pass
    """

    def __init__(self, name: str, config: CircuitBreakerConfig | None = None):
        """Initialize circuit breaker

        Args:
            name: Identifier for this circuit breaker (for logging/metrics)
            config: Configuration options (uses defaults if None)
        """
        self.name = name
        self.config = config or CircuitBreakerConfig()
        self._state = CircuitState.CLOSED
        self._failure_window: deque[bool] = deque(maxlen=self.config.window_size)
        self._opened_at: float | None = None
        self._half_open_successes = 0
        self.stats = CircuitBreakerStats()

        logger.info(
            f"Circuit breaker '{name}' initialized: "
            f"failure_threshold={self.config.failure_threshold}, "
            f"timeout={self.config.timeout}s"
        )

    @property
    def state(self) -> CircuitState:
        """Current circuit state (auto-transitions from OPEN → HALF_OPEN)"""
        if self._state == CircuitState.OPEN:
            if self._should_attempt_reset():
                self._transition_to(CircuitState.HALF_OPEN)
        return self._state

    @property
    def is_closed(self) -> bool:
        """True if circuit is closed (normal operation)"""
        return self.state == CircuitState.CLOSED

    @property
    def is_open(self) -> bool:
        """True if circuit is open (failing fast)"""
        return self.state == CircuitState.OPEN

    @property
    def is_half_open(self) -> bool:
        """True if circuit is half-open (testing recovery)"""
        return self.state == CircuitState.HALF_OPEN

    def call(self, func: Callable[..., T], *args: Any, **kwargs: Any) -> T:
        """Execute function with circuit breaker protection

        Args:
            func: Function to execute
            *args: Positional arguments for func
            **kwargs: Keyword arguments for func

        Returns:
            Result from func

        Raises:
            CircuitBreakerError: If circuit is OPEN
            Exception: Any exception raised by func
        """
        self.stats.total_calls += 1

        # Fail fast if circuit is open
        if self.is_open:
            self.stats.rejected_calls += 1

            # Record metrics
            metrics = _get_metrics()
            if metrics:
                metrics.record_circuit_breaker_rejection(self.name)

            logger.warning(
                f"Circuit breaker '{self.name}' is OPEN, rejecting call "
                f"({self.stats.rejected_calls} rejected so far)"
            )
            raise CircuitBreakerError(
                f"Circuit breaker '{self.name}' is OPEN. "
                f"Service appears to be down. "
                f"Will retry in {self._time_until_half_open():.1f}s"
            )

        try:
            # Execute the function
            result = func(*args, **kwargs)
            self._on_success()
            return result
        except Exception as e:
            self._on_failure()
            raise

    async def call_async(self, func: Callable[..., T], *args: Any, **kwargs: Any) -> T:
        """Execute async function with circuit breaker protection

        Args:
            func: Async function to execute
            *args: Positional arguments for func
            **kwargs: Keyword arguments for func

        Returns:
            Result from func

        Raises:
            CircuitBreakerError: If circuit is OPEN
            Exception: Any exception raised by func
        """
        self.stats.total_calls += 1

        # Fail fast if circuit is open
        if self.is_open:
            self.stats.rejected_calls += 1

            # Record metrics
            metrics = _get_metrics()
            if metrics:
                metrics.record_circuit_breaker_rejection(self.name)

            logger.warning(
                f"Circuit breaker '{self.name}' is OPEN, rejecting async call "
                f"({self.stats.rejected_calls} rejected so far)"
            )
            raise CircuitBreakerError(
                f"Circuit breaker '{self.name}' is OPEN. "
                f"Service appears to be down. "
                f"Will retry in {self._time_until_half_open():.1f}s"
            )

        try:
            # Execute the async function
            result = await func(*args, **kwargs)
            self._on_success()
            return result
        except Exception as e:
            self._on_failure()
            raise

    def _on_success(self):
        """Handle successful call"""
        self.stats.successful_calls += 1
        self._failure_window.append(False)  # False = success

        # Record metrics
        metrics = _get_metrics()
        if metrics:
            metrics.record_circuit_breaker_success(self.name)

        if self._state == CircuitState.HALF_OPEN:
            self._half_open_successes += 1
            logger.info(
                f"Circuit breaker '{self.name}' success in HALF_OPEN "
                f"({self._half_open_successes}/{self.config.success_threshold})"
            )

            if self._half_open_successes >= self.config.success_threshold:
                self._transition_to(CircuitState.CLOSED)
                self._half_open_successes = 0

    def _on_failure(self):
        """Handle failed call"""
        self.stats.failed_calls += 1
        self.stats.last_failure_time = time.time()
        self._failure_window.append(True)  # True = failure

        # Record metrics
        metrics = _get_metrics()
        if metrics:
            metrics.record_circuit_breaker_failure(self.name)

        if self._state == CircuitState.HALF_OPEN:
            # Any failure in half-open immediately reopens
            logger.warning(
                f"Circuit breaker '{self.name}' failed in HALF_OPEN, reopening"
            )
            self._transition_to(CircuitState.OPEN)
            self._half_open_successes = 0
        elif self._state == CircuitState.CLOSED:
            # Check if failure threshold exceeded
            failure_count = sum(self._failure_window)
            if failure_count >= self.config.failure_threshold:
                logger.error(
                    f"Circuit breaker '{self.name}' failure threshold exceeded "
                    f"({failure_count}/{self.config.failure_threshold}), opening circuit"
                )
                self._transition_to(CircuitState.OPEN)

    def _should_attempt_reset(self) -> bool:
        """Check if enough time has passed to try HALF_OPEN"""
        if self._opened_at is None:
            return False
        return time.time() - self._opened_at >= self.config.timeout

    def _time_until_half_open(self) -> float:
        """Seconds until circuit will transition to HALF_OPEN"""
        if self._opened_at is None:
            return 0.0
        elapsed = time.time() - self._opened_at
        remaining = self.config.timeout - elapsed
        return max(0.0, remaining)

    def _transition_to(self, new_state: CircuitState):
        """Transition to a new state"""
        old_state = self._state
        self._state = new_state
        self.stats.state_transitions += 1
        self.stats.last_state_change = time.time()

        if new_state == CircuitState.OPEN:
            self._opened_at = time.time()

        logger.info(
            f"Circuit breaker '{self.name}' transitioned: "
            f"{old_state.value} → {new_state.value}"
        )

        # Record metrics
        metrics = _get_metrics()
        if metrics:
            # Record state transition
            metrics.record_circuit_breaker_transition(
                self.name,
                old_state.value,
                new_state.value
            )
            # Update state gauge (0=closed, 1=open, 2=half_open)
            state_value = {
                CircuitState.CLOSED: 0,
                CircuitState.OPEN: 1,
                CircuitState.HALF_OPEN: 2,
            }[new_state]
            metrics.update_circuit_breaker_state(self.name, state_value)

    def reset(self):
        """Manually reset circuit to CLOSED state (for testing/admin)"""
        logger.warning(f"Manually resetting circuit breaker '{self.name}'")
        self._failure_window.clear()
        self._half_open_successes = 0
        self._opened_at = None
        self._transition_to(CircuitState.CLOSED)

    def get_health(self) -> dict[str, Any]:
        """Get health status for monitoring

        Returns:
            Dictionary with state, stats, and health info
        """
        failure_rate = (
            self.stats.failed_calls / self.stats.total_calls
            if self.stats.total_calls > 0
            else 0.0
        )

        health = {
            "name": self.name,
            "state": self.state.value,
            "is_healthy": self.is_closed,
            "stats": {
                "total_calls": self.stats.total_calls,
                "successful_calls": self.stats.successful_calls,
                "failed_calls": self.stats.failed_calls,
                "rejected_calls": self.stats.rejected_calls,
                "failure_rate": round(failure_rate, 3),
                "state_transitions": self.stats.state_transitions,
            },
            "config": {
                "failure_threshold": self.config.failure_threshold,
                "success_threshold": self.config.success_threshold,
                "timeout": self.config.timeout,
                "window_size": self.config.window_size,
            }
        }

        if self._state == CircuitState.OPEN:
            health["time_until_retry"] = round(self._time_until_half_open(), 1)

        return health
