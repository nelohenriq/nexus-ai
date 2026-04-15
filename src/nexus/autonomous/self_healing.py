"""Self-Healing - Error detection and automatic recovery with circuit breakers."""

import asyncio
import threading
import time
import logging
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime

logger = logging.getLogger(__name__)


class CircuitState(Enum):
    """Circuit breaker states."""

    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


@dataclass
class CircuitBreaker:
    """Circuit breaker for a service."""

    name: str
    failure_threshold: int = 5
    recovery_timeout: float = 30.0
    half_open_max_calls: int = 3

    state: CircuitState = CircuitState.CLOSED
    failure_count: int = 0
    success_count: int = 0
    last_failure_time: Optional[float] = None
    last_state_change: float = field(default_factory=time.time)
    total_calls: int = 0
    total_failures: int = 0
    total_successes: int = 0


@dataclass
class RecoveryAction:
    """A recovery action to execute."""

    name: str
    action: Callable
    max_attempts: int = 3
    backoff_factor: float = 2.0
    current_attempt: int = 0
    last_attempt_time: Optional[float] = None
    last_result: Optional[bool] = None


@dataclass
class ErrorRecord:
    """Record of an error occurrence."""

    id: str
    error_type: str
    message: str
    timestamp: float
    component: str
    recovered: bool = False
    recovery_attempts: int = 0


class SelfHealing:
    """Self-healing system with error detection and recovery."""

    def __init__(self):
        self._circuits: Dict[str, CircuitBreaker] = {}
        self._recovery_actions: Dict[str, RecoveryAction] = {}
        self._error_history: List[ErrorRecord] = []
        self._lock = threading.RLock()
        self._error_id_counter = 0
        self._on_error_callbacks: List[Callable] = []
        self._on_recovery_callbacks: List[Callable] = []
        self._stats = {
            "errors_detected": 0,
            "recoveries_attempted": 0,
            "recoveries_succeeded": 0,
            "circuit_opens": 0,
        }

    def register_circuit(
        self,
        name: str,
        failure_threshold: int = 5,
        recovery_timeout: float = 30.0,
    ) -> CircuitBreaker:
        """Register a circuit breaker."""
        with self._lock:
            circuit = CircuitBreaker(
                name=name,
                failure_threshold=failure_threshold,
                recovery_timeout=recovery_timeout,
            )
            self._circuits[name] = circuit
            logger.info(f"Registered circuit breaker: {name}")
            return circuit

    def register_recovery(
        self,
        name: str,
        action: Callable,
        max_attempts: int = 3,
        backoff_factor: float = 2.0,
    ) -> RecoveryAction:
        """Register a recovery action."""
        with self._lock:
            recovery = RecoveryAction(
                name=name,
                action=action,
                max_attempts=max_attempts,
                backoff_factor=backoff_factor,
            )
            self._recovery_actions[name] = recovery
            logger.info(f"Registered recovery action: {name}")
            return recovery

    async def call_with_circuit(
        self,
        circuit_name: str,
        func: Callable,
        *args,
        **kwargs,
    ) -> Any:
        """Execute a function through a circuit breaker."""
        circuit = self._circuits.get(circuit_name)
        if not circuit:
            return await self._execute_func(func, *args, **kwargs)

        with self._lock:
            if circuit.state == CircuitState.OPEN:
                if time.time() - circuit.last_failure_time >= circuit.recovery_timeout:
                    circuit.state = CircuitState.HALF_OPEN
                    circuit.success_count = 0
                    logger.info(f"Circuit {circuit_name} entering half-open state")
                else:
                    raise Exception(f"Circuit {circuit_name} is open")

        try:
            result = await self._execute_func(func, *args, **kwargs)
            await self._record_success(circuit_name)
            return result
        except Exception as e:
            await self._record_failure(circuit_name, str(e))
            raise

    async def _execute_func(self, func: Callable, *args, **kwargs) -> Any:
        """Execute a function, handling async/sync."""
        if asyncio.iscoroutinefunction(func):
            return await func(*args, **kwargs)
        else:
            loop = asyncio.get_event_loop()
            return await loop.run_in_executor(None, func, *args, **kwargs)

    async def _record_success(self, circuit_name: str) -> None:
        """Record successful call."""
        with self._lock:
            circuit = self._circuits.get(circuit_name)
            if not circuit:
                return

            circuit.total_calls += 1
            circuit.total_successes += 1
            circuit.success_count += 1

            if circuit.state == CircuitState.HALF_OPEN:
                if circuit.success_count >= circuit.half_open_max_calls:
                    circuit.state = CircuitState.CLOSED
                    circuit.failure_count = 0
                    logger.info(f"Circuit {circuit_name} closed")

    async def _record_failure(self, circuit_name: str, error: str) -> None:
        """Record failed call."""
        with self._lock:
            circuit = self._circuits.get(circuit_name)
            if not circuit:
                return

            circuit.total_calls += 1
            circuit.total_failures += 1
            circuit.failure_count += 1
            circuit.last_failure_time = time.time()

            if circuit.state == CircuitState.HALF_OPEN:
                circuit.state = CircuitState.OPEN
                self._stats["circuit_opens"] += 1
                logger.warning(f"Circuit {circuit_name} reopened")

            elif circuit.state == CircuitState.CLOSED:
                if circuit.failure_count >= circuit.failure_threshold:
                    circuit.state = CircuitState.OPEN
                    self._stats["circuit_opens"] += 1
                    logger.warning(f"Circuit {circuit_name} opened")

    async def detect_error(
        self,
        error_type: str,
        message: str,
        component: str,
    ) -> ErrorRecord:
        """Detect and record an error."""
        self._stats["errors_detected"] += 1

        with self._lock:
            self._error_id_counter += 1
            record = ErrorRecord(
                id=f"error_{self._error_id_counter}",
                error_type=error_type,
                message=message,
                timestamp=time.time(),
                component=component,
            )
            self._error_history.append(record)

        logger.error(f"Error detected [{error_type}]: {message} in {component}")

        for callback in self._on_error_callbacks:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(record)
                else:
                    callback(record)
            except Exception as e:
                logger.error(f"Error callback failed: {e}")

        return record

    async def attempt_recovery(self, error: ErrorRecord) -> bool:
        """Attempt recovery for an error."""
        self._stats["recoveries_attempted"] += 1

        recovery = self._recovery_actions.get(error.component)
        if not recovery:
            logger.warning(f"No recovery action for: {error.component}")
            return False

        backoff = recovery.backoff_factor**recovery.current_attempt
        delay = min(backoff, 60.0)

        if recovery.last_attempt_time:
            elapsed = time.time() - recovery.last_attempt_time
            if elapsed < delay:
                await asyncio.sleep(delay - elapsed)

        recovery.current_attempt += 1
        recovery.last_attempt_time = time.time()

        try:
            if asyncio.iscoroutinefunction(recovery.action):
                result = await recovery.action()
            else:
                loop = asyncio.get_event_loop()
                result = await loop.run_in_executor(None, recovery.action)

            recovery.last_result = result
            error.recovery_attempts += 1

            if result:
                error.recovered = True
                self._stats["recoveries_succeeded"] += 1
                recovery.current_attempt = 0
                logger.info(f"Recovery succeeded for: {error.component}")

                for callback in self._on_recovery_callbacks:
                    try:
                        if asyncio.iscoroutinefunction(callback):
                            await callback(error)
                        else:
                            callback(error)
                    except Exception as e:
                        logger.error(f"Recovery callback failed: {e}")

                return True

        except Exception as e:
            logger.error(f"Recovery attempt failed: {e}")
            recovery.last_result = False
            error.recovery_attempts += 1

        if recovery.current_attempt >= recovery.max_attempts:
            logger.error(f"Recovery max attempts reached for: {error.component}")
            recovery.current_attempt = 0

        return False

    async def heal(self, error: ErrorRecord) -> bool:
        """Attempt healing with retries."""
        recovery = self._recovery_actions.get(error.component)
        if not recovery:
            return False

        for attempt in range(recovery.max_attempts):
            if await self.attempt_recovery(error):
                return True
            await asyncio.sleep(recovery.backoff_factor**attempt)

        return False

    def get_circuit_status(self, name: str) -> Optional[Dict[str, Any]]:
        """Get circuit breaker status."""
        with self._lock:
            circuit = self._circuits.get(name)
            if not circuit:
                return None

            return {
                "name": circuit.name,
                "state": circuit.state.value,
                "failure_count": circuit.failure_count,
                "total_calls": circuit.total_calls,
                "total_failures": circuit.total_failures,
                "total_successes": circuit.total_successes,
            }

    def get_all_circuits(self) -> Dict[str, Dict[str, Any]]:
        """Get all circuit breaker statuses."""
        with self._lock:
            return {
                name: {
                    "state": circuit.state.value,
                    "failure_count": circuit.failure_count,
                    "total_calls": circuit.total_calls,
                }
                for name, circuit in self._circuits.items()
            }

    def reset_circuit(self, name: str) -> bool:
        """Manually reset a circuit breaker."""
        with self._lock:
            circuit = self._circuits.get(name)
            if not circuit:
                return False

            circuit.state = CircuitState.CLOSED
            circuit.failure_count = 0
            circuit.success_count = 0
            logger.info(f"Circuit {name} manually reset")
            return True

    def get_errors(
        self,
        component: Optional[str] = None,
        recovered: Optional[bool] = None,
        limit: int = 100,
    ) -> List[ErrorRecord]:
        """Get error history."""
        with self._lock:
            errors = self._error_history.copy()

        if component:
            errors = [e for e in errors if e.component == component]
        if recovered is not None:
            errors = [e for e in errors if e.recovered == recovered]

        return errors[-limit:]

    def get_stats(self) -> Dict[str, Any]:
        """Get self-healing statistics."""
        with self._lock:
            return {
                **self._stats,
                "active_circuits": len(self._circuits),
                "open_circuits": len(
                    [c for c in self._circuits.values() if c.state == CircuitState.OPEN]
                ),
                "recovery_actions": len(self._recovery_actions),
                "total_errors": len(self._error_history),
                "unrecovered_errors": len([e for e in self._error_history if not e.recovered]),
            }

    def on_error(self, callback: Callable) -> None:
        """Add error detection callback."""
        self._on_error_callbacks.append(callback)

    def on_recovery(self, callback: Callable) -> None:
        """Add recovery callback."""
        self._on_recovery_callbacks.append(callback)
