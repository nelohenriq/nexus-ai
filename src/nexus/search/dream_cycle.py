"""Dream Cycle - Nightly maintenance for memory consolidation and knowledge compaction.

This module implements a dream cycle pattern for:
- Nightly maintenance tasks
- Memory consolidation (short-term to long-term)
- Knowledge graph compaction
- Background scheduling
"""

import time
import threading
import logging
from typing import Dict, List, Optional, Any, Callable, Set
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime, timedelta
from collections import defaultdict

logger = logging.getLogger(__name__)


class DreamPhase(Enum):
    """Phase of the dream cycle."""

    IDLE = "idle"  # Not running
    PREPARING = "preparing"  # Preparing for dream cycle
    CONSOLIDATING = "consolidating"  # Consolidating memories
    COMPACTING = "compacting"  # Compacting knowledge graph
    OPTIMIZING = "optimizing"  # Optimizing indices
    CLEANUP = "cleanup"  # Cleanup phase
    COMPLETED = "completed"  # Dream cycle completed


class DreamTaskType(Enum):
    """Type of dream task."""

    MEMORY_CONSOLIDATION = "memory_consolidation"
    KNOWLEDGE_COMPACTION = "knowledge_compaction"
    INDEX_OPTIMIZATION = "index_optimization"
    CACHE_CLEANUP = "cache_cleanup"
    STATISTICS_UPDATE = "statistics_update"
    BACKUP = "backup"
    CUSTOM = "custom"


@dataclass(slots=True)
class DreamTask:
    """A task to execute during dream cycle."""

    id: str
    task_type: DreamTaskType
    priority: int = 5  # 1-10, higher = more important
    description: str = ""
    func: Optional[Callable[[], Dict[str, Any]]] = None
    status: str = "pending"  # pending, running, completed, failed
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    started_at: Optional[float] = None
    completed_at: Optional[float] = None
    created_at: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "task_type": self.task_type.value,
            "priority": self.priority,
            "description": self.description,
            "status": self.status,
            "result": self.result,
            "error": self.error,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "created_at": self.created_at,
        }


@dataclass(slots=True)
class DreamStats:
    """Statistics for dream cycle."""

    total_cycles: int = 0
    total_tasks_run: int = 0
    successful_tasks: int = 0
    failed_tasks: int = 0
    total_duration: float = 0.0
    last_cycle_time: Optional[float] = None
    memory_consolidated: int = 0
    knowledge_compacted: int = 0
    items_cleaned: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "total_cycles": self.total_cycles,
            "total_tasks_run": self.total_tasks_run,
            "successful_tasks": self.successful_tasks,
            "failed_tasks": self.failed_tasks,
            "total_duration": self.total_duration,
            "last_cycle_time": self.last_cycle_time,
            "memory_consolidated": self.memory_consolidated,
            "knowledge_compacted": self.knowledge_compacted,
            "items_cleaned": self.items_cleaned,
        }


@dataclass
class DreamCycle:
    """Dream cycle for maintenance operations.

    Features:
    - Nightly maintenance scheduling
    - Memory consolidation
    - Knowledge graph compaction
    - Background execution
    - Task priority handling
    """

    # Configuration
    default_interval: float = 86400.0  # 24 hours in seconds
    min_interval: float = 3600.0  # Minimum 1 hour between cycles
    task_timeout: float = 300.0  # 5 minute timeout per task
    enable_auto_schedule: bool = False
    max_concurrent_tasks: int = 3

    # Internal state
    _lock: threading.RLock = field(default_factory=threading.RLock)
    _phase: DreamPhase = DreamPhase.IDLE
    _tasks: Dict[str, DreamTask] = field(default_factory=dict)
    _task_handlers: Dict[DreamTaskType, Callable] = field(default_factory=dict)
    _pre_cycle_hooks: List[Callable] = field(default_factory=list)
    _post_cycle_hooks: List[Callable] = field(default_factory=list)
    _scheduled_time: Optional[float] = None
    _last_cycle_start: Optional[float] = None
    _running: bool = False
    _thread: Optional[threading.Thread] = None
    _stats: DreamStats = field(default_factory=DreamStats)

    def register_task_handler(
        self,
        task_type: DreamTaskType,
        handler: Callable[[], Dict[str, Any]],
    ) -> None:
        """Register a handler for a task type.

        Args:
            task_type: Type of task
            handler: Function to execute for this task type
        """
        with self._lock:
            self._task_handlers[task_type] = handler
            logger.debug(f"Registered handler for {task_type.value}")

    def register_pre_cycle_hook(self, hook: Callable[[], None]) -> None:
        """Register a hook to run before dream cycle.

        Args:
            hook: Function to call before cycle starts
        """
        with self._lock:
            self._pre_cycle_hooks.append(hook)

    def register_post_cycle_hook(self, hook: Callable[[Dict], None]) -> None:
        """Register a hook to run after dream cycle.

        Args:
            hook: Function to call after cycle completes (receives results)
        """
        with self._lock:
            self._post_cycle_hooks.append(hook)

    def add_task(
        self,
        task_type: DreamTaskType,
        priority: int = 5,
        description: str = "",
        task_id: Optional[str] = None,
        custom_func: Optional[Callable[[], Dict[str, Any]]] = None,
    ) -> DreamTask:
        """Add a task to the dream cycle queue.

        Args:
            task_type: Type of task
            priority: Task priority (1-10, higher = more important)
            description: Task description
            task_id: Optional task ID
            custom_func: Optional custom function for CUSTOM task type

        Returns:
            Created task
        """
        with self._lock:
            task_id = task_id or f"{task_type.value}_{time.time()}"

            task = DreamTask(
                id=task_id,
                task_type=task_type,
                priority=priority,
                description=description,
                func=custom_func,
            )

            self._tasks[task_id] = task
            logger.debug(f"Added dream task: {task_id}")

            return task

    def remove_task(self, task_id: str) -> bool:
        """Remove a task from the queue.

        Args:
            task_id: Task ID to remove

        Returns:
            True if task was removed
        """
        with self._lock:
            if task_id in self._tasks:
                del self._tasks[task_id]
                return True
            return False

    def clear_tasks(self) -> int:
        """Clear all pending tasks.

        Returns:
            Number of tasks cleared
        """
        with self._lock:
            count = len(self._tasks)
            self._tasks.clear()
            return count

    def _execute_task(self, task: DreamTask) -> Dict[str, Any]:
        """Execute a single task.

        Args:
            task: Task to execute

        Returns:
            Task result
        """
        task.status = "running"
        task.started_at = time.time()

        try:
            # Use custom function or registered handler
            if task.func:
                result = task.func()
            elif task.task_type in self._task_handlers:
                result = self._task_handlers[task.task_type]()
            else:
                # Default handlers for built-in task types
                result = self._default_task_handler(task.task_type)

            task.result = result
            task.status = "completed"
            task.completed_at = time.time()

            logger.debug(f"Task {task.id} completed: {result}")

        except Exception as e:
            task.error = str(e)
            task.status = "failed"
            task.completed_at = time.time()
            logger.error(f"Task {task.id} failed: {e}")
            result = {"success": False, "error": str(e)}

        return result

    def _default_task_handler(self, task_type: DreamTaskType) -> Dict[str, Any]:
        """Default handler for built-in task types.

        Args:
            task_type: Type of task

        Returns:
            Task result
        """
        if task_type == DreamTaskType.MEMORY_CONSOLIDATION:
            # Placeholder for memory consolidation
            return {
                "success": True,
                "items_consolidated": 0,
                "message": "Memory consolidation placeholder",
            }

        elif task_type == DreamTaskType.KNOWLEDGE_COMPACTION:
            # Placeholder for knowledge compaction
            return {
                "success": True,
                "nodes_compacted": 0,
                "edges_compacted": 0,
                "message": "Knowledge compaction placeholder",
            }

        elif task_type == DreamTaskType.INDEX_OPTIMIZATION:
            # Placeholder for index optimization
            return {
                "success": True,
                "indices_optimized": 0,
                "message": "Index optimization placeholder",
            }

        elif task_type == DreamTaskType.CACHE_CLEANUP:
            # Placeholder for cache cleanup
            return {
                "success": True,
                "items_removed": 0,
                "message": "Cache cleanup placeholder",
            }

        elif task_type == DreamTaskType.STATISTICS_UPDATE:
            return {
                "success": True,
                "statistics_updated": True,
                "message": "Statistics updated",
            }

        elif task_type == DreamTaskType.BACKUP:
            return {
                "success": True,
                "backup_path": "",
                "message": "Backup placeholder",
            }

        return {"success": False, "error": f"Unknown task type: {task_type}"}

    def _run_cycle(self) -> Dict[str, Any]:
        """Run a complete dream cycle.

        Returns:
            Cycle results
        """
        cycle_start = time.time()
        self._phase = DreamPhase.PREPARING

        # Run pre-cycle hooks
        for hook in self._pre_cycle_hooks:
            try:
                hook()
            except Exception as e:
                logger.warning(f"Pre-cycle hook failed: {e}")

        # Get sorted tasks by priority
        with self._lock:
            sorted_tasks = sorted(
                [t for t in self._tasks.values() if t.status == "pending"],
                key=lambda t: -t.priority,
            )

        results = {
            "tasks_run": 0,
            "tasks_succeeded": 0,
            "tasks_failed": 0,
            "task_results": [],
        }

        # Execute memory consolidation
        self._phase = DreamPhase.CONSOLIDATING
        for task in [t for t in sorted_tasks if t.task_type == DreamTaskType.MEMORY_CONSOLIDATION]:
            task_result = self._execute_task(task)
            results["task_results"].append(task_result)
            results["tasks_run"] += 1
            if task.status == "completed":
                results["tasks_succeeded"] += 1
                self._stats.memory_consolidated += task_result.get("items_consolidated", 0)
            else:
                results["tasks_failed"] += 1

        # Execute knowledge compaction
        self._phase = DreamPhase.COMPACTING
        for task in [t for t in sorted_tasks if t.task_type == DreamTaskType.KNOWLEDGE_COMPACTION]:
            task_result = self._execute_task(task)
            results["task_results"].append(task_result)
            results["tasks_run"] += 1
            if task.status == "completed":
                results["tasks_succeeded"] += 1
                self._stats.knowledge_compacted += task_result.get("nodes_compacted", 0)
            else:
                results["tasks_failed"] += 1

        # Execute optimization
        self._phase = DreamPhase.OPTIMIZING
        for task in [t for t in sorted_tasks if t.task_type == DreamTaskType.INDEX_OPTIMIZATION]:
            task_result = self._execute_task(task)
            results["task_results"].append(task_result)
            results["tasks_run"] += 1
            if task.status == "completed":
                results["tasks_succeeded"] += 1
            else:
                results["tasks_failed"] += 1

        # Execute cleanup
        self._phase = DreamPhase.CLEANUP
        for task in [
            t
            for t in sorted_tasks
            if t.task_type
            in (
                DreamTaskType.CACHE_CLEANUP,
                DreamTaskType.STATISTICS_UPDATE,
            )
        ]:
            task_result = self._execute_task(task)
            results["task_results"].append(task_result)
            results["tasks_run"] += 1
            if task.status == "completed":
                results["tasks_succeeded"] += 1
                self._stats.items_cleaned += task_result.get("items_removed", 0)
            else:
                results["tasks_failed"] += 1

        # Execute custom tasks
        for task in [t for t in sorted_tasks if t.task_type == DreamTaskType.CUSTOM]:
            task_result = self._execute_task(task)
            results["task_results"].append(task_result)
            results["tasks_run"] += 1
            if task.status == "completed":
                results["tasks_succeeded"] += 1
            else:
                results["tasks_failed"] += 1

        # Update statistics
        cycle_duration = time.time() - cycle_start
        with self._lock:
            self._stats.total_cycles += 1
            self._stats.total_tasks_run += results["tasks_run"]
            self._stats.successful_tasks += results["tasks_succeeded"]
            self._stats.failed_tasks += results["tasks_failed"]
            self._stats.total_duration += cycle_duration
            self._stats.last_cycle_time = time.time()

        self._phase = DreamPhase.COMPLETED

        # Run post-cycle hooks
        for hook in self._post_cycle_hooks:
            try:
                hook(results)
            except Exception as e:
                logger.warning(f"Post-cycle hook failed: {e}")

        results["duration"] = cycle_duration
        results["phase"] = self._phase.value

        logger.info(f"Dream cycle completed in {cycle_duration:.2f}s")

        return results

    def run_now(self) -> Dict[str, Any]:
        """Run dream cycle immediately.

        Returns:
            Cycle results
        """
        with self._lock:
            if self._phase != DreamPhase.IDLE:
                return {"error": "Dream cycle already running", "phase": self._phase.value}

            self._phase = DreamPhase.PREPARING

        return self._run_cycle()

    def run_async(self) -> threading.Thread:
        """Run dream cycle in background thread.

        Returns:
            Thread running the cycle
        """

        def _run_background():
            self._run_cycle()
            with self._lock:
                self._phase = DreamPhase.IDLE
                self._running = False

        with self._lock:
            if self._running:
                raise RuntimeError("Dream cycle already running")

            self._running = True
            self._thread = threading.Thread(target=_run_background, daemon=True)
            self._thread.start()

            return self._thread

    def schedule(self, interval: Optional[float] = None) -> None:
        """Schedule next dream cycle.

        Args:
            interval: Optional interval in seconds (uses default if not provided)
        """
        interval = interval or self.default_interval
        interval = max(interval, self.min_interval)

        with self._lock:
            self._scheduled_time = time.time() + interval

        logger.debug(f"Scheduled dream cycle in {interval}s")

    def cancel_schedule(self) -> bool:
        """Cancel scheduled dream cycle.

        Returns:
            True if schedule was cancelled
        """
        with self._lock:
            if self._scheduled_time is not None:
                self._scheduled_time = None
                return True
            return False

    def get_phase(self) -> DreamPhase:
        """Get current phase.

        Returns:
            Current dream phase
        """
        with self._lock:
            return self._phase

    def get_pending_tasks(self) -> List[DreamTask]:
        """Get pending tasks.

        Returns:
            List of pending tasks
        """
        with self._lock:
            return [t for t in self._tasks.values() if t.status == "pending"]

    def get_task(self, task_id: str) -> Optional[DreamTask]:
        """Get a task by ID.

        Args:
            task_id: Task ID

        Returns:
            Task or None
        """
        with self._lock:
            return self._tasks.get(task_id)

    def get_stats(self) -> Dict[str, Any]:
        """Get dream cycle statistics.

        Returns:
            Dictionary with stats
        """
        with self._lock:
            return {
                **self._stats.to_dict(),
                "phase": self._phase.value,
                "pending_tasks": len([t for t in self._tasks.values() if t.status == "pending"]),
                "scheduled_time": self._scheduled_time,
                "is_running": self._running,
            }

    def reset_stats(self) -> None:
        """Reset statistics."""
        with self._lock:
            self._stats = DreamStats()

    def add_default_tasks(self) -> List[DreamTask]:
        """Add default dream cycle tasks.

        Returns:
            List of added tasks
        """
        tasks = [
            self.add_task(
                DreamTaskType.MEMORY_CONSOLIDATION,
                priority=10,
                description="Consolidate short-term memories to long-term storage",
            ),
            self.add_task(
                DreamTaskType.KNOWLEDGE_COMPACTION,
                priority=9,
                description="Compact knowledge graph nodes and edges",
            ),
            self.add_task(
                DreamTaskType.INDEX_OPTIMIZATION,
                priority=8,
                description="Optimize search indices",
            ),
            self.add_task(
                DreamTaskType.CACHE_CLEANUP,
                priority=7,
                description="Clean up expired cache entries",
            ),
            self.add_task(
                DreamTaskType.STATISTICS_UPDATE,
                priority=6,
                description="Update system statistics",
            ),
        ]

        return tasks

    def is_idle(self) -> bool:
        """Check if dream cycle is idle.

        Returns:
            True if idle
        """
        with self._lock:
            return self._phase == DreamPhase.IDLE

    def wait_for_completion(self, timeout: Optional[float] = None) -> bool:
        """Wait for current dream cycle to complete.

        Args:
            timeout: Optional timeout in seconds

        Returns:
            True if cycle completed, False if timeout
        """
        start = time.time()

        while True:
            with self._lock:
                if self._phase == DreamPhase.IDLE or self._phase == DreamPhase.COMPLETED:
                    return True

            if timeout and (time.time() - start) > timeout:
                return False

            time.sleep(0.1)
