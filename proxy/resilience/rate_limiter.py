"""Token bucket rate limiter for smoothing request traffic

Implements the token bucket algorithm to limit request rate and prevent
overwhelming the upstream API provider.
"""
import asyncio
import time
import logging
from typing import Optional
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class RateLimiterConfig:
    """Configuration for token bucket rate limiter

    Args:
        tokens_per_second: Rate at which tokens are added to the bucket
        bucket_size: Maximum number of tokens the bucket can hold
        initial_tokens: Number of tokens to start with (defaults to bucket_size)
    """
    tokens_per_second: float
    bucket_size: int
    initial_tokens: Optional[int] = None

    def __post_init__(self):
        if self.initial_tokens is None:
            self.initial_tokens = self.bucket_size

        if self.tokens_per_second <= 0:
            raise ValueError("tokens_per_second must be positive")
        if self.bucket_size <= 0:
            raise ValueError("bucket_size must be positive")
        if self.initial_tokens < 0 or self.initial_tokens > self.bucket_size:
            raise ValueError("initial_tokens must be between 0 and bucket_size")


class TokenBucketRateLimiter:
    """Token bucket rate limiter for controlling request rate

    The token bucket algorithm maintains a bucket of tokens that refills at
    a constant rate. Each request consumes one token. If no tokens are available,
    the request waits until a token becomes available.

    Features:
    - Smooth rate limiting without bursts
    - Configurable refill rate and bucket size
    - Async-friendly with proper waiting
    - Thread-safe for concurrent requests
    """

    def __init__(self, config: RateLimiterConfig):
        """Initialize rate limiter

        Args:
            config: Rate limiter configuration
        """
        self.config = config
        self.tokens = float(config.initial_tokens)
        self.last_refill = time.monotonic()
        self._lock = asyncio.Lock()

        logger.info(
            f"Initialized rate limiter: {config.tokens_per_second} tokens/sec, "
            f"bucket size: {config.bucket_size}"
        )

    async def acquire(self, tokens: int = 1) -> float:
        """Acquire tokens from the bucket (async)

        Waits if insufficient tokens are available. Returns the wait time.

        Args:
            tokens: Number of tokens to acquire (default: 1)

        Returns:
            Wait time in seconds (0 if no wait was needed)

        Raises:
            ValueError: If tokens requested exceeds bucket size
        """
        if tokens > self.config.bucket_size:
            raise ValueError(
                f"Cannot acquire {tokens} tokens (bucket size: {self.config.bucket_size})"
            )

        async with self._lock:
            # Refill tokens based on time elapsed
            now = time.monotonic()
            elapsed = now - self.last_refill
            self.tokens = min(
                self.config.bucket_size,
                self.tokens + elapsed * self.config.tokens_per_second
            )
            self.last_refill = now

            # If we have enough tokens, consume and return immediately
            if self.tokens >= tokens:
                self.tokens -= tokens
                logger.debug(
                    f"Acquired {tokens} token(s), {self.tokens:.2f} remaining"
                )
                return 0.0

            # Calculate how long we need to wait for enough tokens
            tokens_needed = tokens - self.tokens
            wait_time = tokens_needed / self.config.tokens_per_second

            logger.info(
                f"Rate limit reached, waiting {wait_time:.2f}s for {tokens} token(s)"
            )

        # Wait outside the lock so other requests can check availability
        await asyncio.sleep(wait_time)

        # Acquire tokens after waiting
        async with self._lock:
            now = time.monotonic()
            elapsed = now - self.last_refill
            self.tokens = min(
                self.config.bucket_size,
                self.tokens + elapsed * self.config.tokens_per_second
            )
            self.last_refill = now
            self.tokens -= tokens

            logger.debug(
                f"Acquired {tokens} token(s) after wait, {self.tokens:.2f} remaining"
            )

        return wait_time

    def get_available_tokens(self) -> float:
        """Get current number of available tokens (non-async)

        Note: This is a snapshot and may change immediately after return

        Returns:
            Current number of available tokens
        """
        now = time.monotonic()
        elapsed = now - self.last_refill
        available = min(
            self.config.bucket_size,
            self.tokens + elapsed * self.config.tokens_per_second
        )
        return available

    def reset(self):
        """Reset the rate limiter to initial state"""
        self.tokens = float(self.config.initial_tokens)
        self.last_refill = time.monotonic()
        logger.info("Rate limiter reset")
