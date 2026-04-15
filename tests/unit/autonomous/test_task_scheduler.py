"""Unit tests for Task Scheduler."""

import pytest
import asyncio
import time
from unittest.mock import AsyncMock, MagicMock

from nexus.autonomous.task_scheduler import (
    TaskScheduler,
    ScheduledTask,
    TaskStatus,
    ScheduleType,
    CronParser,
)


class TestTaskScheduler:
    """Tests for TaskScheduler."""

    def test_init(self):
        """Test initialization."""
        scheduler = TaskScheduler()
        assert scheduler._tasks == {}
        assert scheduler._running is False

    def test_schedule_interval(self):
        """Test scheduling interval task."""
        scheduler = TaskScheduler()
        task = scheduler.schedule_interval(
            name="cleanup",
            interval_seconds=60.0,
            action=lambda: "done",
            start_delay=5.0,
        )

        assert task.name == "cleanup"
        assert task.schedule_type == ScheduleType.INTERVAL
        assert task.interval_seconds == 60.0
        assert task.next_run is not None
        assert task.status == TaskStatus.PENDING
        assert len(scheduler._tasks) == 1

    def test_schedule_cron(self):
        """Test scheduling cron task."""
        scheduler = TaskScheduler()
        task = scheduler.schedule_cron(
            name="daily_report",
            cron_expression="0 9 * * *",
            action=lambda: "report",
        )

        assert task.name == "daily_report"
        assert task.schedule_type == ScheduleType.CRON
        assert task.cron_expression == "0 9 * * *"
        assert task.next_run is not None

    def test_schedule_once(self):
        """Test scheduling one-time task."""
        scheduler = TaskScheduler()
        task = scheduler.schedule_once(
            name="delayed_task",
            delay_seconds=10.0,
            action=lambda: "done",
        )

        assert task.name == "delayed_task"
        assert task.schedule_type == ScheduleType.ONCE
        assert task.next_run is not None

    def test_cancel_task(self):
        """Test cancelling a task."""
        scheduler = TaskScheduler()
        task = scheduler.schedule_interval("test", 60.0, lambda: None)

        result = scheduler.cancel(task.id)
        assert result is True
        assert task.status == TaskStatus.CANCELLED

    def test_cancel_nonexistent(self):
        """Test cancelling nonexistent task."""
        scheduler = TaskScheduler()
        result = scheduler.cancel("nonexistent")
        assert result is False

    def test_pause_task(self):
        """Test pausing a task."""
        scheduler = TaskScheduler()
        task = scheduler.schedule_interval("test", 60.0, lambda: None)

        result = scheduler.pause(task.id)
        assert result is True
        assert task.status == TaskStatus.PAUSED

    def test_resume_task(self):
        """Test resuming a paused task."""
        scheduler = TaskScheduler()
        task = scheduler.schedule_interval("test", 60.0, lambda: None)
        scheduler.pause(task.id)

        result = scheduler.resume(task.id)
        assert result is True
        assert task.status == TaskStatus.PENDING

    def test_resume_non_paused(self):
        """Test resuming a non-paused task."""
        scheduler = TaskScheduler()
        task = scheduler.schedule_interval("test", 60.0, lambda: None)

        result = scheduler.resume(task.id)
        assert result is False

    def test_get_task(self):
        """Test getting a task."""
        scheduler = TaskScheduler()
        task = scheduler.schedule_interval("test", 60.0, lambda: None)

        result = scheduler.get_task(task.id)
        assert result is task

        result = scheduler.get_task("nonexistent")
        assert result is None

    def test_list_tasks(self):
        """Test listing tasks."""
        scheduler = TaskScheduler()
        scheduler.schedule_interval("task1", 60.0, lambda: None)
        scheduler.schedule_interval("task2", 30.0, lambda: None)
        scheduler.schedule_once("task3", 10.0, lambda: None)

        tasks = scheduler.list_tasks()
        assert len(tasks) == 3

        tasks = scheduler.list_tasks(status=TaskStatus.PENDING)
        assert len(tasks) == 3

    def test_get_stats(self):
        """Test getting statistics."""
        scheduler = TaskScheduler()
        scheduler.schedule_interval("task1", 60.0, lambda: None)
        scheduler.schedule_interval("task2", 30.0, lambda: None)

        stats = scheduler.get_stats()

        assert stats["tasks_scheduled"] == 2
        assert stats["total_tasks"] == 2
        assert stats["pending_tasks"] == 2
        assert stats["running_tasks"] == 0

    @pytest.mark.asyncio
    async def test_start_stop(self):
        """Test starting and stopping scheduler."""
        scheduler = TaskScheduler()

        await scheduler.start()
        assert scheduler._running is True
        assert scheduler._task is not None

        await scheduler.stop()
        assert scheduler._running is False

    @pytest.mark.asyncio
    async def test_execute_interval_task(self):
        """Test executing an interval task."""
        scheduler = TaskScheduler()

        call_count = 0

        def action():
            nonlocal call_count
            call_count += 1
            return call_count

        task = scheduler.schedule_interval("test", 0.05, action, start_delay=0)

        await scheduler.start()
        await asyncio.sleep(0.2)
        await scheduler.stop()

        assert call_count >= 1
        assert task.run_count >= 1

    @pytest.mark.asyncio
    async def test_execute_once_task(self):
        """Test executing a one-time task."""
        scheduler = TaskScheduler()

        executed = False

        def action():
            nonlocal executed
            executed = True
            return "done"

        task = scheduler.schedule_once("test", 0.0, action)
        task.next_run = time.time() - 0.1

        await scheduler._check_tasks()
        await asyncio.sleep(0.05)

        assert executed is True

    @pytest.mark.asyncio
    async def test_task_retry_on_failure(self):
        """Test task retry on failure."""
        scheduler = TaskScheduler()

        call_count = 0

        def failing_action():
            nonlocal call_count
            call_count += 1
            raise ValueError("Test error")

        task = scheduler.schedule_interval(
            "test", 0.05, failing_action, max_retries=2, start_delay=0
        )

        await scheduler.start()
        await asyncio.sleep(0.2)
        await scheduler.stop()

        assert call_count >= 1
        assert task.retry_count >= 1

    def test_callbacks(self):
        """Test callback registration."""
        scheduler = TaskScheduler()

        start_cb = MagicMock()
        complete_cb = MagicMock()
        fail_cb = MagicMock()

        scheduler.on_task_start(start_cb)
        scheduler.on_task_complete(complete_cb)
        scheduler.on_task_fail(fail_cb)

        assert start_cb in scheduler._on_task_start
        assert complete_cb in scheduler._on_task_complete
        assert fail_cb in scheduler._on_task_fail

    def test_save_state(self):
        """Test saving scheduler state."""
        scheduler = TaskScheduler()
        scheduler.schedule_interval("task1", 60.0, lambda: None)
        scheduler.schedule_cron("task2", "0 * * * *", lambda: None)

        state = scheduler.save_state()

        assert len(state["tasks"]) == 2
        assert state["tasks"][0]["name"] in ["task1", "task2"]

    def test_restore_state(self):
        """Test restoring scheduler state."""
        scheduler = TaskScheduler()

        state = {
            "tasks": [
                {
                    "id": "task_1",
                    "name": "restored_interval",
                    "schedule_type": "interval",
                    "interval_seconds": 30.0,
                    "status": "pending",
                    "metadata": {},
                },
                {
                    "id": "task_2",
                    "name": "restored_cron",
                    "schedule_type": "cron",
                    "cron_expression": "0 * * * *",
                    "status": "pending",
                    "metadata": {},
                },
            ]
        }

        scheduler.restore_state(state)

        assert len(scheduler._tasks) == 2


class TestCronParser:
    """Tests for CronParser."""

    def test_parse_every_minute(self):
        """Test parsing every minute expression."""
        now = time.time()
        next_run = CronParser.parse("* * * * *", now)

        assert next_run is not None
        assert next_run > now

    def test_parse_specific_hour(self):
        """Test parsing specific hour expression."""
        now = time.time()
        next_run = CronParser.parse("0 9 * * *", now)

        assert next_run is not None

    def test_parse_invalid_expression(self):
        """Test parsing invalid expression."""
        next_run = CronParser.parse("invalid", time.time())
        assert next_run is None

    def test_parse_with_step(self):
        """Test parsing step expression."""
        now = time.time()
        next_run = CronParser.parse("*/5 * * * *", now)

        assert next_run is not None

    def test_parse_with_range(self):
        """Test parsing range expression."""
        now = time.time()
        next_run = CronParser.parse("0 9-17 * * *", now)

        assert next_run is not None

    def test_match_field_wildcard(self):
        """Test wildcard matching."""
        assert CronParser._match_field("*", 5, 0, 59) is True

    def test_match_field_exact(self):
        """Test exact value matching."""
        assert CronParser._match_field("5", 5, 0, 59) is True
        assert CronParser._match_field("5", 6, 0, 59) is False

    def test_match_field_step(self):
        """Test step matching."""
        assert CronParser._match_field("*/5", 5, 0, 59) is True
        assert CronParser._match_field("*/5", 10, 0, 59) is True
        assert CronParser._match_field("*/5", 3, 0, 59) is False

    def test_match_field_range(self):
        """Test range matching."""
        assert CronParser._match_field("1-5", 3, 0, 59) is True
        assert CronParser._match_field("1-5", 6, 0, 59) is False

    def test_match_field_list(self):
        """Test list matching."""
        assert CronParser._match_field("1,3,5", 3, 0, 59) is True
        assert CronParser._match_field("1,3,5", 2, 0, 59) is False


class TestScheduledTask:
    """Tests for ScheduledTask dataclass."""

    def test_defaults(self):
        """Test default values."""
        task = ScheduledTask(
            id="test_id",
            name="test",
            schedule_type=ScheduleType.INTERVAL,
            action=lambda: None,
        )

        assert task.id == "test_id"
        assert task.name == "test"
        assert task.status == TaskStatus.PENDING
        assert task.max_retries == 3
        assert task.retry_count == 0
        assert task.run_count == 0

    def test_with_metadata(self):
        """Test task with metadata."""
        task = ScheduledTask(
            id="test_id",
            name="test",
            schedule_type=ScheduleType.CRON,
            action=lambda: None,
            cron_expression="* * * * *",
            metadata={"key": "value"},
        )

        assert task.cron_expression == "* * * * *"
        assert task.metadata["key"] == "value"


class TestTaskStatus:
    """Tests for TaskStatus enum."""

    def test_values(self):
        """Test enum values."""
        assert TaskStatus.PENDING.value == "pending"
        assert TaskStatus.RUNNING.value == "running"
        assert TaskStatus.COMPLETED.value == "completed"
        assert TaskStatus.FAILED.value == "failed"
        assert TaskStatus.CANCELLED.value == "cancelled"
        assert TaskStatus.PAUSED.value == "paused"


class TestScheduleType:
    """Tests for ScheduleType enum."""

    def test_values(self):
        """Test enum values."""
        assert ScheduleType.CRON.value == "cron"
        assert ScheduleType.INTERVAL.value == "interval"
        assert ScheduleType.ONCE.value == "once"
        assert ScheduleType.DELAYED.value == "delayed"
