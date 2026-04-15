"""Agent Wrapper - Wraps agents for interception and observability."""

import asyncio
import time
import threading
import logging
from typing import Any, Callable, Dict, List, Optional, Awaitable
from dataclasses import dataclass, field
from enum import Enum
import functools

logger = logging.getLogger(__name__)


class InterceptionPoint(Enum):
    """Points where calls can be intercepted."""

    BEFORE_CALL = "before_call"
    AFTER_CALL = "after_call"
    ON_ERROR = "on_error"
    ON_RESULT = "on_result"
    ON_TOOL_CALL = "on_tool_call"
    ON_MESSAGE = "on_message"
    ON_THINKING = "on_thinking"


@dataclass
class InterceptionResult:
    """Result from an interception."""

    should_proceed: bool = True
    modified_args: Optional[Dict[str, Any]] = None
    modified_result: Any = None
    message: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class CallRecord:
    """Record of an intercepted call."""

    timestamp: float
    method: str
    args: Dict[str, Any]
    result: Any = None
    error: Optional[str] = None
    duration_seconds: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "timestamp": self.timestamp,
            "method": self.method,
            "args": self.args,
            "result": str(self.result) if self.result else None,
            "error": self.error,
            "duration_seconds": self.duration_seconds,
            "metadata": self.metadata,
        }


class AgentWrapper:
    """Wraps an agent to intercept calls and add observability."""

    def __init__(self, agent_id: str):
        """Initialize the wrapper."""
        self.agent_id = agent_id
        self._interceptors: Dict[InterceptionPoint, List[Callable]] = {
            point: [] for point in InterceptionPoint
        }
        self._call_history: List[CallRecord] = []
        self._metrics = {
            "total_calls": 0,
            "successful_calls": 0,
            "failed_calls": 0,
            "total_duration": 0.0,
            "tool_calls": 0,
            "messages_sent": 0,
        }
        self._lock = threading.RLock()
        self._enabled = True

    def add_interceptor(
        self,
        point: InterceptionPoint,
        interceptor: Callable[..., Awaitable[InterceptionResult]],
    ) -> None:
        """Add an interceptor at a specific point."""
        with self._lock:
            self._interceptors[point].append(interceptor)
        logger.debug(f"Added interceptor at {point.value}")

    def remove_interceptor(
        self,
        point: InterceptionPoint,
        interceptor: Callable,
    ) -> bool:
        """Remove an interceptor."""
        with self._lock:
            if interceptor in self._interceptors[point]:
                self._interceptors[point].remove(interceptor)
                return True
        return False

    async def _run_interceptors(
        self,
        point: InterceptionPoint,
        context: Dict[str, Any],
    ) -> InterceptionResult:
        """Run all interceptors at a point."""
        interceptors = self._interceptors[point]
        result = InterceptionResult()

        for interceptor in interceptors:
            try:
                if asyncio.iscoroutinefunction(interceptor):
                    ir = await interceptor(context)
                else:
                    ir = interceptor(context)
                    if ir is None:
                        ir = InterceptionResult()

                # Merge results
                if not ir.should_proceed:
                    result.should_proceed = False
                    break

                if ir.modified_args:
                    result.modified_args = {**(result.modified_args or {}), **ir.modified_args}
                if ir.modified_result is not None:
                    result.modified_result = ir.modified_result

            except Exception as e:
                logger.error(f"Interceptor at {point.value} failed: {e}")

        return result

    async def wrap_call(
        self,
        method: str,
        func: Callable,
        *args,
        **kwargs,
    ) -> Any:
        """Wrap a function call with interception."""
        if not self._enabled:
            return (
                await func(*args, **kwargs)
                if asyncio.iscoroutinefunction(func)
                else func(*args, **kwargs)
            )

        start_time = time.time()
        call_args = {"args": args, "kwargs": kwargs}
        error = None
        result = None

        # Before call interception
        before_result = await self._run_interceptors(
            InterceptionPoint.BEFORE_CALL,
            {"method": method, "args": call_args},
        )

        if not before_result.should_proceed:
            logger.info(f"Call to {method} blocked by interceptor")
            return before_result.modified_result

        # Apply modified args
        if before_result.modified_args:
            call_args.update(before_result.modified_args)

        try:
            # Execute the function
            if asyncio.iscoroutinefunction(func):
                result = await func(**call_args.get("kwargs", {}))
            else:
                result = func(**call_args.get("kwargs", {}))

            # On result interception
            on_result = await self._run_interceptors(
                InterceptionPoint.ON_RESULT,
                {"method": method, "result": result},
            )

            if on_result.modified_result is not None:
                result = on_result.modified_result

            # After call interception
            await self._run_interceptors(
                InterceptionPoint.AFTER_CALL,
                {"method": method, "result": result},
            )

            with self._lock:
                self._metrics["successful_calls"] += 1

        except Exception as e:
            error = str(e)
            logger.error(f"Call to {method} failed: {e}")

            # On error interception
            await self._run_interceptors(
                InterceptionPoint.ON_ERROR,
                {"method": method, "error": error},
            )

            with self._lock:
                self._metrics["failed_calls"] += 1

            raise

        finally:
            # Record the call
            duration = time.time() - start_time
            record = CallRecord(
                timestamp=start_time,
                method=method,
                args=call_args,
                result=result,
                error=error,
                duration_seconds=duration,
            )

            with self._lock:
                self._call_history.append(record)
                self._metrics["total_calls"] += 1
                self._metrics["total_duration"] += duration

                # Limit history
                if len(self._call_history) > 1000:
                    self._call_history = self._call_history[-1000:]

        return result

    def wrap_method(self, method_name: str, method: Callable) -> Callable:
        """Wrap a method for interception.

        Returns a wrapped method that can be called normally.
        """

        @functools.wraps(method)
        async def async_wrapper(*args, **kwargs):
            return await self.wrap_call(method_name, method, *args, **kwargs)

        @functools.wraps(method)
        def sync_wrapper(*args, **kwargs):
            # For sync methods, we can't await
            return method(*args, **kwargs)

        if asyncio.iscoroutinefunction(method):
            return async_wrapper
        return sync_wrapper

    def record_tool_call(self, tool_name: str, arguments: Dict, result: Any) -> None:
        """Record a tool call."""
        record = CallRecord(
            timestamp=time.time(),
            method=f"tool:{tool_name}",
            args={"arguments": arguments},
            result=result,
        )

        with self._lock:
            self._call_history.append(record)
            self._metrics["tool_calls"] += 1

    def record_message(self, role: str, content: str) -> None:
        """Record a message."""
        record = CallRecord(
            timestamp=time.time(),
            method=f"message:{role}",
            args={"content": content},
        )

        with self._lock:
            self._call_history.append(record)
            self._metrics["messages_sent"] += 1

    def get_call_history(self, limit: int = 100) -> List[CallRecord]:
        """Get recent call history."""
        with self._lock:
            return self._call_history[-limit:]

    def get_metrics(self) -> Dict[str, Any]:
        """Get wrapper metrics."""
        with self._lock:
            return {
                **self._metrics,
                "agent_id": self.agent_id,
            }

    def enable(self) -> None:
        """Enable interception."""
        self._enabled = True

    def disable(self) -> None:
        """Disable interception."""
        self._enabled = False

    def clear_history(self) -> None:
        """Clear call history."""
        with self._lock:
            self._call_history.clear()


@dataclass
class WrappedAgent:
    """An agent wrapped with a wrapper."""

    agent_id: str
    agent: Any
    wrapper: AgentWrapper

    def __post_init__(self):
        """Post-initialization to set up wrapping."""
        self._original_methods: Dict[str, Callable] = {}
        self._wrap_agent()

    def _wrap_agent(self) -> None:
        """Wrap the agent's methods."""
        # Get all callable methods from the agent
        for attr_name in dir(self.agent):
            if attr_name.startswith("_"):
                continue

            attr = getattr(self.agent, attr_name)
            if callable(attr):
                wrapped = self.wrapper.wrap_method(attr_name, attr)
                self._original_methods[attr_name] = attr
                # Note: We don't actually replace the method
                # The wrapper is used explicitly via wrap_call

    def get_original_method(self, method_name: str) -> Optional[Callable]:
        """Get an original unwrapped method."""
        return self._original_methods.get(method_name)

    async def call(self, method_name: str, *args, **kwargs) -> Any:
        """Call a method through the wrapper."""
        method = self._original_methods.get(method_name)
        if method is None:
            method = getattr(self.agent, method_name, None)

        if method is None:
            raise AttributeError(f"Method {method_name} not found")

        return await self.wrapper.wrap_call(method_name, method, *args, **kwargs)

    def get_wrapper(self) -> AgentWrapper:
        """Get the wrapper."""
        return self.wrapper
