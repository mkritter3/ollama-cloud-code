"""Prometheus metrics for observability

Tracks key performance indicators:
- Request counts by model, endpoint, status
- Request latency histograms
- Error rates
- Circuit breaker state
- Token usage
"""
from prometheus_client import (
    Counter,
    Histogram,
    Gauge,
    Info,
    CollectorRegistry,
    generate_latest,
    CONTENT_TYPE_LATEST,
)
from typing import Optional
import time

# Create custom registry (avoids conflicts with other Prometheus clients)
registry = CollectorRegistry()

# Service info
service_info = Info(
    'anthropic_openai_proxy',
    'Service information',
    registry=registry
)
service_info.info({
    'version': '4.0.0',
    'phase': '4_production',
})

# Request metrics
requests_total = Counter(
    'http_requests_total',
    'Total HTTP requests',
    ['method', 'endpoint', 'status_code'],
    registry=registry
)

requests_in_progress = Gauge(
    'http_requests_in_progress',
    'Number of HTTP requests currently being processed',
    ['method', 'endpoint'],
    registry=registry
)

request_duration_seconds = Histogram(
    'http_request_duration_seconds',
    'HTTP request latency in seconds',
    ['method', 'endpoint', 'status_code'],
    buckets=[0.01, 0.05, 0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0],
    registry=registry
)

# API-specific metrics
anthropic_requests_total = Counter(
    'anthropic_api_requests_total',
    'Total requests to Anthropic Messages API endpoint',
    ['model', 'stream', 'has_tools'],
    registry=registry
)

ollama_requests_total = Counter(
    'ollama_api_requests_total',
    'Total requests to Ollama Cloud API',
    ['model', 'status'],
    registry=registry
)

ollama_request_duration_seconds = Histogram(
    'ollama_api_request_duration_seconds',
    'Ollama API request latency in seconds',
    ['model'],
    buckets=[0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0],
    registry=registry
)

# Token usage metrics
tokens_total = Counter(
    'tokens_total',
    'Total tokens processed',
    ['model', 'token_type'],
    registry=registry
)

# Circuit breaker metrics
circuit_breaker_state = Gauge(
    'circuit_breaker_state',
    'Circuit breaker state (0=closed, 1=open, 2=half_open)',
    ['circuit_name'],
    registry=registry
)

circuit_breaker_failures_total = Counter(
    'circuit_breaker_failures_total',
    'Total circuit breaker failures',
    ['circuit_name'],
    registry=registry
)

circuit_breaker_successes_total = Counter(
    'circuit_breaker_successes_total',
    'Total circuit breaker successes',
    ['circuit_name'],
    registry=registry
)

circuit_breaker_rejections_total = Counter(
    'circuit_breaker_rejections_total',
    'Total circuit breaker rejections (calls blocked while open)',
    ['circuit_name'],
    registry=registry
)

circuit_breaker_state_transitions_total = Counter(
    'circuit_breaker_state_transitions_total',
    'Total circuit breaker state transitions',
    ['circuit_name', 'from_state', 'to_state'],
    registry=registry
)

# Streaming metrics
streaming_events_total = Counter(
    'streaming_events_total',
    'Total SSE events sent',
    ['event_type'],
    registry=registry
)

streaming_connections_active = Gauge(
    'streaming_connections_active',
    'Number of active streaming connections',
    registry=registry
)

# Error metrics
errors_total = Counter(
    'errors_total',
    'Total errors by type',
    ['error_type', 'endpoint'],
    registry=registry
)


class RequestMetrics:
    """Context manager for tracking request metrics"""

    def __init__(self, method: str, endpoint: str):
        self.method = method
        self.endpoint = endpoint
        self.start_time: Optional[float] = None
        self.status_code: Optional[int] = None

    def __enter__(self):
        self.start_time = time.time()
        requests_in_progress.labels(
            method=self.method,
            endpoint=self.endpoint
        ).inc()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        # Record duration
        duration = time.time() - self.start_time if self.start_time else 0

        # Default status code
        if self.status_code is None:
            self.status_code = 500 if exc_type else 200

        # Record metrics
        requests_total.labels(
            method=self.method,
            endpoint=self.endpoint,
            status_code=self.status_code
        ).inc()

        request_duration_seconds.labels(
            method=self.method,
            endpoint=self.endpoint,
            status_code=self.status_code
        ).observe(duration)

        requests_in_progress.labels(
            method=self.method,
            endpoint=self.endpoint
        ).dec()

        # Record errors
        if exc_type:
            error_type = exc_type.__name__
            errors_total.labels(
                error_type=error_type,
                endpoint=self.endpoint
            ).inc()

    def set_status(self, status_code: int):
        """Set the response status code"""
        self.status_code = status_code


def record_anthropic_request(model: str, stream: bool, has_tools: bool):
    """Record a request to the Anthropic Messages API endpoint"""
    anthropic_requests_total.labels(
        model=model,
        stream=str(stream).lower(),
        has_tools=str(has_tools).lower()
    ).inc()


def record_ollama_request(model: str, status: str, duration: float):
    """Record a request to Ollama Cloud API"""
    ollama_requests_total.labels(
        model=model,
        status=status
    ).inc()

    ollama_request_duration_seconds.labels(
        model=model
    ).observe(duration)


def record_token_usage(model: str, input_tokens: int, output_tokens: int):
    """Record token usage"""
    tokens_total.labels(
        model=model,
        token_type='input'
    ).inc(input_tokens)

    tokens_total.labels(
        model=model,
        token_type='output'
    ).inc(output_tokens)


def update_circuit_breaker_state(circuit_name: str, state_value: int):
    """Update circuit breaker state gauge

    Args:
        circuit_name: Name of the circuit breaker
        state_value: 0=closed, 1=open, 2=half_open
    """
    circuit_breaker_state.labels(
        circuit_name=circuit_name
    ).set(state_value)


def record_circuit_breaker_failure(circuit_name: str):
    """Record a circuit breaker failure"""
    circuit_breaker_failures_total.labels(
        circuit_name=circuit_name
    ).inc()


def record_circuit_breaker_success(circuit_name: str):
    """Record a circuit breaker success"""
    circuit_breaker_successes_total.labels(
        circuit_name=circuit_name
    ).inc()


def record_circuit_breaker_rejection(circuit_name: str):
    """Record a circuit breaker rejection"""
    circuit_breaker_rejections_total.labels(
        circuit_name=circuit_name
    ).inc()


def record_circuit_breaker_transition(circuit_name: str, from_state: str, to_state: str):
    """Record a circuit breaker state transition"""
    circuit_breaker_state_transitions_total.labels(
        circuit_name=circuit_name,
        from_state=from_state,
        to_state=to_state
    ).inc()


def record_streaming_event(event_type: str):
    """Record a streaming SSE event"""
    streaming_events_total.labels(
        event_type=event_type
    ).inc()


def get_metrics() -> bytes:
    """Get current metrics in Prometheus format

    Returns:
        Metrics data as bytes
    """
    return generate_latest(registry)


def get_content_type() -> str:
    """Get Prometheus metrics content type"""
    return CONTENT_TYPE_LATEST
