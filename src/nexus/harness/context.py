"""Execution Context - Isolated execution environment with resource limits."""

import asyncio
import time
import threading
import logging
from typing import Any, Dict, Optional, List
from dataclasses import dataclass, field
from enum import Enum

# Note: resource module is Unix-only, handle import gracefully
try:
    import resource

    HAS_RESOURCE = True
except ImportError:
    HAS_RESOURCE = False

logger = logging.getLogger(__name__)


class ExecutionStatus(Enum):
    """Status of execution."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    TIMEOUT = "timeout"
    CANCELLED = "cancelled"


@dataclass
class ResourceLimits:
    """Resource limits for execution."""

    max_memory_mb: int = 1024
    max_cpu_seconds: float = 300.0
    max_file_descriptors: int = 256
    max_output_size_mb: int = 100
    max_iterations: int = 1000
    timeout_seconds: float = 600.0


@dataclass
class ExecutionResult:
    """Result of execution."""

    status: ExecutionStatus
    output: Any = None
    error: Optional[str] = None
    duration_seconds: float = 0.0
    iterations: int = 0
    tokens_used: int = 0
    memory_peak_mb: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "status": self.status.value,
            "output": str(self.output) if self.output else None,
            "error": self.error,
            "duration_seconds": self.duration_seconds,
            "iterations": self.iterations,
            "tokens_used": self.tokens_used,
            "memory_peak_mb": self.memory_peak_mb,
            "metadata": self.metadata,
        }


class ExecutionContext:
    """Isolated execution environment with resource management."""

    def __init__(self, limits: Optional[ResourceLimits] = None):
        """Initialize the execution context."""
        self.limits = limits or ResourceLimits()
        self._status = ExecutionStatus.PENDING
        self._start_time: Optional[float] = None
        self._end_time: Optional[float] = None
        self._iterations = 0
        self._tokens_used = 0
        self._memory_samples: List[float] = []
        self._lock = threading.RLock()
        self._cancel_event = threading.Event()
        self._timeout_timer: Optional[threading.Timer] = None
        self._output_buffer: List[Any] = []
        self._error: Optional[str] = None

    def _get_memory_usage(self) -> float:
        """Get current memory usage in MB."""
        try:
            import psutil

            process = psutil.Process()
            return process.memory_info().rss / (1024 * 1024)
        except ImportError:
            # Fallback if psutil not available
            return 0.0

    def start(self) -> bool:
        """Start the execution context."""
        with self._lock:
            if self._status != ExecutionStatus.PENDING:
                return False

            self._status = ExecutionStatus.RUNNING
            self._start_time = time.time()
            self._cancel_event.clear()

            # Setup timeout timer
            if self.limits.timeout_seconds > 0:
                self._timeout_timer = threading.Timer(
                    self.limits.timeout_seconds,
                    self._handle_timeout,
                )
                self._timeout_timer.daemon = True
                self._timeout_timer.start()

            logger.debug(f"Execution context started with timeout {self.limits.timeout_seconds}s")
            return True

    def end(self, success: bool = True, error: Optional[str] = None) -> ExecutionResult:
        """End the execution context."""
        with self._lock:
            if self._timeout_timer:
                self._timeout_timer.cancel()
                self._timeout_timer = None

            self._end_time = time.time()
            duration = self._end_time - (self._start_time or self._end_time)

            if self._status == ExecutionStatus.TIMEOUT:
                status = ExecutionStatus.TIMEOUT
            elif self._status == ExecutionStatus.CANCELLED:
                status = ExecutionStatus.CANCELLED
            elif success:
                status = ExecutionStatus.COMPLETED
            else:
                status = ExecutionStatus.FAILED

            self._status = status
            self._error = error

            # Calculate peak memory
            peak_memory = max(self._memory_samples) if self._memory_samples else 0.0

            return ExecutionResult(
                status=status,
                output=self._output_buffer,
                error=error or self._error,
                duration_seconds=duration,
                iterations=self._iterations,
                tokens_used=self._tokens_used,
                memory_peak_mb=peak_memory,
            )

    def _handle_timeout(self) -> None:
        """Handle timeout event."""
        with self._lock:
            self._status = ExecutionStatus.TIMEOUT
            self._cancel_event.set()
        logger.warning(f"Execution timed out after {self.limits.timeout_seconds}s")

    def cancel(self) -> None:
        """Cancel execution."""
        with self._lock:
            self._status = ExecutionStatus.CANCELLED
            self._cancel_event.set()
            if self._timeout_timer:
                self._timeout_timer.cancel()
        logger.info("Execution cancelled")

    def is_cancelled(self) -> bool:
        """Check if execution was cancelled."""
        return self._cancel_event.is_set() or self._status == ExecutionStatus.CANCELLED

    def is_timeout(self) -> bool:
        """Check if execution timed out."""
        return self._status == ExecutionStatus.TIMEOUT

    def check_limits(self) -> Dict[str, bool]:
        """Check if any limits are exceeded.

        Returns:
            Dictionary of limit name -> exceeded status
        """
        exceeded = {}

        # Check memory
        current_memory = self._get_memory_usage()
        self._memory_samples.append(current_memory)

        exceeded["memory"] = current_memory > self.limits.max_memory_mb

        # Check iterations
        exceeded["iterations"] = self._iterations > self.limits.max_iterations

        # Check CPU time (if available)
        try:
            import psutil

            process = psutil.Process()
            cpu_time = process.cpu_times().user + process.cpu_times().system
            exceeded["cpu_time"] = cpu_time > self.limits.max_cpu_seconds
        except (ImportError, Exception):
            exceeded["cpu_time"] = False

        return exceeded

    def increment_iteration(self) -> bool:
        """Increment iteration count and check limits.

        Returns:
            True if within limits, False if exceeded
        """
        with self._lock:
            self._iterations += 1

            # Check limits
            exceeded = self.check_limits()
            if any(exceeded.values()):
                logger.warning(f"Limit exceeded: {exceeded}")
                return False

            return True

    def add_tokens(self, count: int) -> None:
        """Add to token usage count."""
        with self._lock:
            self._tokens_used += count

    def append_output(self, output: Any) -> None:
        """Append to output buffer."""
        with self._lock:
            self._output_buffer.append(output)

            # Check output size limit
            try:
                import sys

                size = sys.getsizeof(self._output_buffer) / (1024 * 1024)
                if size > self.limits.max_output_size_mb:
                    logger.warning("Output size limit exceeded")
            except Exception:
                pass

    def get_status(self) -> ExecutionStatus:
        """Get current execution status."""
        return self._status

    def get_iterations(self) -> int:
        """Get current iteration count."""
        return self._iterations

    def get_elapsed_time(self) -> float:
        """Get elapsed time in seconds."""
        if self._start_time is None:
            return 0.0
        return time.time() - self._start_time

    def get_remaining_time(self) -> float:
        """Get remaining time before timeout."""
        if self._start_time is None:
            return self.limits.timeout_seconds
        elapsed = time.time() - self._start_time
        return max(0.0, self.limits.timeout_seconds - elapsed)

    def get_stats(self) -> Dict[str, Any]:
        """Get execution statistics."""
        with self._lock:
            return {
                "status": self._status.value,
                "iterations": self._iterations,
                "tokens_used": self._tokens_used,
                "elapsed_seconds": self.get_elapsed_time(),
                "remaining_seconds": self.get_remaining_time(),
                "current_memory_mb": self._get_memory_usage(),
            }

    def reset(self) -> None:
        """Reset the context for reuse."""
        with self._lock:
            self._status = ExecutionStatus.PENDING
            self._start_time = None
            self._end_time = None
            self._iterations = 0
            self._tokens_used = 0
            self._memory_samples.clear()
            self._output_buffer.clear()
            self._error = None
            self._cancel_event.clear()
