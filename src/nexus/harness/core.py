"""Agent Harness Core - Lifecycle management and hook system."""

import asyncio
import time
import threading
import logging
from typing import Any, Callable, Dict, List, Optional, Awaitable
from dataclasses import dataclass, field
from enum import Enum
from copy import deepcopy

logger = logging.getLogger(__name__)


class HookType(Enum):
    """Types of hooks in the harness."""

    PRE_EXECUTE = "pre_execute"
    POST_EXECUTE = "post_execute"
    PRE_STEP = "pre_step"
    POST_STEP = "post_step"
    ON_ERROR = "on_error"
    ON_STATE_CHANGE = "on_state_change"
    ON_TIMEOUT = "on_timeout"
    ON_RESOURCE_LIMIT = "on_resource_limit"


class AgentState(Enum):
    """State of an agent in the harness."""

    IDLE = "idle"
    INITIALIZING = "initializing"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    TIMEOUT = "timeout"
    CANCELLED = "cancelled"


@dataclass
class HookResult:
    """Result from a hook execution."""

    success: bool
    hook_type: HookType
    message: str = ""
    data: Dict[str, Any] = field(default_factory=dict)
    should_continue: bool = True  # False to stop execution
    timestamp: float = field(default_factory=time.time)


@dataclass
class StateSnapshot:
    """Snapshot of agent state for capture and restoration."""

    agent_id: str
    state: AgentState
    timestamp: float
    iteration: int = 0
    messages: List[Dict[str, Any]] = field(default_factory=list)
    variables: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "agent_id": self.agent_id,
            "state": self.state.value,
            "timestamp": self.timestamp,
            "iteration": self.iteration,
            "messages": self.messages,
            "variables": self.variables,
            "metadata": self.metadata,
        }


@dataclass
class HarnessConfig:
    """Configuration for the agent harness."""

    max_iterations: int = 100
    timeout_seconds: float = 300.0
    enable_state_capture: bool = True
    capture_interval: int = 10  # Capture every N iterations
    enable_metrics: bool = True
    max_message_history: int = 1000
    hook_timeout_seconds: float = 30.0


@dataclass
class HarnessMetrics:
    """Metrics collected by the harness."""

    total_executions: int = 0
    successful_executions: int = 0
    failed_executions: int = 0
    timeout_count: int = 0
    total_iterations: int = 0
    total_tokens: int = 0
    total_time_seconds: float = 0.0
    hook_calls: int = 0
    state_captures: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "total_executions": self.total_executions,
            "successful_executions": self.successful_executions,
            "failed_executions": self.failed_executions,
            "timeout_count": self.timeout_count,
            "total_iterations": self.total_iterations,
            "total_tokens": self.total_tokens,
            "total_time_seconds": self.total_time_seconds,
            "hook_calls": self.hook_calls,
            "state_captures": self.state_captures,
        }


class AgentHarness:
    """Agent lifecycle management with hooks and state capture."""

    def __init__(self, config: Optional[HarnessConfig] = None):
        """Initialize the harness."""
        self.config = config or HarnessConfig()
        self._hooks: Dict[HookType, List[Callable]] = {hook_type: [] for hook_type in HookType}
        self._state: AgentState = AgentState.IDLE
        self._current_iteration: int = 0
        self._snapshots: List[StateSnapshot] = []
        self._metrics = HarnessMetrics()
        self._lock = threading.RLock()
        self._agent_id: str = ""
        self._start_time: Optional[float] = None
        self._cancel_flag = threading.Event()

    def register_hook(
        self,
        hook_type: HookType,
        callback: Callable[..., Awaitable[HookResult]],
    ) -> None:
        """Register a hook callback.

        Args:
            hook_type: Type of hook to register
            callback: Async callback function
        """
        with self._lock:
            self._hooks[hook_type].append(callback)
        logger.debug(f"Registered {hook_type.value} hook")

    def unregister_hook(
        self,
        hook_type: HookType,
        callback: Callable,
    ) -> bool:
        """Unregister a hook callback."""
        with self._lock:
            if callback in self._hooks[hook_type]:
                self._hooks[hook_type].remove(callback)
                return True
        return False

    async def _run_hooks(
        self,
        hook_type: HookType,
        context: Optional[Dict[str, Any]] = None,
    ) -> List[HookResult]:
        """Run all hooks of a given type."""
        results = []
        hooks = self._hooks[hook_type]

        for hook in hooks:
            try:
                with self._lock:
                    self._metrics.hook_calls += 1

                if asyncio.iscoroutinefunction(hook):
                    result = await asyncio.wait_for(
                        hook(context or {}),
                        timeout=self.config.hook_timeout_seconds,
                    )
                else:
                    result = HookResult(
                        success=True,
                        hook_type=hook_type,
                        message="Sync hook executed",
                    )

                results.append(result)

                if not result.should_continue:
                    break

            except asyncio.TimeoutError:
                results.append(
                    HookResult(
                        success=False,
                        hook_type=hook_type,
                        message="Hook timed out",
                        should_continue=False,
                    )
                )
                break
            except Exception as e:
                results.append(
                    HookResult(
                        success=False,
                        hook_type=hook_type,
                        message=str(e),
                    )
                )
                logger.error(f"Hook {hook_type.value} failed: {e}")

        return results

    def capture_state(self, agent_id: str, messages: List, variables: Dict) -> StateSnapshot:
        """Capture current agent state."""
        snapshot = StateSnapshot(
            agent_id=agent_id,
            state=self._state,
            timestamp=time.time(),
            iteration=self._current_iteration,
            messages=[m if isinstance(m, dict) else {"content": str(m)} for m in messages][
                -self.config.max_message_history :
            ],
            variables=deepcopy(variables),
        )

        with self._lock:
            self._snapshots.append(snapshot)
            self._metrics.state_captures += 1

            # Limit snapshots
            if len(self._snapshots) > 100:
                self._snapshots = self._snapshots[-100:]

        logger.debug(f"Captured state at iteration {self._current_iteration}")
        return snapshot

    def restore_state(self, snapshot: StateSnapshot) -> bool:
        """Restore agent from a snapshot.

        Returns the restored state data - the agent implementation
        must apply this to its internal state.
        """
        self._state = snapshot.state
        self._current_iteration = snapshot.iteration
        logger.info(f"Restored state from iteration {snapshot.iteration}")
        return True

    def get_latest_snapshot(self) -> Optional[StateSnapshot]:
        """Get the most recent state snapshot."""
        with self._lock:
            return self._snapshots[-1] if self._snapshots else None

    def get_snapshots(self, limit: int = 10) -> List[StateSnapshot]:
        """Get recent snapshots."""
        with self._lock:
            return self._snapshots[-limit:]

    async def start_execution(self, agent_id: str) -> bool:
        """Start harness execution."""
        with self._lock:
            if self._state not in (AgentState.IDLE, AgentState.COMPLETED, AgentState.FAILED):
                return False

            self._agent_id = agent_id
            self._state = AgentState.INITIALIZING
            self._current_iteration = 0
            self._cancel_flag.clear()

        # Run pre-execute hooks
        results = await self._run_hooks(HookType.PRE_EXECUTE)
        if any(not r.should_continue for r in results):
            self._state = AgentState.FAILED
            return False

        with self._lock:
            self._state = AgentState.RUNNING
            self._start_time = time.time()
            self._metrics.total_executions += 1

        return True

    async def step_begin(self, context: Dict[str, Any]) -> bool:
        """Begin a step/iteration."""
        with self._lock:
            self._current_iteration += 1

            if self._current_iteration > self.config.max_iterations:
                logger.warning("Max iterations reached")
                return False

            if self._cancel_flag.is_set():
                return False

        results = await self._run_hooks(HookType.PRE_STEP, context)
        return all(r.should_continue for r in results)

    async def step_end(self, context: Dict[str, Any]) -> bool:
        """End a step/iteration."""
        results = await self._run_hooks(HookType.POST_STEP, context)

        # Capture state if enabled
        if self.config.enable_state_capture:
            if self._current_iteration % self.config.capture_interval == 0:
                # State capture would be done by the agent wrapper
                pass

        return all(r.should_continue for r in results)

    async def handle_error(self, error: Exception, context: Dict[str, Any]) -> None:
        """Handle an error during execution."""
        context["error"] = str(error)
        context["error_type"] = type(error).__name__

        with self._lock:
            self._state = AgentState.FAILED
            self._metrics.failed_executions += 1

        await self._run_hooks(HookType.ON_ERROR, context)

    async def handle_timeout(self, context: Dict[str, Any]) -> None:
        """Handle a timeout during execution."""
        with self._lock:
            self._state = AgentState.TIMEOUT
            self._metrics.timeout_count += 1

        await self._run_hooks(HookType.ON_TIMEOUT, context)

    async def end_execution(self, success: bool = True) -> None:
        """End harness execution."""
        with self._lock:
            if success:
                self._state = AgentState.COMPLETED
                self._metrics.successful_executions += 1
            else:
                self._state = AgentState.FAILED

            if self._start_time:
                self._metrics.total_time_seconds += time.time() - self._start_time

        await self._run_hooks(HookType.POST_EXECUTE)

    def cancel(self) -> None:
        """Request cancellation of execution."""
        self._cancel_flag.set()
        self._state = AgentState.CANCELLED
        logger.info("Cancellation requested")

    def pause(self) -> bool:
        """Pause execution."""
        with self._lock:
            if self._state == AgentState.RUNNING:
                self._state = AgentState.PAUSED
                return True
        return False

    def resume(self) -> bool:
        """Resume execution."""
        with self._lock:
            if self._state == AgentState.PAUSED:
                self._state = AgentState.RUNNING
                return True
        return False

    def get_state(self) -> AgentState:
        """Get current harness state."""
        return self._state

    def get_iteration(self) -> int:
        """Get current iteration count."""
        return self._current_iteration

    def get_metrics(self) -> HarnessMetrics:
        """Get harness metrics."""
        with self._lock:
            return HarnessMetrics(**self._metrics.to_dict())

    def is_cancelled(self) -> bool:
        """Check if cancellation was requested."""
        return self._cancel_flag.is_set()

    def reset(self) -> None:
        """Reset harness for new execution."""
        with self._lock:
            self._state = AgentState.IDLE
            self._current_iteration = 0
            self._snapshots.clear()
            self._cancel_flag.clear()
            self._start_time = None
