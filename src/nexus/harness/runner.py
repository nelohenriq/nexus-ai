"""Harness Runner - Executes agents with parallel support and result aggregation."""

import asyncio
import time
import threading
import logging
from typing import Any, Callable, Dict, List, Optional, Awaitable
from dataclasses import dataclass, field
from enum import Enum
from concurrent.futures import ThreadPoolExecutor

from nexus.harness.core import AgentHarness, HarnessConfig, AgentState
from nexus.harness.context import ExecutionContext, ExecutionResult, ResourceLimits

logger = logging.getLogger(__name__)


class ExecutionPriority(Enum):
    """Priority of execution."""

    HIGH = 1
    MEDIUM = 2
    LOW = 3


@dataclass
class ExecutionTask:
    """A task to execute."""

    task_id: str
    agent_factory: Callable[[], Any]
    priority: ExecutionPriority = ExecutionPriority.MEDIUM
    dependencies: List[str] = field(default_factory=list)
    config: Optional[HarnessConfig] = None
    limits: Optional[ResourceLimits] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TaskResult:
    """Result of a task execution."""

    task_id: str
    success: bool
    result: Any = None
    error: Optional[str] = None
    duration_seconds: float = 0.0
    harness_metrics: Dict[str, Any] = field(default_factory=dict)
    context_stats: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "task_id": self.task_id,
            "success": self.success,
            "result": str(self.result) if self.result else None,
            "error": self.error,
            "duration_seconds": self.duration_seconds,
            "harness_metrics": self.harness_metrics,
            "context_stats": self.context_stats,
        }


@dataclass
class AggregatedResult:
    """Aggregated results from multiple task executions."""

    total_tasks: int
    successful_tasks: int
    failed_tasks: int
    total_duration_seconds: float
    task_results: List[TaskResult] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "total_tasks": self.total_tasks,
            "successful_tasks": self.successful_tasks,
            "failed_tasks": self.failed_tasks,
            "total_duration_seconds": self.total_duration_seconds,
            "task_results": [r.to_dict() for r in self.task_results],
            "metadata": self.metadata,
        }

    @property
    def success_rate(self) -> float:
        """Calculate success rate."""
        if self.total_tasks == 0:
            return 0.0
        return self.successful_tasks / self.total_tasks


@dataclass
class RunnerConfig:
    """Configuration for the harness runner."""

    max_parallel_executions: int = 4
    default_timeout_seconds: float = 300.0
    retry_failed_tasks: bool = False
    max_retries: int = 2
    enable_progress_tracking: bool = True
    collect_all_results: bool = True


@dataclass
class ExecutionPlan:
    """Plan for executing multiple tasks."""

    tasks: List[ExecutionTask]
    parallel_groups: List[List[str]] = field(default_factory=list)
    dependencies: Dict[str, List[str]] = field(default_factory=dict)

    def get_ready_tasks(self, completed: set) -> List[str]:
        """Get tasks ready to execute based on dependencies."""
        ready = []
        for task in self.tasks:
            if task.task_id in completed:
                continue
            if all(dep in completed for dep in task.dependencies):
                ready.append(task.task_id)
        return ready


class HarnessRunner:
    """Runner for executing agents in harness."""

    def __init__(self, config: Optional[RunnerConfig] = None):
        """Initialize the runner."""
        self.config = config or RunnerConfig()
        self._harnesses: Dict[str, AgentHarness] = {}
        self._contexts: Dict[str, ExecutionContext] = {}
        self._results: Dict[str, TaskResult] = {}
        self._progress_callbacks: List[Callable] = []
        self._lock = threading.RLock()
        self._stats = {
            "total_runs": 0,
            "successful_runs": 0,
            "failed_runs": 0,
            "total_tasks_executed": 0,
        }

    def add_progress_callback(self, callback: Callable) -> None:
        """Add a progress callback."""
        self._progress_callbacks.append(callback)

    async def _notify_progress(self, event: Dict[str, Any]) -> None:
        """Notify progress callbacks."""
        for callback in self._progress_callbacks:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(event)
                else:
                    callback(event)
            except Exception as e:
                logger.error(f"Progress callback failed: {e}")

    async def execute_task(
        self,
        task: ExecutionTask,
        agent_func: Callable,
    ) -> TaskResult:
        """Execute a single task in harness."""
        task_id = task.task_id
        start_time = time.time()

        # Create harness and context
        config = task.config or HarnessConfig()
        limits = task.limits or ResourceLimits()

        harness = AgentHarness(config)
        context = ExecutionContext(limits)

        with self._lock:
            self._harnesses[task_id] = harness
            self._contexts[task_id] = context

        try:
            # Start execution
            await harness.start_execution(task_id)
            context.start()

            # Execute the agent function
            result = None
            error = None

            try:
                if asyncio.iscoroutinefunction(agent_func):
                    result = await agent_func()
                else:
                    loop = asyncio.get_event_loop()
                    result = await loop.run_in_executor(None, agent_func)

            except Exception as e:
                error = str(e)
                await harness.handle_error(e, {"task_id": task_id})
                context.end(success=False, error=error)

            # End execution
            if error is None:
                await harness.end_execution(success=True)
                context_result = context.end(success=True)
            else:
                await harness.end_execution(success=False)
                context_result = context.end(success=False, error=error)

            # Create task result
            duration = time.time() - start_time
            task_result = TaskResult(
                task_id=task_id,
                success=error is None,
                result=result,
                error=error,
                duration_seconds=duration,
                harness_metrics=harness.get_metrics().to_dict(),
                context_stats=context_result.to_dict(),
            )

            # Update stats
            with self._lock:
                self._stats["total_tasks_executed"] += 1
                if error is None:
                    self._stats["successful_runs"] += 1
                else:
                    self._stats["failed_runs"] += 1

            return task_result

        finally:
            # Cleanup
            with self._lock:
                self._harnesses.pop(task_id, None)
                self._contexts.pop(task_id, None)

    async def execute_parallel(
        self,
        tasks: List[ExecutionTask],
        agent_factories: Dict[str, Callable],
    ) -> AggregatedResult:
        """Execute multiple tasks in parallel."""
        start_time = time.time()
        results = []

        # Create execution semaphore
        semaphore = asyncio.Semaphore(self.config.max_parallel_executions)

        async def run_task(task: ExecutionTask) -> TaskResult:
            async with semaphore:
                agent_func = agent_factories.get(task.task_id)
                if agent_func is None:
                    return TaskResult(
                        task_id=task.task_id,
                        success=False,
                        error="No agent factory provided",
                    )

                result = await self.execute_task(task, agent_func)

                # Notify progress
                if self.config.enable_progress_tracking:
                    await self._notify_progress(
                        {
                            "event": "task_complete",
                            "task_id": task.task_id,
                            "success": result.success,
                        }
                    )

                return result

        # Execute all tasks
        with self._lock:
            self._stats["total_runs"] += 1

        coroutines = [run_task(task) for task in tasks]
        results = await asyncio.gather(*coroutines, return_exceptions=True)

        # Process results
        task_results = []
        successful = 0
        failed = 0

        for i, result in enumerate(results):
            if isinstance(result, Exception):
                task_results.append(
                    TaskResult(
                        task_id=tasks[i].task_id,
                        success=False,
                        error=str(result),
                    )
                )
                failed += 1
            else:
                task_results.append(result)
                if result.success:
                    successful += 1
                else:
                    failed += 1

        duration = time.time() - start_time

        return AggregatedResult(
            total_tasks=len(tasks),
            successful_tasks=successful,
            failed_tasks=failed,
            total_duration_seconds=duration,
            task_results=task_results,
        )

    async def execute_plan(
        self, plan: ExecutionPlan, agent_factories: Dict[str, Callable]
    ) -> AggregatedResult:
        """Execute tasks according to dependency plan."""
        start_time = time.time()
        results: Dict[str, TaskResult] = {}
        completed: set = set()

        while len(completed) < len(plan.tasks):
            # Get ready tasks
            ready_ids = plan.get_ready_tasks(completed)
            if not ready_ids:
                # No tasks ready - check for deadlock
                remaining = [t.task_id for t in plan.tasks if t.task_id not in completed]
                if remaining:
                    logger.error(f"Deadlock detected, remaining tasks: {remaining}")
                    break
                break

            # Get ready task objects
            ready_tasks = [t for t in plan.tasks if t.task_id in ready_ids]

            # Execute ready tasks in parallel
            batch_result = await self.execute_parallel(ready_tasks, agent_factories)

            # Process batch results
            for task_result in batch_result.task_results:
                results[task_result.task_id] = task_result
                if task_result.success:
                    completed.add(task_result.task_id)

            # Notify progress
            if self.config.enable_progress_tracking:
                await self._notify_progress(
                    {
                        "event": "batch_complete",
                        "completed": len(completed),
                        "total": len(plan.tasks),
                    }
                )

        duration = time.time() - start_time
        task_results = list(results.values())

        return AggregatedResult(
            total_tasks=len(plan.tasks),
            successful_tasks=sum(1 for r in task_results if r.success),
            failed_tasks=sum(1 for r in task_results if not r.success),
            total_duration_seconds=duration,
            task_results=task_results,
        )

    def get_harness(self, task_id: str) -> Optional[AgentHarness]:
        """Get harness for a task."""
        return self._harnesses.get(task_id)

    def get_context(self, task_id: str) -> Optional[ExecutionContext]:
        """Get context for a task."""
        return self._contexts.get(task_id)

    def get_stats(self) -> Dict[str, Any]:
        """Get runner statistics."""
        with self._lock:
            return {
                **self._stats,
                "active_harnesses": len(self._harnesses),
                "active_contexts": len(self._contexts),
            }

    def cancel_task(self, task_id: str) -> bool:
        """Cancel a running task."""
        harness = self._harnesses.get(task_id)
        context = self._contexts.get(task_id)

        if harness:
            harness.cancel()
        if context:
            context.cancel()

        return harness is not None or context is not None

    def cancel_all(self) -> int:
        """Cancel all running tasks."""
        count = 0
        for task_id in list(self._harnesses.keys()):
            self.cancel_task(task_id)
            count += 1
        return count
