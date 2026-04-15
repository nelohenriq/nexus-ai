"""Unit tests for Resilience module."""

import pytest
import time
import asyncio

from nexus.resilience.resilience import (
    CircuitBreaker,
    CircuitState,
    CircuitStats,
    CircuitBreakerError,
    circuit_breaker,
    RetryPolicy,
    retry,
    ResilienceManager,
)


class TestCircuitBreaker:
    """Tests for CircuitBreaker."""

    def test_init(self):
        """Test initialization."""
        cb = CircuitBreaker("test")

        assert cb.name == "test"
        assert cb.state == CircuitState.CLOSED
        assert cb.is_closed is True

    def test_init_with_params(self):
        """Test initialization with parameters."""
        cb = CircuitBreaker(
            "test",
            failure_threshold=3,
            success_threshold=2,
            timeout=30.0,
        )

        assert cb._failure_threshold == 3
        assert cb._success_threshold == 2
        assert cb._timeout == 30.0

    def test_record_success(self):
        """Test recording success."""
        cb = CircuitBreaker("test")
        cb.record_success()

        stats = cb.get_stats()
        assert stats["successful_calls"] == 1
        assert stats["total_calls"] == 1

    def test_record_failure(self):
        """Test recording failure."""
        cb = CircuitBreaker("test", failure_threshold=2)
        cb.record_failure()

        assert cb._failure_count == 1
        assert cb.state == CircuitState.CLOSED

    def test_circuit_opens_after_threshold(self):
        """Test circuit opens after failure threshold."""
        cb = CircuitBreaker("test", failure_threshold=2)

        cb.record_failure()
        assert cb.state == CircuitState.CLOSED

        cb.record_failure()
        assert cb.state == CircuitState.OPEN

    def test_circuit_rejects_when_open(self):
        """Test circuit rejects calls when open."""
        cb = CircuitBreaker("test")
        cb._state = CircuitState.OPEN
        cb._last_failure_time = time.time()

        assert cb.can_execute() is False

    def test_circuit_transitions_to_half_open(self):
        """Test circuit transitions to half-open after timeout."""
        cb = CircuitBreaker("test", timeout=0.1)
        cb._state = CircuitState.OPEN
        cb._last_failure_time = time.time() - 0.2

        assert cb.state == CircuitState.HALF_OPEN

    def test_circuit_closes_after_successes_in_half_open(self):
        """Test circuit closes after successes in half-open state."""
        cb = CircuitBreaker("test", success_threshold=2)
        cb._state = CircuitState.HALF_OPEN

        cb.record_success()
        assert cb.state == CircuitState.HALF_OPEN

        cb.record_success()
        assert cb.state == CircuitState.CLOSED

    def test_circuit_reopens_on_failure_in_half_open(self):
        """Test circuit reopens on failure in half-open state."""
        cb = CircuitBreaker("test")
        cb._state = CircuitState.HALF_OPEN

        cb.record_failure()
        assert cb.state == CircuitState.OPEN

    def test_force_open(self):
        """Test forcing circuit open."""
        cb = CircuitBreaker("test")
        cb.force_open()

        assert cb.state == CircuitState.OPEN

    def test_force_close(self):
        """Test forcing circuit closed."""
        cb = CircuitBreaker("test")
        cb._state = CircuitState.OPEN
        cb.force_close()

        assert cb.state == CircuitState.CLOSED

    def test_reset(self):
        """Test resetting circuit."""
        cb = CircuitBreaker("test")
        cb._state = CircuitState.OPEN
        cb._failure_count = 5

        cb.reset()

        assert cb.state == CircuitState.CLOSED
        assert cb._failure_count == 0

    def test_record_timeout(self):
        """Test recording timeout."""
        cb = CircuitBreaker("test")
        cb.record_timeout()

        stats = cb.get_stats()
        assert stats["timeout_calls"] == 1

    def test_record_rejection(self):
        """Test recording rejection."""
        cb = CircuitBreaker("test")
        cb.record_rejection()

        stats = cb.get_stats()
        assert stats["rejected_calls"] == 1

    def test_get_stats(self):
        """Test getting statistics."""
        cb = CircuitBreaker("test")
        cb.record_success()
        cb.record_failure()

        stats = cb.get_stats()

        assert stats["name"] == "test"
        assert stats["state"] == "closed"
        assert stats["total_calls"] == 2

    def test_state_change_callback(self):
        """Test state change callback."""
        cb = CircuitBreaker("test", failure_threshold=1)

        changes = []

        def on_change(old, new):
            changes.append((old, new))

        cb.on_state_change(on_change)
        cb.record_failure()

        assert len(changes) == 1
        assert changes[0] == (CircuitState.CLOSED, CircuitState.OPEN)


class TestCircuitBreakerDecorator:
    """Tests for circuit_breaker decorator."""

    def test_circuit_breaker_success(self):
        """Test circuit breaker with successful call."""

        @circuit_breaker("test")
        def success_func():
            return "success"

        result = success_func()
        assert result == "success"

    def test_circuit_breaker_failure(self):
        """Test circuit breaker with failing call."""

        @circuit_breaker("test", failure_threshold=1)
        def fail_func():
            raise ValueError("error")

        with pytest.raises(ValueError):
            fail_func()

        cb = fail_func.circuit_breaker
        assert cb.state == CircuitState.OPEN

    def test_circuit_breaker_fallback(self):
        """Test circuit breaker with fallback."""

        def fallback():
            return "fallback"

        @circuit_breaker("test", failure_threshold=1, fallback=fallback)
        def fail_func():
            raise ValueError("error")

        for _ in range(3):
            result = fail_func()

        assert result == "fallback"

    def test_circuit_breaker_error_when_open(self):
        """Test circuit breaker raises error when open."""

        @circuit_breaker("test", failure_threshold=1)
        def fail_func():
            raise ValueError("error")

        with pytest.raises(ValueError):
            fail_func()

        cb = fail_func.circuit_breaker
        cb._last_failure_time = time.time()

        with pytest.raises(CircuitBreakerError):
            fail_func()

    @pytest.mark.asyncio
    async def test_circuit_breaker_async(self):
        """Test circuit breaker with async function."""

        @circuit_breaker("test")
        async def async_func():
            await asyncio.sleep(0.01)
            return "success"

        result = await async_func()
        assert result == "success"


class TestRetryPolicy:
    """Tests for RetryPolicy."""

    def test_init(self):
        """Test initialization."""
        policy = RetryPolicy()

        assert policy._max_retries == 3
        assert policy._base_delay == 1.0

    def test_init_with_params(self):
        """Test initialization with parameters."""
        policy = RetryPolicy(
            max_retries=5,
            base_delay=0.5,
            max_delay=30.0,
        )

        assert policy._max_retries == 5
        assert policy._base_delay == 0.5

    def test_get_delay(self):
        """Test getting delay."""
        policy = RetryPolicy()

        delay = policy.get_delay(0)
        assert delay > 0

        delay2 = policy.get_delay(1)
        assert delay2 > delay

    def test_get_delay_respects_max(self):
        """Test delay respects max delay."""
        policy = RetryPolicy(max_delay=1.0, jitter=False)

        delay = policy.get_delay(100)
        assert delay <= 1.0

    def test_should_retry(self):
        """Test should retry logic."""
        policy = RetryPolicy(max_retries=3)

        assert policy.should_retry(0, ValueError()) is True
        assert policy.should_retry(3, ValueError()) is False


class TestRetryDecorator:
    """Tests for retry decorator."""

    def test_retry_success(self):
        """Test retry with eventual success."""
        attempts = 0

        @retry(max_retries=3)
        def flaky_func():
            nonlocal attempts
            attempts += 1
            if attempts < 2:
                raise ValueError("transient error")
            return "success"

        result = flaky_func()
        assert result == "success"
        assert attempts == 2

    def test_retry_max_attempts(self):
        """Test retry respects max attempts."""
        attempts = 0

        @retry(max_retries=2)
        def always_fail():
            nonlocal attempts
            attempts += 1
            raise ValueError("error")

        with pytest.raises(ValueError):
            always_fail()

        assert attempts == 3

    def test_retry_specific_exceptions(self):
        """Test retry only on specific exceptions."""
        attempts = 0

        @retry(max_retries=3, exceptions=(ValueError,))
        def fail_with_type():
            nonlocal attempts
            attempts += 1
            raise TypeError("wrong type")

        with pytest.raises(TypeError):
            fail_with_type()

        assert attempts == 1

    @pytest.mark.asyncio
    async def test_retry_async(self):
        """Test retry with async function."""
        attempts = 0

        @retry(max_retries=3)
        async def async_flaky():
            nonlocal attempts
            attempts += 1
            if attempts < 2:
                raise ValueError("transient error")
            return "success"

        result = await async_flaky()
        assert result == "success"
        assert attempts == 2


class TestResilienceManager:
    """Tests for ResilienceManager."""

    def test_init(self):
        """Test initialization."""
        manager = ResilienceManager()
        assert manager._circuits == {}

    def test_get_or_create_circuit(self):
        """Test getting or creating circuit."""
        manager = ResilienceManager()

        cb1 = manager.get_or_create_circuit("test")
        assert cb1.name == "test"

        cb2 = manager.get_or_create_circuit("test")
        assert cb1 == cb2

    def test_get_circuit(self):
        """Test getting circuit."""
        manager = ResilienceManager()
        manager.get_or_create_circuit("test")

        cb = manager.get_circuit("test")
        assert cb is not None

        cb = manager.get_circuit("nonexistent")
        assert cb is None

    def test_set_policy(self):
        """Test setting policy."""
        manager = ResilienceManager()
        policy = RetryPolicy()

        manager.set_policy("test", policy)

        retrieved = manager.get_policy("test")
        assert retrieved == policy

    def test_get_all_circuits(self):
        """Test getting all circuits."""
        manager = ResilienceManager()
        manager.get_or_create_circuit("cb1")
        manager.get_or_create_circuit("cb2")

        circuits = manager.get_all_circuits()
        assert len(circuits) == 2

    def test_get_all_stats(self):
        """Test getting all statistics."""
        manager = ResilienceManager()
        cb = manager.get_or_create_circuit("test")
        cb.record_success()

        stats = manager.get_all_stats()
        assert "test" in stats
        assert stats["test"]["successful_calls"] == 1

    def test_reset_all(self):
        """Test resetting all circuits."""
        manager = ResilienceManager()
        cb1 = manager.get_or_create_circuit("cb1")
        cb2 = manager.get_or_create_circuit("cb2")

        cb1._state = CircuitState.OPEN
        cb2._state = CircuitState.OPEN

        manager.reset_all()

        assert cb1.state == CircuitState.CLOSED
        assert cb2.state == CircuitState.CLOSED


class TestCircuitBreakerError:
    """Tests for CircuitBreakerError."""

    def test_init(self):
        """Test initialization."""
        error = CircuitBreakerError("test_circuit")

        assert error.circuit_name == "test_circuit"
        assert "test_circuit" in str(error)


class TestCircuitState:
    """Tests for CircuitState enum."""

    def test_values(self):
        """Test enum values."""
        assert CircuitState.CLOSED.value == "closed"
        assert CircuitState.OPEN.value == "open"
        assert CircuitState.HALF_OPEN.value == "half_open"


class TestCircuitStats:
    """Tests for CircuitStats dataclass."""

    def test_defaults(self):
        """Test default values."""
        stats = CircuitStats()

        assert stats.total_calls == 0
        assert stats.successful_calls == 0
        assert stats.failed_calls == 0
