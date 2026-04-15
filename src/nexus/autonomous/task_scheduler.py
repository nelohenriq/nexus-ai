"""Task Scheduler - Cron and interval scheduling with persistence."""

import asyncio
import threading
import time
import logging
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime
import json

logger = logging.getLogger(__name__)


class ScheduleType(Enum):
    """Type of schedule."""

    CRON = "cron"
    INTERVAL = "interval"
    ONCE = "once"
    DELAYED = "delayed"


class TaskStatus(Enum):
    """Status of a scheduled task."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    PAUSED = "paused"


@dataclass
class ScheduledTask:
    """A scheduled task."""

    id: str
    name: str
    schedule_type: ScheduleType
    action: Callable
    cron_expression: Optional[str] = None
    interval_seconds: Optional[float] = None
    next_run: Optional[float] = None
    last_run: Optional[float] = None
    status: TaskStatus = TaskStatus.PENDING
    max_retries: int = 3
    retry_count: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: float = field(default_factory=time.time)
    run_count: int = 0
    last_result: Any = None
    last_error: Optional[str] = None


class CronParser:
    """Simple cron expression parser."""

    @staticmethod
    def parse(expression: str, now: float) -> Optional[float]:
        """Parse cron expression and get next run time."""
        parts = expression.split()
        if len(parts) != 5:
            return None

        minute, hour, day_month, month, day_week = parts

        dt = datetime.fromtimestamp(now)

        for i in range(366 * 24 * 60):
            dt = datetime.fromtimestamp(dt.timestamp() + 60)

            if not CronParser._match_field(minute, dt.minute, 0, 59):
                continue
            if not CronParser._match_field(hour, dt.hour, 0, 23):
                continue
            if not CronParser._match_field(day_month, dt.day, 1, 31):
                continue
            if not CronParser._match_field(month, dt.month, 1, 12):
                continue
            if not CronParser._match_field(day_week, dt.weekday(), 0, 6):
                continue

            return dt.timestamp()

        return None

    @staticmethod
    def _match_field(expr: str, value: int, min_val: int, max_val: int) -> bool:
        """Check if value matches cron field."""
        if expr == "*":
            return True

        if "/" in expr:
            base, step = expr.split("/")
            step = int(step)
            if base == "*":
                return value % step == 0
            return value >= int(base) and (value - int(base)) % step == 0

        if "-" in expr:
            start, end = expr.split("-")
            return int(start) <= value <= int(end)

        if "," in expr:
            values = [int(v) for v in expr.split(",")]
            return value in values

        return value == int(expr)


class TaskScheduler:
    """Schedule tasks with cron, interval, and delayed execution."""

    def __init__(self):
        self._tasks: Dict[str, ScheduledTask] = {}
        self._lock = threading.RLock()
        self._running = False
        self._task: Optional[asyncio.Task] = None
        self._on_task_start: List[Callable] = []
        self._on_task_complete: List[Callable] = []
        self._on_task_fail: List[Callable] = []
        self._stats = {
            "tasks_scheduled": 0,
            "tasks_executed": 0,
            "tasks_failed": 0,
            "tasks_cancelled": 0,
        }

    def schedule_cron(
        self,
        name: str,
        cron_expression: str,
        action: Callable,
        max_retries: int = 3,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> ScheduledTask:
        """Schedule a task with cron expression."""
        next_run = CronParser.parse(cron_expression, time.time())

        with self._lock:
            task_id = f"task_{int(time.time() * 1000)}_{len(self._tasks)}"
            task = ScheduledTask(
                id=task_id,
                name=name,
                schedule_type=ScheduleType.CRON,
                action=action,
                cron_expression=cron_expression,
                next_run=next_run,
                max_retries=max_retries,
                metadata=metadata or {},
            )
            self._tasks[task_id] = task
            self._stats["tasks_scheduled"] += 1

        logger.info(f"Scheduled cron task: {name} ({cron_expression})")
        return task

    def schedule_interval(
        self,
        name: str,
        interval_seconds: float,
        action: Callable,
        start_delay: float = 0,
        max_retries: int = 3,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> ScheduledTask:
        """Schedule a task to run at intervals."""
        next_run = time.time() + start_delay

        with self._lock:
            task_id = f"task_{int(time.time() * 1000)}_{len(self._tasks)}"
            task = ScheduledTask(
                id=task_id,
                name=name,
                schedule_type=ScheduleType.INTERVAL,
                action=action,
                interval_seconds=interval_seconds,
                next_run=next_run,
                max_retries=max_retries,
                metadata=metadata or {},
            )
            self._tasks[task_id] = task
            self._stats["tasks_scheduled"] += 1

        logger.info(f"Scheduled interval task: {name} (every {interval_seconds}s)")
        return task

    def schedule_once(
        self,
        name: str,
        delay_seconds: float,
        action: Callable,
        max_retries: int = 3,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> ScheduledTask:
        """Schedule a task to run once after delay."""
        next_run = time.time() + delay_seconds

        with self._lock:
            task_id = f"task_{int(time.time() * 1000)}_{len(self._tasks)}"
            task = ScheduledTask(
                id=task_id,
                name=name,
                schedule_type=ScheduleType.ONCE,
                action=action,
                next_run=next_run,
                max_retries=max_retries,
                metadata=metadata or {},
            )
            self._tasks[task_id] = task
            self._stats["tasks_scheduled"] += 1

        logger.info(f"Scheduled one-time task: {name} (in {delay_seconds}s)")
        return task

    def cancel(self, task_id: str) -> bool:
        """Cancel a scheduled task."""
        with self._lock:
            task = self._tasks.get(task_id)
            if not task:
                return False

            task.status = TaskStatus.CANCELLED
            self._stats["tasks_cancelled"] += 1
            logger.info(f"Cancelled task: {task.name}")
            return True

    def pause(self, task_id: str) -> bool:
        """Pause a scheduled task."""
        with self._lock:
            task = self._tasks.get(task_id)
            if not task:
                return False

            task.status = TaskStatus.PAUSED
            logger.info(f"Paused task: {task.name}")
            return True

    def resume(self, task_id: str) -> bool:
        """Resume a paused task."""
        with self._lock:
            task = self._tasks.get(task_id)
            if not task or task.status != TaskStatus.PAUSED:
                return False

            task.status = TaskStatus.PENDING
            task.next_run = time.time()
            logger.info(f"Resumed task: {task.name}")
            return True

    async def start(self) -> None:
        """Start the scheduler."""
        if self._running:
            return

        self._running = True
        self._task = asyncio.create_task(self._scheduler_loop())
        logger.info("Task scheduler started")

    async def stop(self) -> None:
        """Stop the scheduler."""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("Task scheduler stopped")

    async def _scheduler_loop(self) -> None:
        """Main scheduler loop."""
        while self._running:
            await self._check_tasks()
            await asyncio.sleep(1.0)

    async def _check_tasks(self) -> None:
        """Check and execute due tasks."""
        now = time.time()

        with self._lock:
            due_tasks = [
                task
                for task in self._tasks.values()
                if task.status == TaskStatus.PENDING and task.next_run and task.next_run <= now
            ]

        for task in due_tasks:
            asyncio.create_task(self._execute_task(task))

    async def _execute_task(self, task: ScheduledTask) -> None:
        """Execute a scheduled task."""
        with self._lock:
            task.status = TaskStatus.RUNNING

        logger.info(f"Executing task: {task.name}")

        for callback in self._on_task_start:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(task)
                else:
                    callback(task)
            except Exception as e:
                logger.error(f"Task start callback error: {e}")

        try:
            if asyncio.iscoroutinefunction(task.action):
                result = await task.action()
            else:
                loop = asyncio.get_event_loop()
                result = await loop.run_in_executor(None, task.action)

            task.last_result = result
            task.last_run = time.time()
            task.run_count += 1
            task.retry_count = 0
            task.status = TaskStatus.PENDING
            self._stats["tasks_executed"] += 1

            self._schedule_next_run(task)

            for callback in self._on_task_complete:
                try:
                    if asyncio.iscoroutinefunction(callback):
                        await callback(task)
                    else:
                        callback(task)
                except Exception as e:
                    logger.error(f"Task complete callback error: {e}")

        except Exception as e:
            task.last_error = str(e)
            task.retry_count += 1

            if task.retry_count < task.max_retries:
                task.status = TaskStatus.PENDING
                task.next_run = time.time() + (2**task.retry_count)
                logger.warning(
                    f"Task {task.name} failed, retry {task.retry_count}/{task.max_retries}"
                )
            else:
                task.status = TaskStatus.FAILED
                self._stats["tasks_failed"] += 1
                logger.error(f"Task {task.name} failed after {task.retry_count} retries")

            for callback in self._on_task_fail:
                try:
                    if asyncio.iscoroutinefunction(callback):
                        await callback(task)
                    else:
                        callback(task)
                except Exception as e:
                    logger.error(f"Task fail callback error: {e}")

    def _schedule_next_run(self, task: ScheduledTask) -> None:
        """Schedule next run for a task."""
        if task.schedule_type == ScheduleType.CRON and task.cron_expression:
            task.next_run = CronParser.parse(task.cron_expression, time.time())
        elif task.schedule_type == ScheduleType.INTERVAL and task.interval_seconds:
            task.next_run = time.time() + task.interval_seconds
        elif task.schedule_type == ScheduleType.ONCE:
            del self._tasks[task.id]

    def get_task(self, task_id: str) -> Optional[ScheduledTask]:
        """Get a task by ID."""
        with self._lock:
            return self._tasks.get(task_id)

    def list_tasks(
        self,
        status: Optional[TaskStatus] = None,
    ) -> List[Dict[str, Any]]:
        """List all tasks."""
        with self._lock:
            tasks = list(self._tasks.values())

        if status:
            tasks = [t for t in tasks if t.status == status]

        return [
            {
                "id": t.id,
                "name": t.name,
                "schedule_type": t.schedule_type.value,
                "status": t.status.value,
                "next_run": t.next_run,
                "last_run": t.last_run,
                "run_count": t.run_count,
            }
            for t in tasks
        ]

    def get_stats(self) -> Dict[str, Any]:
        """Get scheduler statistics."""
        with self._lock:
            return {
                **self._stats,
                "total_tasks": len(self._tasks),
                "pending_tasks": len(
                    [t for t in self._tasks.values() if t.status == TaskStatus.PENDING]
                ),
                "running_tasks": len(
                    [t for t in self._tasks.values() if t.status == TaskStatus.RUNNING]
                ),
                "failed_tasks": len(
                    [t for t in self._tasks.values() if t.status == TaskStatus.FAILED]
                ),
            }

    def on_task_start(self, callback: Callable) -> None:
        """Add task start callback."""
        self._on_task_start.append(callback)

    def on_task_complete(self, callback: Callable) -> None:
        """Add task complete callback."""
        self._on_task_complete.append(callback)

    def on_task_fail(self, callback: Callable) -> None:
        """Add task fail callback."""
        self._on_task_fail.append(callback)

    def save_state(self) -> Dict[str, Any]:
        """Save scheduler state for persistence."""
        with self._lock:
            return {
                "tasks": [
                    {
                        "id": t.id,
                        "name": t.name,
                        "schedule_type": t.schedule_type.value,
                        "cron_expression": t.cron_expression,
                        "interval_seconds": t.interval_seconds,
                        "status": t.status.value,
                        "metadata": t.metadata,
                    }
                    for t in self._tasks.values()
                    if t.schedule_type != ScheduleType.ONCE
                ]
            }

    def restore_state(self, state: Dict[str, Any]) -> None:
        """Restore scheduler state from persistence."""
        for task_data in state.get("tasks", []):
            if task_data["schedule_type"] == ScheduleType.CRON.value:
                self.schedule_cron(
                    name=task_data["name"],
                    cron_expression=task_data["cron_expression"],
                    action=lambda: None,
                    metadata=task_data.get("metadata"),
                )
            elif task_data["schedule_type"] == ScheduleType.INTERVAL.value:
                self.schedule_interval(
                    name=task_data["name"],
                    interval_seconds=task_data["interval_seconds"],
                    action=lambda: None,
                    metadata=task_data.get("metadata"),
                )
