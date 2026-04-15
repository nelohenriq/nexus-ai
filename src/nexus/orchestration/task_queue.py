"""Task Queue - Priority-based task scheduling and lifecycle management.

This module provides:
- Priority queue for tasks
- Task lifecycle management
- Status tracking
- Worker management
"""

import time
import threading
import logging
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from enum import Enum
from queue import PriorityQueue
from collections import defaultdict

logger = logging.getLogger(__name__)


class TaskPriority(Enum):
    """Priority levels for tasks."""

    CRITICAL = 0  # Highest priority
    HIGH = 1
    NORMAL = 2
    LOW = 3
    BACKGROUND = 4  # Lowest priority


class TaskStatus(Enum):
    """Status of a queued task."""

    PENDING = "pending"
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    RETRYING = "retrying"


@dataclass(order=True)
class QueuedTask:
    """A task in the queue."""

    priority: int
    task_id: str = field(compare=False)
    name: str = field(compare=False, default="")
    payload: Dict[str, Any] = field(compare=False, default_factory=dict)
    status: TaskStatus = field(compare=False, default=TaskStatus.PENDING)
    created_at: float = field(compare=False, default_factory=time.time)
    started_at: Optional[float] = field(compare=False, default=None)
    completed_at: Optional[float] = field(compare=False, default=None)
    retries: int = field(compare=False, default=0)
    max_retries: int = field(compare=False, default=3)
    error: Optional[str] = field(compare=False, default=None)
    result: Optional[Dict[str, Any]] = field(compare=False, default=None)
    metadata: Dict[str, Any] = field(compare=False, default_factory=dict)
    handler: Optional[Callable] = field(compare=False, default=None, repr=False)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "task_id": self.task_id,
            "priority": self.priority,
            "name": self.name,
            "payload": self.payload,
            "status": self.status.value,
            "created_at": self.created_at,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "retries": self.retries,
            "max_retries": self.max_retries,
            "error": self.error,
            "result": self.result,
            "metadata": self.metadata,
        }

    @property
    def wait_time(self) -> float:
        """Get time spent waiting."""
        start = self.started_at or time.time()
        return start - self.created_at

    @property
    def execution_time(self) -> Optional[float]:
        """Get execution time if completed."""
        if self.started_at and self.completed_at:
            return self.completed_at - self.started_at
        return None


@dataclass
class TaskQueue:
    """Priority-based task queue.

    Features:
    - Priority ordering
    - Task lifecycle management
    - Status tracking
    - Retry support
    - Thread-safe operations
    """

    max_size: int = 1000
    default_priority: TaskPriority = TaskPriority.NORMAL
    max_retries: int = 3
    retry_delay: float = 1.0

    _lock: threading.RLock = field(default_factory=threading.RLock)
    _queue: PriorityQueue = field(default_factory=PriorityQueue)
    _tasks: Dict[str, QueuedTask] = field(default_factory=dict)
    _handlers: Dict[str, Callable] = field(default_factory=dict)
    _status_index: Dict[TaskStatus, set] = field(default_factory=lambda: defaultdict(set))
    _stats: Dict[str, int] = field(
        default_factory=lambda: {
            "total_queued": 0,
            "total_completed": 0,
            "total_failed": 0,
            "total_cancelled": 0,
            "total_retries": 0,
        }
    )

    def register_handler(
        self,
        task_type: str,
        handler: Callable[[Dict[str, Any]], Dict[str, Any]],
    ) -> None:
        """Register a handler for a task type.

        Args:
            task_type: Type of task
            handler: Function to process the task
        """
        with self._lock:
            self._handlers[task_type] = handler
            logger.debug(f"Registered handler for task type: {task_type}")

    def enqueue(
        self,
        task_id: str,
        name: str = "",
        payload: Optional[Dict[str, Any]] = None,
        priority: Optional[TaskPriority] = None,
        max_retries: Optional[int] = None,
        metadata: Optional[Dict[str, Any]] = None,
        handler: Optional[Callable] = None,
    ) -> QueuedTask:
        """Add a task to the queue.

        Args:
            task_id: Unique task identifier
            name: Task name
            payload: Task payload
            priority: Task priority
            max_retries: Max retry attempts
            metadata: Additional metadata
            handler: Optional custom handler

        Returns:
            Created task
        """
        with self._lock:
            if len(self._tasks) >= self.max_size:
                raise RuntimeError("Task queue is full")

            priority = priority or self.default_priority
            task = QueuedTask(
                priority=priority.value,
                task_id=task_id,
                name=name,
                payload=payload or {},
                max_retries=max_retries or self.max_retries,
                metadata=metadata or {},
                handler=handler,
                status=TaskStatus.QUEUED,
            )

            self._tasks[task_id] = task
            self._status_index[TaskStatus.QUEUED].add(task_id)
            self._queue.put(task)
            self._stats["total_queued"] += 1

            logger.debug(f"Enqueued task: {task_id} (priority={priority.value})")
            return task

    def dequeue(self, timeout: Optional[float] = None) -> Optional[QueuedTask]:
        """Get the next task from the queue.

        Args:
            timeout: Optional timeout in seconds

        Returns:
            Next task or None
        """
        try:
            task = self._queue.get(timeout=timeout)
            with self._lock:
                if task.task_id in self._tasks:
                    self._status_index[TaskStatus.QUEUED].discard(task.task_id)
                    self._status_index[TaskStatus.RUNNING].add(task.task_id)
                    task.status = TaskStatus.RUNNING
                    task.started_at = time.time()
            return task
        except Exception:
            return None

    def complete(
        self,
        task_id: str,
        result: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """Mark a task as completed.

        Args:
            task_id: Task identifier
            result: Optional result data

        Returns:
            True if task was found
        """
        with self._lock:
            if task_id not in self._tasks:
                return False

            task = self._tasks[task_id]
            task.status = TaskStatus.COMPLETED
            task.completed_at = time.time()
            task.result = result

            self._status_index[TaskStatus.RUNNING].discard(task_id)
            self._status_index[TaskStatus.COMPLETED].add(task_id)
            self._stats["total_completed"] += 1

            logger.debug(f"Task completed: {task_id}")
            return True

    def fail(
        self,
        task_id: str,
        error: str,
        retry: bool = True,
    ) -> bool:
        """Mark a task as failed.

        Args:
            task_id: Task identifier
            error: Error message
            retry: Whether to retry

        Returns:
            True if task was found
        """
        with self._lock:
            if task_id not in self._tasks:
                return False

            task = self._tasks[task_id]
            task.error = error

            if retry and task.retries < task.max_retries:
                task.retries += 1
                task.status = TaskStatus.RETRYING
                self._status_index[TaskStatus.RUNNING].discard(task_id)
                self._status_index[TaskStatus.RETRYING].add(task_id)
                self._stats["total_retries"] += 1

                # Re-queue for retry
                new_task = QueuedTask(
                    priority=task.priority,
                    task_id=f"{task_id}_retry_{task.retries}",
                    name=task.name,
                    payload=task.payload,
                    status=TaskStatus.QUEUED,
                    retries=task.retries,
                    max_retries=task.max_retries,
                    handler=task.handler,
                )
                self._tasks[new_task.task_id] = new_task
                self._status_index[TaskStatus.QUEUED].add(new_task.task_id)
                self._queue.put(new_task)

                logger.debug(f"Task retrying: {task_id} (attempt {task.retries})")
            else:
                task.status = TaskStatus.FAILED
                task.completed_at = time.time()
                self._status_index[TaskStatus.RUNNING].discard(task_id)
                self._status_index[TaskStatus.FAILED].add(task_id)
                self._stats["total_failed"] += 1

                logger.warning(f"Task failed: {task_id} - {error}")

            return True

    def cancel(self, task_id: str) -> bool:
        """Cancel a task.

        Args:
            task_id: Task identifier

        Returns:
            True if task was cancelled
        """
        with self._lock:
            if task_id not in self._tasks:
                return False

            task = self._tasks[task_id]
            if task.status in [TaskStatus.RUNNING, TaskStatus.COMPLETED]:
                return False

            task.status = TaskStatus.CANCELLED
            task.completed_at = time.time()

            self._status_index[task.status].discard(task_id)
            self._status_index[TaskStatus.CANCELLED].add(task_id)
            self._stats["total_cancelled"] += 1

            logger.debug(f"Task cancelled: {task_id}")
            return True

    def get_task(self, task_id: str) -> Optional[QueuedTask]:
        """Get a task by ID.

        Args:
            task_id: Task identifier

        Returns:
            Task or None
        """
        with self._lock:
            return self._tasks.get(task_id)

    def get_by_status(self, status: TaskStatus) -> List[QueuedTask]:
        """Get all tasks with a given status.

        Args:
            status: Status to filter by

        Returns:
            List of tasks
        """
        with self._lock:
            task_ids = self._status_index.get(status, set())
            return [self._tasks[tid] for tid in task_ids if tid in self._tasks]

    def get_pending(self) -> List[QueuedTask]:
        """Get all pending tasks.

        Returns:
            List of pending tasks
        """
        return self.get_by_status(TaskStatus.QUEUED)

    def get_running(self) -> List[QueuedTask]:
        """Get all running tasks.

        Returns:
            List of running tasks
        """
        return self.get_by_status(TaskStatus.RUNNING)

    def get_failed(self) -> List[QueuedTask]:
        """Get all failed tasks.

        Returns:
            List of failed tasks
        """
        return self.get_by_status(TaskStatus.FAILED)

    def execute(
        self,
        task: QueuedTask,
        handler: Optional[Callable] = None,
    ) -> Dict[str, Any]:
        """Execute a task.

        Args:
            task: Task to execute
            handler: Optional handler override

        Returns:
            Task result
        """
        task_handler = handler or task.handler

        # Use registered handler by name if no direct handler
        if task_handler is None and "task_type" in task.payload:
            task_handler = self._handlers.get(task.payload["task_type"])

        if task_handler is None:
            raise ValueError(f"No handler for task: {task.task_id}")

        return task_handler(task.payload)

    def process_one(self, timeout: Optional[float] = None) -> Optional[QueuedTask]:
        """Dequeue and process one task.

        Args:
            timeout: Optional timeout

        Returns:
            Processed task or None
        """
        task = self.dequeue(timeout=timeout)
        if task is None:
            return None

        try:
            result = self.execute(task)
            self.complete(task.task_id, result)
        except Exception as e:
            self.fail(task.task_id, str(e))

        return task

    def process_all(self, max_tasks: Optional[int] = None) -> int:
        """Process all pending tasks.

        Args:
            max_tasks: Optional maximum tasks to process

        Returns:
            Number of tasks processed
        """
        count = 0
        while True:
            if max_tasks and count >= max_tasks:
                break

            task = self.dequeue(timeout=0.1)
            if task is None:
                break

            try:
                result = self.execute(task)
                self.complete(task.task_id, result)
            except Exception as e:
                self.fail(task.task_id, str(e))

            count += 1

        return count

    def clear(self) -> int:
        """Clear all tasks from the queue.

        Returns:
            Number of tasks cleared
        """
        with self._lock:
            count = len(self._tasks)
            self._tasks.clear()
            self._status_index.clear()

            # Drain the queue
            while not self._queue.empty():
                try:
                    self._queue.get_nowait()
                except Exception:
                    break

            return count

    def size(self) -> int:
        """Get queue size.

        Returns:
            Number of tasks
        """
        with self._lock:
            return len(self._tasks)

    def is_empty(self) -> bool:
        """Check if queue is empty.

        Returns:
            True if empty
        """
        return self.size() == 0

    def get_stats(self) -> Dict[str, Any]:
        """Get queue statistics.

        Returns:
            Statistics dictionary
        """
        with self._lock:
            return {
                **self._stats,
                "queue_size": len(self._tasks),
                "pending_count": len(self.get_pending()),
                "running_count": len(self.get_running()),
                "failed_count": len(self.get_failed()),
                "max_size": self.max_size,
            }

    def reset_stats(self) -> None:
        """Reset statistics."""
        with self._lock:
            self._stats = {
                "total_queued": 0,
                "total_completed": 0,
                "total_failed": 0,
                "total_cancelled": 0,
                "total_retries": 0,
            }
