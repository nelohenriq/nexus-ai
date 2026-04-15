"""Unit tests for Task Queue."""

import pytest
import time

from nexus.orchestration.task_queue import (
    TaskQueue,
    QueuedTask,
    TaskPriority,
    TaskStatus,
)


class TestTaskPriority:
    """Tests for TaskPriority enum."""

    def test_priority_order(self):
        """Test priority ordering."""
        assert TaskPriority.CRITICAL.value < TaskPriority.HIGH.value
        assert TaskPriority.HIGH.value < TaskPriority.NORMAL.value
        assert TaskPriority.NORMAL.value < TaskPriority.LOW.value
        assert TaskPriority.LOW.value < TaskPriority.BACKGROUND.value


class TestTaskStatus:
    """Tests for TaskStatus enum."""

    def test_all_statuses(self):
        """Test all statuses defined."""
        assert TaskStatus.PENDING.value == "pending"
        assert TaskStatus.QUEUED.value == "queued"
        assert TaskStatus.RUNNING.value == "running"
        assert TaskStatus.COMPLETED.value == "completed"
        assert TaskStatus.FAILED.value == "failed"
        assert TaskStatus.CANCELLED.value == "cancelled"
        assert TaskStatus.RETRYING.value == "retrying"


class TestQueuedTask:
    """Tests for QueuedTask."""

    def test_init(self):
        """Test QueuedTask initialization."""
        task = QueuedTask(
            priority=1,
            task_id="task_1",
            name="Test Task",
        )

        assert task.task_id == "task_1"
        assert task.priority == 1
        assert task.status == TaskStatus.PENDING

    def test_to_dict(self):
        """Test QueuedTask to_dict."""
        task = QueuedTask(
            priority=1,
            task_id="task_1",
            name="Test",
            payload={"key": "value"},
        )

        data = task.to_dict()
        assert data["task_id"] == "task_1"
        assert data["priority"] == 1
        assert data["payload"]["key"] == "value"

    def test_wait_time(self):
        """Test wait_time property."""
        task = QueuedTask(
            priority=1,
            task_id="task_1",
            created_at=time.time() - 5,
        )

        assert task.wait_time >= 5

    def test_execution_time(self):
        """Test execution_time property."""
        task = QueuedTask(
            priority=1,
            task_id="task_1",
            started_at=time.time() - 3,
            completed_at=time.time(),
        )

        assert 2.9 <= task.execution_time <= 3.1

    def test_execution_time_not_completed(self):
        """Test execution_time when not completed."""
        task = QueuedTask(
            priority=1,
            task_id="task_1",
        )

        assert task.execution_time is None


class TestTaskQueue:
    """Tests for TaskQueue."""

    def test_init(self):
        """Test TaskQueue initialization."""
        queue = TaskQueue()

        assert queue.max_size == 1000
        assert queue.default_priority == TaskPriority.NORMAL
        assert queue.is_empty()

    def test_enqueue(self):
        """Test enqueueing a task."""
        queue = TaskQueue()

        task = queue.enqueue(
            task_id="task_1",
            name="Test Task",
            payload={"data": "test"},
        )

        assert task.task_id == "task_1"
        assert queue.size() == 1

    def test_enqueue_with_priority(self):
        """Test enqueueing with priority."""
        queue = TaskQueue()

        queue.enqueue("low", priority=TaskPriority.LOW)
        queue.enqueue("high", priority=TaskPriority.HIGH)
        queue.enqueue("critical", priority=TaskPriority.CRITICAL)

        # Dequeue should return in priority order
        task = queue.dequeue()
        assert task.task_id == "critical"

    def test_dequeue(self):
        """Test dequeueing a task."""
        queue = TaskQueue()
        queue.enqueue("task_1")

        task = queue.dequeue(timeout=1.0)
        assert task is not None
        assert task.task_id == "task_1"
        assert task.status == TaskStatus.RUNNING

    def test_dequeue_empty(self):
        """Test dequeueing from empty queue."""
        queue = TaskQueue()

        task = queue.dequeue(timeout=0.1)
        assert task is None

    def test_complete(self):
        """Test completing a task."""
        queue = TaskQueue()
        queue.enqueue("task_1")
        queue.dequeue()

        result = queue.complete("task_1", result={"output": "done"})
        assert result is True

        task = queue.get_task("task_1")
        assert task.status == TaskStatus.COMPLETED
        assert task.result["output"] == "done"

    def test_fail(self):
        """Test failing a task."""
        queue = TaskQueue()
        queue.enqueue("task_1", max_retries=0)
        queue.dequeue()

        result = queue.fail("task_1", error="Test error", retry=False)
        assert result is True

        task = queue.get_task("task_1")
        assert task.status == TaskStatus.FAILED
        assert task.error == "Test error"

    def test_fail_with_retry(self):
        """Test failing a task with retry."""
        queue = TaskQueue()
        queue.enqueue("task_1", max_retries=2)
        queue.dequeue()

        queue.fail("task_1", error="Temporary error", retry=True)

        task = queue.get_task("task_1")
        assert task.status == TaskStatus.RETRYING

    def test_cancel(self):
        """Test cancelling a task."""
        queue = TaskQueue()
        queue.enqueue("task_1")

        result = queue.cancel("task_1")
        assert result is True

        task = queue.get_task("task_1")
        assert task.status == TaskStatus.CANCELLED

    def test_cancel_running_task(self):
        """Test cancelling a running task fails."""
        queue = TaskQueue()
        queue.enqueue("task_1")
        queue.dequeue()

        result = queue.cancel("task_1")
        assert result is False

    def test_get_task(self):
        """Test getting a task."""
        queue = TaskQueue()
        queue.enqueue("task_1")

        task = queue.get_task("task_1")
        assert task is not None
        assert task.task_id == "task_1"

    def test_get_by_status(self):
        """Test getting tasks by status."""
        queue = TaskQueue()
        queue.enqueue("task_1")
        queue.enqueue("task_2")
        queue.dequeue()  # task_1 becomes RUNNING

        running = queue.get_by_status(TaskStatus.RUNNING)
        queued = queue.get_by_status(TaskStatus.QUEUED)

        assert len(running) == 1
        assert running[0].task_id == "task_1"
        assert len(queued) == 1
        assert queued[0].task_id == "task_2"

    def test_register_handler(self):
        """Test registering a task handler."""
        queue = TaskQueue()

        def handler(payload):
            return {"result": "processed"}

        queue.register_handler("test_type", handler)
        assert "test_type" in queue._handlers

    def test_execute(self):
        """Test executing a task."""
        queue = TaskQueue()

        def handler(payload):
            return {"processed": payload["input"]}

        task = queue.enqueue(
            "task_1",
            payload={"task_type": "test", "input": "data"},
            handler=handler,
        )

        result = queue.execute(task)
        assert result["processed"] == "data"

    def test_process_one(self):
        """Test processing one task."""
        queue = TaskQueue()

        def handler(payload):
            return {"output": "done"}

        queue.enqueue("task_1", handler=handler)
        task = queue.process_one()

        assert task is not None
        assert task.status == TaskStatus.COMPLETED

    def test_process_all(self):
        """Test processing all tasks."""
        queue = TaskQueue()

        def handler(payload):
            return {"output": "done"}

        queue.enqueue("task_1", handler=handler)
        queue.enqueue("task_2", handler=handler)

        count = queue.process_all()
        assert count == 2

    def test_process_all_with_limit(self):
        """Test processing with limit."""
        queue = TaskQueue()

        def handler(payload):
            return {"output": "done"}

        queue.enqueue("task_1", handler=handler)
        queue.enqueue("task_2", handler=handler)
        queue.enqueue("task_3", handler=handler)

        count = queue.process_all(max_tasks=2)
        assert count == 2

    def test_clear(self):
        """Test clearing the queue."""
        queue = TaskQueue()
        queue.enqueue("task_1")
        queue.enqueue("task_2")

        count = queue.clear()
        assert count == 2
        assert queue.is_empty()

    def test_size(self):
        """Test getting queue size."""
        queue = TaskQueue()
        queue.enqueue("task_1")
        queue.enqueue("task_2")

        assert queue.size() == 2

    def test_get_stats(self):
        """Test getting statistics."""
        queue = TaskQueue()
        queue.enqueue("task_1")
        queue.dequeue()
        queue.complete("task_1")

        stats = queue.get_stats()
        assert stats["total_queued"] == 1
        assert stats["total_completed"] == 1

    def test_reset_stats(self):
        """Test resetting statistics."""
        queue = TaskQueue()
        queue.enqueue("task_1")
        queue.dequeue()
        queue.complete("task_1")

        queue.reset_stats()

        stats = queue.get_stats()
        assert stats["total_queued"] == 0

    def test_max_size(self):
        """Test max size limit."""
        queue = TaskQueue(max_size=2)

        queue.enqueue("task_1")
        queue.enqueue("task_2")

        with pytest.raises(RuntimeError, match="queue is full"):
            queue.enqueue("task_3")

    def test_thread_safety(self):
        """Test thread safety."""
        import threading

        queue = TaskQueue()
        errors = []

        def enqueue_tasks():
            try:
                for i in range(10):
                    queue.enqueue(f"task_{threading.current_thread().name}_{i}")
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=enqueue_tasks, name=f"t{i}") for i in range(3)]

        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0
        assert queue.size() == 30
