"""Resilience - Circuit breaker and retry patterns."""

import asyncio
import threading
import time
import logging
from typing import Dict, List, Optional, Any, Callable, TypeVar, Coroutine
from dataclasses import dataclass, field
from enum import Enum
from functools import wraps

logger = logging.getLogger(__name__)

T = TypeVar("T")


class CircuitState(Enum):
    """Circuit breaker states."""

    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


@dataclass
class CircuitStats:
    """Statistics for a circuit breaker."""

    total_calls: int = 0
    successful_calls: int = 0
    failed_calls: int = 0
    rejected_calls: int = 0
    timeout_calls: int = 0
    last_failure_time: Optional[float] = None
    last_success_time: Optional[float] = None
    state_changed_at: float = field(default_factory=time.time)


class CircuitBreaker:
    """Circuit breaker for fault tolerance."""

    def __init__(
        self,
        name: str,
        failure_threshold: int = 5,
        success_threshold: int = 3,
        timeout: float = 60.0,
        half_open_max_calls: int = 3,
    ):
        self._name = name
        self._failure_threshold = failure_threshold
        self._success_threshold = success_threshold
        self._timeout = timeout
        self._half_open_max_calls = half_open_max_calls

        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._success_count = 0
        self._last_failure_time: Optional[float] = None
        self._lock = threading.RLock()
        self._stats = CircuitStats()
        self._on_state_change_callbacks: List[Callable[[CircuitState, CircuitState], None]] = []

    @property
    def name(self) -> str:
        """Get the circuit breaker name."""
        return self._name

    @property
    def state(self) -> CircuitState:
        """Get the current state."""
        with self._lock:
            if self._state == CircuitState.OPEN:
                if self._should_attempt_reset():
                    self._transition_to(CircuitState.HALF_OPEN)
            return self._state

    @property
    def is_closed(self) -> bool:
        """Check if circuit is closed."""
        return self.state == CircuitState.CLOSED

    @property
    def is_open(self) -> bool:
        """Check if circuit is open."""
        return self.state == CircuitState.OPEN

    @property
    def is_half_open(self) -> bool:
        """Check if circuit is half-open."""
        return self.state == CircuitState.HALF_OPEN

    def _should_attempt_reset(self) -> bool:
        """Check if we should attempt to reset the circuit."""
        if self._last_failure_time is None:
            return False
        return time.time() - self._last_failure_time >= self._timeout

    def _transition_to(self, new_state: CircuitState) -> None:
        """Transition to a new state."""
        old_state = self._state
        self._state = new_state
        self._stats.state_changed_at = time.time()

        if new_state == CircuitState.CLOSED:
            self._failure_count = 0
            self._success_count = 0
        elif new_state == CircuitState.HALF_OPEN:
            self._success_count = 0

        logger.info(
            f"Circuit '{self._name}' transitioned from {old_state.value} to {new_state.value}"
        )

        for callback in self._on_state_change_callbacks:
            try:
                callback(old_state, new_state)
            except Exception as e:
                logger.error(f"State change callback error: {e}")

    def record_success(self) -> None:
        """Record a successful call."""
        with self._lock:
            self._stats.total_calls += 1
            self._stats.successful_calls += 1
            self._stats.last_success_time = time.time()

            if self._state == CircuitState.HALF_OPEN:
                self._success_count += 1
                if self._success_count >= self._success_threshold:
                    self._transition_to(CircuitState.CLOSED)
            elif self._state == CircuitState.CLOSED:
                self._failure_count = 0

    def record_failure(self) -> None:
        """Record a failed call."""
        with self._lock:
            self._stats.total_calls += 1
            self._stats.failed_calls += 1
            self._last_failure_time = time.time()
            self._stats.last_failure_time = self._last_failure_time

            if self._state == CircuitState.HALF_OPEN:
                self._transition_to(CircuitState.OPEN)
            elif self._state == CircuitState.CLOSED:
                self._failure_count += 1
                if self._failure_count >= self._failure_threshold:
                    self._transition_to(CircuitState.OPEN)

    def record_timeout(self) -> None:
        """Record a timeout."""
        with self._lock:
            self._stats.total_calls += 1
            self._stats.timeout_calls += 1
            self._last_failure_time = time.time()
            self.record_failure()

    def record_rejection(self) -> None:
        """Record a rejected call (circuit open)."""
        with self._lock:
            self._stats.rejected_calls += 1

    def can_execute(self) -> bool:
        """Check if execution is allowed."""
        state = self.state

        if state == CircuitState.CLOSED:
            return True
        elif state == CircuitState.OPEN:
            self.record_rejection()
            return False
        elif state == CircuitState.HALF_OPEN:
            return True

        return False

    def on_state_change(self, callback: Callable[[CircuitState, CircuitState], None]) -> None:
        """Add a state change callback."""
        self._on_state_change_callbacks.append(callback)

    def force_open(self) -> None:
        """Force the circuit open."""
        with self._lock:
            self._transition_to(CircuitState.OPEN)
            self._last_failure_time = time.time()

    def force_close(self) -> None:
        """Force the circuit closed."""
        with self._lock:
            self._transition_to(CircuitState.CLOSED)

    def reset(self) -> None:
        """Reset the circuit breaker."""
        with self._lock:
            self._failure_count = 0
            self._success_count = 0
            self._last_failure_time = None
            self._transition_to(CircuitState.CLOSED)

    def get_stats(self) -> Dict[str, Any]:
        """Get circuit breaker statistics."""
        with self._lock:
            return {
                "name": self._name,
                "state": self._state.value,
                "failure_count": self._failure_count,
                "success_count": self._success_count,
                "failure_threshold": self._failure_threshold,
                "success_threshold": self._success_threshold,
                "timeout": self._timeout,
                "total_calls": self._stats.total_calls,
                "successful_calls": self._stats.successful_calls,
                "failed_calls": self._stats.failed_calls,
                "rejected_calls": self._stats.rejected_calls,
                "timeout_calls": self._stats.timeout_calls,
            }


class CircuitBreakerError(Exception):
    """Exception raised when circuit is open."""

    def __init__(self, circuit_name: str):
        self.circuit_name = circuit_name
        super().__init__(f"Circuit '{circuit_name}' is open")


def circuit_breaker(
    name: str,
    failure_threshold: int = 5,
    success_threshold: int = 3,
    timeout: float = 60.0,
    fallback: Optional[Callable] = None,
):
    """Decorator to wrap a function with a circuit breaker."""

    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        cb = CircuitBreaker(
            name=name,
            failure_threshold=failure_threshold,
            success_threshold=success_threshold,
            timeout=timeout,
        )

        @wraps(func)
        def wrapper(*args, **kwargs) -> T:
            if not cb.can_execute():
                if fallback:
                    return fallback(*args, **kwargs)
                raise CircuitBreakerError(name)

            try:
                result = func(*args, **kwargs)
                cb.record_success()
                return result
            except Exception:
                cb.record_failure()
                if fallback:
                    return fallback(*args, **kwargs)
                raise

        @wraps(func)
        async def async_wrapper(*args, **kwargs) -> T:
            if not cb.can_execute():
                if fallback:
                    if asyncio.iscoroutinefunction(fallback):
                        return await fallback(*args, **kwargs)
                    return fallback(*args, **kwargs)
                raise CircuitBreakerError(name)

            try:
                result = await func(*args, **kwargs)
                cb.record_success()
                return result
            except Exception:
                cb.record_failure()
                if fallback:
                    if asyncio.iscoroutinefunction(fallback):
                        return await fallback(*args, **kwargs)
                    return fallback(*args, **kwargs)
                raise

        wrapper.circuit_breaker = cb

        import asyncio

        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return wrapper

    return decorator


class RetryPolicy:
    """Retry policy for failed operations."""

    def __init__(
        self,
        max_retries: int = 3,
        base_delay: float = 1.0,
        max_delay: float = 60.0,
        exponential_base: float = 2.0,
        jitter: bool = True,
    ):
        self._max_retries = max_retries
        self._base_delay = base_delay
        self._max_delay = max_delay
        self._exponential_base = exponential_base
        self._jitter = jitter

    def get_delay(self, attempt: int) -> float:
        """Get delay for a given attempt."""
        import random

        delay = self._base_delay * (self._exponential_base**attempt)
        delay = min(delay, self._max_delay)

        if self._jitter:
            delay = delay * (0.5 + random.random())

        return delay

    def should_retry(self, attempt: int, exception: Exception) -> bool:
        """Check if we should retry."""
        if attempt >= self._max_retries:
            return False
        return True


def retry(
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    exceptions: tuple = (Exception,),
):
    """Decorator to retry a function on failure."""
    policy = RetryPolicy(max_retries=max_retries, base_delay=base_delay, max_delay=max_delay)

    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @wraps(func)
        def wrapper(*args, **kwargs) -> T:
            last_exception = None

            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if not policy.should_retry(attempt, e):
                        break

                    if attempt < max_retries:
                        delay = policy.get_delay(attempt)
                        time.sleep(delay)

            raise last_exception

        @wraps(func)
        async def async_wrapper(*args, **kwargs) -> T:
            last_exception = None

            for attempt in range(max_retries + 1):
                try:
                    return await func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if not policy.should_retry(attempt, e):
                        break

                    if attempt < max_retries:
                        delay = policy.get_delay(attempt)
                        await asyncio.sleep(delay)

            raise last_exception

        import asyncio

        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return wrapper

    return decorator


class ResilienceManager:
    """Manager for circuit breakers and retry policies."""

    def __init__(self):
        self._circuits: Dict[str, CircuitBreaker] = {}
        self._policies: Dict[str, RetryPolicy] = {}
        self._lock = threading.RLock()

    def get_or_create_circuit(
        self,
        name: str,
        failure_threshold: int = 5,
        success_threshold: int = 3,
        timeout: float = 60.0,
    ) -> CircuitBreaker:
        """Get or create a circuit breaker."""
        with self._lock:
            if name not in self._circuits:
                self._circuits[name] = CircuitBreaker(
                    name=name,
                    failure_threshold=failure_threshold,
                    success_threshold=success_threshold,
                    timeout=timeout,
                )
            return self._circuits[name]

    def get_circuit(self, name: str) -> Optional[CircuitBreaker]:
        """Get a circuit breaker by name."""
        return self._circuits.get(name)

    def set_policy(self, name: str, policy: RetryPolicy) -> None:
        """Set a retry policy."""
        self._policies[name] = policy

    def get_policy(self, name: str) -> Optional[RetryPolicy]:
        """Get a retry policy by name."""
        return self._policies.get(name)

    def get_all_circuits(self) -> Dict[str, CircuitBreaker]:
        """Get all circuit breakers."""
        with self._lock:
            return self._circuits.copy()

    def get_all_stats(self) -> Dict[str, Dict[str, Any]]:
        """Get statistics for all circuit breakers."""
        return {name: cb.get_stats() for name, cb in self._circuits.items()}

    def reset_all(self) -> None:
        """Reset all circuit breakers."""
        with self._lock:
            for cb in self._circuits.values():
                cb.reset()
