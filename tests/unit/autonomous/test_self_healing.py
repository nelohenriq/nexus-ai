"""Unit tests for Self-Healing System."""

import pytest
import asyncio
import time
from unittest.mock import AsyncMock, MagicMock

from nexus.autonomous.self_healing import (
    SelfHealing,
    CircuitBreaker,
    CircuitState,
    RecoveryAction,
    ErrorRecord,
)


class TestSelfHealing:
    """Tests for SelfHealing."""

    def test_init(self):
        """Test initialization."""
        healing = SelfHealing()
        assert healing._circuits == {}
        assert healing._recovery_actions == {}
        assert healing._error_history == []

    def test_register_circuit(self):
        """Test registering a circuit breaker."""
        healing = SelfHealing()
        circuit = healing.register_circuit(
            name="api_circuit",
            failure_threshold=3,
            recovery_timeout=15.0,
        )

        assert circuit.name == "api_circuit"
        assert circuit.failure_threshold == 3
        assert circuit.recovery_timeout == 15.0
        assert circuit.state == CircuitState.CLOSED
        assert "api_circuit" in healing._circuits

    def test_register_recovery(self):
        """Test registering a recovery action."""
        healing = SelfHealing()
        action = healing.register_recovery(
            name="restart_service",
            action=lambda: True,
            max_attempts=5,
            backoff_factor=1.5,
        )

        assert action.name == "restart_service"
        assert action.max_attempts == 5
        assert action.backoff_factor == 1.5
        assert "restart_service" in healing._recovery_actions

    @pytest.mark.asyncio
    async def test_call_with_circuit_success(self):
        """Test successful call through circuit breaker."""
        healing = SelfHealing()
        healing.register_circuit("test_circuit")

        async def success_func():
            return "success"

        result = await healing.call_with_circuit("test_circuit", success_func)
        assert result == "success"

        circuit = healing._circuits["test_circuit"]
        assert circuit.total_successes == 1
        assert circuit.failure_count == 0

    @pytest.mark.asyncio
    async def test_call_with_circuit_failure(self):
        """Test failed call through circuit breaker."""
        healing = SelfHealing()
        healing.register_circuit("test_circuit", failure_threshold=2)

        async def fail_func():
            raise ValueError("Test error")

        with pytest.raises(ValueError):
            await healing.call_with_circuit("test_circuit", fail_func)

        circuit = healing._circuits["test_circuit"]
        assert circuit.failure_count == 1
        assert circuit.state == CircuitState.CLOSED

    @pytest.mark.asyncio
    async def test_circuit_opens_after_threshold(self):
        """Test circuit opens after failure threshold."""
        healing = SelfHealing()
        healing.register_circuit("test_circuit", failure_threshold=2)

        async def fail_func():
            raise ValueError("Test error")

        for i in range(3):
            try:
                await healing.call_with_circuit("test_circuit", fail_func)
            except Exception:
                pass

        circuit = healing._circuits["test_circuit"]
        assert circuit.state == CircuitState.OPEN
        assert circuit.failure_count >= 2

    @pytest.mark.asyncio
    async def test_circuit_rejects_when_open(self):
        """Test circuit rejects calls when open."""
        healing = SelfHealing()
        healing.register_circuit("test_circuit", recovery_timeout=100.0)

        circuit = healing._circuits["test_circuit"]
        circuit.state = CircuitState.OPEN
        circuit.last_failure_time = time.time()

        async def func():
            return "result"

        with pytest.raises(Exception, match="Circuit test_circuit is open"):
            await healing.call_with_circuit("test_circuit", func)

    @pytest.mark.asyncio
    async def test_circuit_half_open_recovery(self):
        """Test circuit transitions to half-open and recovers."""
        healing = SelfHealing()
        healing.register_circuit("test_circuit", recovery_timeout=0.1)

        circuit = healing._circuits["test_circuit"]
        circuit.state = CircuitState.OPEN
        circuit.last_failure_time = time.time() - 0.2

        async def success_func():
            return "success"

        result = await healing.call_with_circuit("test_circuit", success_func)
        assert result == "success"
        assert circuit.state == CircuitState.HALF_OPEN

    @pytest.mark.asyncio
    async def test_detect_error(self):
        """Test error detection."""
        healing = SelfHealing()

        error = await healing.detect_error(
            error_type="ConnectionError",
            message="Connection refused",
            component="database",
        )

        assert error.error_type == "ConnectionError"
        assert error.message == "Connection refused"
        assert error.component == "database"
        assert error.recovered is False
        assert len(healing._error_history) == 1

    @pytest.mark.asyncio
    async def test_attempt_recovery(self):
        """Test recovery attempt."""
        healing = SelfHealing()
        healing.register_recovery("database", lambda: True)

        error = ErrorRecord(
            id="error_1",
            error_type="ConnectionError",
            message="Connection refused",
            timestamp=time.time(),
            component="database",
        )

        result = await healing.attempt_recovery(error)
        assert result is True
        assert error.recovered is True

    @pytest.mark.asyncio
    async def test_attempt_recovery_no_action(self):
        """Test recovery with no registered action."""
        healing = SelfHealing()

        error = ErrorRecord(
            id="error_1",
            error_type="Error",
            message="Test",
            timestamp=time.time(),
            component="unknown",
        )

        result = await healing.attempt_recovery(error)
        assert result is False

    @pytest.mark.asyncio
    async def test_heal_with_retries(self):
        """Test heal with multiple retries."""
        healing = SelfHealing()

        attempt_count = 0

        def recovery_action():
            nonlocal attempt_count
            attempt_count += 1
            return attempt_count >= 2

        healing.register_recovery("service", recovery_action, max_attempts=3)

        error = ErrorRecord(
            id="error_1",
            error_type="Error",
            message="Test",
            timestamp=time.time(),
            component="service",
        )

        result = await healing.heal(error)
        assert result is True
        assert attempt_count >= 2

    def test_get_circuit_status(self):
        """Test getting circuit status."""
        healing = SelfHealing()
        healing.register_circuit("test_circuit")

        status = healing.get_circuit_status("test_circuit")
        assert status is not None
        assert status["name"] == "test_circuit"
        assert status["state"] == "closed"

    def test_get_circuit_status_nonexistent(self):
        """Test getting status for nonexistent circuit."""
        healing = SelfHealing()
        status = healing.get_circuit_status("nonexistent")
        assert status is None

    def test_get_all_circuits(self):
        """Test getting all circuit statuses."""
        healing = SelfHealing()
        healing.register_circuit("circuit1")
        healing.register_circuit("circuit2")

        circuits = healing.get_all_circuits()
        assert len(circuits) == 2
        assert "circuit1" in circuits
        assert "circuit2" in circuits

    def test_reset_circuit(self):
        """Test resetting a circuit breaker."""
        healing = SelfHealing()
        healing.register_circuit("test_circuit")

        circuit = healing._circuits["test_circuit"]
        circuit.state = CircuitState.OPEN
        circuit.failure_count = 5

        result = healing.reset_circuit("test_circuit")
        assert result is True
        assert circuit.state == CircuitState.CLOSED
        assert circuit.failure_count == 0

    def test_reset_circuit_nonexistent(self):
        """Test resetting nonexistent circuit."""
        healing = SelfHealing()
        result = healing.reset_circuit("nonexistent")
        assert result is False

    def test_get_errors(self):
        """Test getting error history."""
        healing = SelfHealing()

        healing._error_history.append(
            ErrorRecord(
                id="error_1",
                error_type="Error1",
                message="Test 1",
                timestamp=time.time(),
                component="comp1",
            )
        )
        healing._error_history.append(
            ErrorRecord(
                id="error_2",
                error_type="Error2",
                message="Test 2",
                timestamp=time.time(),
                component="comp2",
            )
        )

        errors = healing.get_errors()
        assert len(errors) == 2

        errors = healing.get_errors(component="comp1")
        assert len(errors) == 1

    def test_get_stats(self):
        """Test getting statistics."""
        healing = SelfHealing()
        healing.register_circuit("circuit1")
        healing.register_circuit("circuit2")

        stats = healing.get_stats()

        assert stats["active_circuits"] == 2
        assert stats["open_circuits"] == 0
        assert stats["recovery_actions"] == 0

    def test_on_error_callback(self):
        """Test error callback registration."""
        healing = SelfHealing()
        callback = MagicMock()
        healing.on_error(callback)

        assert callback in healing._on_error_callbacks

    def test_on_recovery_callback(self):
        """Test recovery callback registration."""
        healing = SelfHealing()
        callback = MagicMock()
        healing.on_recovery(callback)

        assert callback in healing._on_recovery_callbacks


class TestCircuitBreaker:
    """Tests for CircuitBreaker dataclass."""

    def test_defaults(self):
        """Test default values."""
        circuit = CircuitBreaker(name="test")

        assert circuit.name == "test"
        assert circuit.failure_threshold == 5
        assert circuit.recovery_timeout == 30.0
        assert circuit.state == CircuitState.CLOSED
        assert circuit.failure_count == 0
        assert circuit.total_calls == 0

    def test_state_changes(self):
        """Test state can be changed."""
        circuit = CircuitBreaker(name="test")

        circuit.state = CircuitState.OPEN
        assert circuit.state == CircuitState.OPEN

        circuit.state = CircuitState.HALF_OPEN
        assert circuit.state == CircuitState.HALF_OPEN


class TestCircuitState:
    """Tests for CircuitState enum."""

    def test_values(self):
        """Test enum values."""
        assert CircuitState.CLOSED.value == "closed"
        assert CircuitState.OPEN.value == "open"
        assert CircuitState.HALF_OPEN.value == "half_open"


class TestRecoveryAction:
    """Tests for RecoveryAction dataclass."""

    def test_defaults(self):
        """Test default values."""
        action = RecoveryAction(name="test", action=lambda: True)

        assert action.name == "test"
        assert action.max_attempts == 3
        assert action.backoff_factor == 2.0
        assert action.current_attempt == 0
        assert action.last_result is None


class TestErrorRecord:
    """Tests for ErrorRecord dataclass."""

    def test_defaults(self):
        """Test default values."""
        error = ErrorRecord(
            id="error_1",
            error_type="TestError",
            message="Test message",
            timestamp=time.time(),
            component="test_component",
        )

        assert error.id == "error_1"
        assert error.recovered is False
        assert error.recovery_attempts == 0
