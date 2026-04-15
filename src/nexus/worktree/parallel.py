"""Parallel Execution - Run multiple agents in isolated worktrees."""

import asyncio
import time
import threading
import logging
from typing import Any, Callable, Dict, List, Optional, Awaitable
from dataclasses import dataclass, field
from enum import Enum
from concurrent.futures import ThreadPoolExecutor

logger = logging.getLogger(__name__)


class TaskStatus(Enum):
    """Status of a parallel task."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    MERGED = "merged"
    CONFLICT = "conflict"


@dataclass
class ParallelConfig:
    """Configuration for parallel execution."""

    max_parallel: int = 4
    timeout_per_task: float = 600.0
    merge_timeout: float = 300.0
    retry_failed: bool = True
    max_retries: int = 2
    conflict_strategy: str = "fail"  # "fail", "ours", "theirs", "manual"


@dataclass
class TaskDistribution:
    """Distribution of tasks to agents."""

    task_id: str
    agent_id: str
    worktree_id: str
    status: TaskStatus = TaskStatus.PENDING
    result: Any = None
    error: Optional[str] = None
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    retry_count: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "task_id": self.task_id,
            "agent_id": self.agent_id,
            "worktree_id": self.worktree_id,
            "status": self.status.value,
            "error": self.error,
            "retry_count": self.retry_count,
        }


@dataclass
class MergeResult:
    """Result of merging worktrees."""

    success: bool
    worktree_ids: List[str]
    merged_branch: Optional[str] = None
    conflicts: List[Dict[str, Any]] = field(default_factory=list)
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "success": self.success,
            "worktree_ids": self.worktree_ids,
            "merged_branch": self.merged_branch,
            "conflicts": self.conflicts,
            "error": self.error,
        }


class ParallelExecutor:
    """Executes multiple agents in parallel using isolated worktrees."""

    def __init__(self, config: Optional[ParallelConfig] = None):
        """Initialize the parallel executor."""
        self.config = config or ParallelConfig()
        self._distributions: Dict[str, TaskDistribution] = {}
        self._lock = threading.RLock()
        self._cancel_event = threading.Event()
        self._stats = {
            "tasks_executed": 0,
            "tasks_succeeded": 0,
            "tasks_failed": 0,
            "merges_completed": 0,
            "conflicts_detected": 0,
        }

    def distribute_task(
        self,
        task_id: str,
        agent_id: str,
        worktree_id: str,
    ) -> TaskDistribution:
        """Distribute a task to an agent worktree."""
        distribution = TaskDistribution(
            task_id=task_id,
            agent_id=agent_id,
            worktree_id=worktree_id,
        )

        with self._lock:
            self._distributions[task_id] = distribution

        logger.debug(f"Distributed task {task_id} to agent {agent_id}")
        return distribution

    async def execute_task(
        self,
        distribution: TaskDistribution,
        task_func: Callable[..., Awaitable[Any]],
    ) -> TaskDistribution:
        """Execute a single task.

        Args:
            distribution: Task distribution info
            task_func: Async function to execute

        Returns:
            Updated distribution with result
        """
        distribution.status = TaskStatus.RUNNING
        distribution.start_time = time.time()

        try:
            result = await asyncio.wait_for(
                task_func(),
                timeout=self.config.timeout_per_task,
            )

            distribution.status = TaskStatus.COMPLETED
            distribution.result = result
            distribution.end_time = time.time()

            with self._lock:
                self._stats["tasks_executed"] += 1
                self._stats["tasks_succeeded"] += 1

        except asyncio.TimeoutError:
            distribution.status = TaskStatus.FAILED
            distribution.error = "Task timed out"
            distribution.end_time = time.time()

            with self._lock:
                self._stats["tasks_failed"] += 1

        except Exception as e:
            distribution.status = TaskStatus.FAILED
            distribution.error = str(e)
            distribution.end_time = time.time()

            with self._lock:
                self._stats["tasks_failed"] += 1

        return distribution

    async def execute_parallel(
        self,
        tasks: List[Dict[str, Any]],
        task_func: Callable[..., Awaitable[Any]],
    ) -> List[TaskDistribution]:
        """Execute multiple tasks in parallel.

        Args:
            tasks: List of task dicts with task_id, agent_id, worktree_id
            task_func: Async function to execute for each task

        Returns:
            List of distributions with results
        """
        # Create distributions
        distributions = []
        for task in tasks:
            dist = self.distribute_task(
                task_id=task["task_id"],
                agent_id=task["agent_id"],
                worktree_id=task["worktree_id"],
            )
            distributions.append(dist)

        # Execute in parallel with semaphore
        semaphore = asyncio.Semaphore(self.config.max_parallel)

        async def run_with_semaphore(dist: TaskDistribution) -> TaskDistribution:
            async with semaphore:
                if self._cancel_event.is_set():
                    dist.status = TaskStatus.FAILED
                    dist.error = "Cancelled"
                    return dist
                return await self.execute_task(dist, task_func)

        # Run all tasks
        coroutines = [run_with_semaphore(d) for d in distributions]
        results = await asyncio.gather(*coroutines, return_exceptions=True)

        # Process results
        final_distributions = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                distributions[i].status = TaskStatus.FAILED
                distributions[i].error = str(result)
            final_distributions.append(distributions[i])

        return final_distributions

    async def execute_with_retry(
        self,
        tasks: List[Dict[str, Any]],
        task_func: Callable[..., Awaitable[Any]],
    ) -> List[TaskDistribution]:
        """Execute tasks with retry on failure.

        Args:
            tasks: List of task dicts
            task_func: Async function to execute

        Returns:
            List of distributions with results
        """
        results = await self.execute_parallel(tasks, task_func)

        # Retry failed tasks
        if self.config.retry_failed:
            for retry_count in range(self.config.max_retries):
                failed = [r for r in results if r.status == TaskStatus.FAILED]
                if not failed:
                    break

                logger.info(f"Retrying {len(failed)} failed tasks (attempt {retry_count + 1})")

                retry_tasks = [
                    {"task_id": r.task_id, "agent_id": r.agent_id, "worktree_id": r.worktree_id}
                    for r in failed
                ]

                retry_results = await self.execute_parallel(retry_tasks, task_func)

                # Update original results
                for retry in retry_results:
                    for i, original in enumerate(results):
                        if original.task_id == retry.task_id:
                            results[i] = retry
                            results[i].retry_count = retry_count + 1
                            break

        return results

    def merge_results(
        self,
        distributions: List[TaskDistribution],
        target_branch: str = "main",
    ) -> MergeResult:
        """Merge completed worktrees to target branch.

        This is a simplified merge - actual git operations would
        be handled by WorktreeManager.

        Args:
            distributions: List of task distributions
            target_branch: Branch to merge into

        Returns:
            MergeResult with status
        """
        import subprocess

        completed_ids = [d.worktree_id for d in distributions if d.status == TaskStatus.COMPLETED]

        if not completed_ids:
            return MergeResult(
                success=False,
                worktree_ids=[],
                error="No completed tasks to merge",
            )

        conflicts = []
        successful_merges = []

        for worktree_id in completed_ids:
            try:
                # Simulate merge operation
                # In real implementation, this would use git commands
                successful_merges.append(worktree_id)

            except Exception as e:
                conflicts.append(
                    {
                        "worktree_id": worktree_id,
                        "error": str(e),
                    }
                )

        with self._lock:
            self._stats["merges_completed"] += len(successful_merges)
            self._stats["conflicts_detected"] += len(conflicts)

        # Update distributions
        for dist in distributions:
            if dist.worktree_id in successful_merges:
                dist.status = TaskStatus.MERGED
            elif dist.worktree_id in [c["worktree_id"] for c in conflicts]:
                dist.status = TaskStatus.CONFLICT

        return MergeResult(
            success=len(conflicts) == 0,
            worktree_ids=completed_ids,
            merged_branch=target_branch if successful_merges else None,
            conflicts=conflicts,
        )

    def cancel(self) -> None:
        """Cancel all running tasks."""
        self._cancel_event.set()
        logger.info("Cancellation requested for all tasks")

    def get_distribution(self, task_id: str) -> Optional[TaskDistribution]:
        """Get distribution for a task."""
        with self._lock:
            return self._distributions.get(task_id)

    def get_all_distributions(self) -> List[TaskDistribution]:
        """Get all distributions."""
        with self._lock:
            return list(self._distributions.values())

    def get_stats(self) -> Dict[str, Any]:
        """Get executor statistics."""
        with self._lock:
            return {
                **self._stats,
                "total_distributions": len(self._distributions),
                "active_tasks": sum(
                    1 for d in self._distributions.values() if d.status == TaskStatus.RUNNING
                ),
            }
