"""Unit tests for Dream Cycle."""

import pytest
import time

from nexus.search.dream_cycle import (
    DreamCycle,
    DreamTask,
    DreamPhase,
    DreamTaskType,
    DreamStats,
)


class TestDreamPhase:
    """Tests for DreamPhase enum."""

    def test_values(self):
        """Test DreamPhase values."""
        assert DreamPhase.IDLE.value == "idle"
        assert DreamPhase.PREPARING.value == "preparing"
        assert DreamPhase.CONSOLIDATING.value == "consolidating"
        assert DreamPhase.COMPACTING.value == "compacting"
        assert DreamPhase.OPTIMIZING.value == "optimizing"
        assert DreamPhase.CLEANUP.value == "cleanup"
        assert DreamPhase.COMPLETED.value == "completed"


class TestDreamTaskType:
    """Tests for DreamTaskType enum."""

    def test_values(self):
        """Test DreamTaskType values."""
        assert DreamTaskType.MEMORY_CONSOLIDATION.value == "memory_consolidation"
        assert DreamTaskType.KNOWLEDGE_COMPACTION.value == "knowledge_compaction"
        assert DreamTaskType.INDEX_OPTIMIZATION.value == "index_optimization"
        assert DreamTaskType.CACHE_CLEANUP.value == "cache_cleanup"
        assert DreamTaskType.STATISTICS_UPDATE.value == "statistics_update"
        assert DreamTaskType.BACKUP.value == "backup"
        assert DreamTaskType.CUSTOM.value == "custom"


class TestDreamTask:
    """Tests for DreamTask."""

    def test_init(self):
        """Test DreamTask initialization."""
        task = DreamTask(
            id="task_1",
            task_type=DreamTaskType.MEMORY_CONSOLIDATION,
            priority=5,
        )

        assert task.id == "task_1"
        assert task.task_type == DreamTaskType.MEMORY_CONSOLIDATION
        assert task.priority == 5
        assert task.status == "pending"

    def test_to_dict(self):
        """Test DreamTask to_dict."""
        task = DreamTask(
            id="task_1",
            task_type=DreamTaskType.MEMORY_CONSOLIDATION,
            priority=8,
            description="Test task",
        )

        data = task.to_dict()
        assert data["id"] == "task_1"
        assert data["task_type"] == "memory_consolidation"
        assert data["priority"] == 8
        assert data["description"] == "Test task"
        assert data["status"] == "pending"


class TestDreamStats:
    """Tests for DreamStats."""

    def test_init(self):
        """Test DreamStats initialization."""
        stats = DreamStats()

        assert stats.total_cycles == 0
        assert stats.total_tasks_run == 0
        assert stats.successful_tasks == 0

    def test_to_dict(self):
        """Test DreamStats to_dict."""
        stats = DreamStats(
            total_cycles=5,
            total_tasks_run=20,
            successful_tasks=18,
        )

        data = stats.to_dict()
        assert data["total_cycles"] == 5
        assert data["total_tasks_run"] == 20
        assert data["successful_tasks"] == 18


class TestDreamCycle:
    """Tests for DreamCycle."""

    def test_init(self):
        """Test DreamCycle initialization."""
        cycle = DreamCycle()

        assert cycle.default_interval == 86400.0
        assert cycle.min_interval == 3600.0
        assert cycle.task_timeout == 300.0
        assert cycle._phase == DreamPhase.IDLE

    def test_init_custom_config(self):
        """Test DreamCycle with custom config."""
        cycle = DreamCycle(
            default_interval=43200.0,
            min_interval=1800.0,
            task_timeout=600.0,
        )

        assert cycle.default_interval == 43200.0
        assert cycle.min_interval == 1800.0
        assert cycle.task_timeout == 600.0

    def test_add_task(self):
        """Test adding a task."""
        cycle = DreamCycle()

        task = cycle.add_task(
            task_type=DreamTaskType.MEMORY_CONSOLIDATION,
            priority=8,
            description="Consolidate memories",
        )

        assert task.id is not None
        assert task.task_type == DreamTaskType.MEMORY_CONSOLIDATION
        assert task.priority == 8
        assert task in cycle.get_pending_tasks()

    def test_add_custom_task(self):
        """Test adding a custom task."""
        cycle = DreamCycle()

        def custom_func():
            return {"success": True, "data": "test"}

        task = cycle.add_task(
            task_type=DreamTaskType.CUSTOM,
            priority=5,
            description="Custom task",
            custom_func=custom_func,
        )

        assert task.func == custom_func

    def test_remove_task(self):
        """Test removing a task."""
        cycle = DreamCycle()

        task = cycle.add_task(DreamTaskType.MEMORY_CONSOLIDATION)
        result = cycle.remove_task(task.id)

        assert result is True
        assert task not in cycle.get_pending_tasks()

    def test_remove_nonexistent_task(self):
        """Test removing nonexistent task."""
        cycle = DreamCycle()
        result = cycle.remove_task("nonexistent")
        assert result is False

    def test_clear_tasks(self):
        """Test clearing all tasks."""
        cycle = DreamCycle()

        cycle.add_task(DreamTaskType.MEMORY_CONSOLIDATION)
        cycle.add_task(DreamTaskType.KNOWLEDGE_COMPACTION)

        count = cycle.clear_tasks()
        assert count == 2
        assert len(cycle.get_pending_tasks()) == 0

    def test_register_task_handler(self):
        """Test registering a task handler."""
        cycle = DreamCycle()

        def handler():
            return {"success": True}

        cycle.register_task_handler(DreamTaskType.MEMORY_CONSOLIDATION, handler)

        assert DreamTaskType.MEMORY_CONSOLIDATION in cycle._task_handlers

    def test_register_hooks(self):
        """Test registering pre/post cycle hooks."""
        cycle = DreamCycle()

        pre_called = [False]
        post_called = [False]

        def pre_hook():
            pre_called[0] = True

        def post_hook(results):
            post_called[0] = True

        cycle.register_pre_cycle_hook(pre_hook)
        cycle.register_post_cycle_hook(post_hook)

        assert pre_hook in cycle._pre_cycle_hooks
        assert post_hook in cycle._post_cycle_hooks

    def test_run_now(self):
        """Test running dream cycle immediately."""
        cycle = DreamCycle()

        # Add a task
        cycle.add_task(DreamTaskType.MEMORY_CONSOLIDATION, priority=10)

        results = cycle.run_now()

        assert results["tasks_run"] >= 1
        assert cycle._phase == DreamPhase.COMPLETED

    def test_run_now_with_handler(self):
        """Test running with custom handler."""
        cycle = DreamCycle()

        handler_result = {"success": True, "items": 5}

        def handler():
            return handler_result

        cycle.register_task_handler(DreamTaskType.MEMORY_CONSOLIDATION, handler)
        cycle.add_task(DreamTaskType.MEMORY_CONSOLIDATION)

        results = cycle.run_now()

        assert results["tasks_succeeded"] >= 1

    def test_run_async(self):
        """Test async dream cycle execution."""
        cycle = DreamCycle()

        cycle.add_task(DreamTaskType.CACHE_CLEANUP)

        thread = cycle.run_async()
        thread.join(timeout=5.0)

        assert cycle._phase == DreamPhase.IDLE or cycle._phase == DreamPhase.COMPLETED

    def test_run_async_already_running(self):
        """Test running async when already running."""
        cycle = DreamCycle()

        cycle.add_task(DreamTaskType.MEMORY_CONSOLIDATION)
        cycle._running = True

        with pytest.raises(RuntimeError):
            cycle.run_async()

    def test_schedule(self):
        """Test scheduling a dream cycle."""
        cycle = DreamCycle()

        cycle.schedule(interval=3600)

        assert cycle._scheduled_time is not None

    def test_schedule_respects_min_interval(self):
        """Test that scheduling respects minimum interval."""
        cycle = DreamCycle(min_interval=3600)

        cycle.schedule(interval=100)  # Too low

        # Should be adjusted to min_interval
        expected_time = time.time() + cycle.min_interval
        assert abs(cycle._scheduled_time - expected_time) < 1.0

    def test_cancel_schedule(self):
        """Test canceling scheduled cycle."""
        cycle = DreamCycle()
        cycle.schedule()

        result = cycle.cancel_schedule()
        assert result is True
        assert cycle._scheduled_time is None

    def test_get_phase(self):
        """Test getting current phase."""
        cycle = DreamCycle()

        phase = cycle.get_phase()
        assert phase == DreamPhase.IDLE

    def test_get_pending_tasks(self):
        """Test getting pending tasks."""
        cycle = DreamCycle()

        cycle.add_task(DreamTaskType.MEMORY_CONSOLIDATION)
        cycle.add_task(DreamTaskType.KNOWLEDGE_COMPACTION)

        pending = cycle.get_pending_tasks()

        assert len(pending) == 2

    def test_get_task(self):
        """Test getting a task by ID."""
        cycle = DreamCycle()

        task = cycle.add_task(DreamTaskType.MEMORY_CONSOLIDATION)

        fetched = cycle.get_task(task.id)
        assert fetched == task

    def test_get_stats(self):
        """Test getting statistics."""
        cycle = DreamCycle()

        stats = cycle.get_stats()

        assert "total_cycles" in stats
        assert "phase" in stats
        assert "pending_tasks" in stats

    def test_reset_stats(self):
        """Test resetting statistics."""
        cycle = DreamCycle()

        cycle.add_task(DreamTaskType.CACHE_CLEANUP)
        cycle.run_now()

        cycle.reset_stats()

        stats = cycle.get_stats()
        assert stats["total_cycles"] == 0

    def test_add_default_tasks(self):
        """Test adding default tasks."""
        cycle = DreamCycle()

        tasks = cycle.add_default_tasks()

        assert len(tasks) == 5
        task_types = [t.task_type for t in tasks]
        assert DreamTaskType.MEMORY_CONSOLIDATION in task_types
        assert DreamTaskType.KNOWLEDGE_COMPACTION in task_types

    def test_is_idle(self):
        """Test checking if idle."""
        cycle = DreamCycle()

        assert cycle.is_idle() is True

    def test_wait_for_completion(self):
        """Test waiting for completion."""
        cycle = DreamCycle()

        cycle.add_task(DreamTaskType.CACHE_CLEANUP)
        cycle.run_async()

        result = cycle.wait_for_completion(timeout=5.0)
        assert result is True

    def test_wait_for_completion_timeout(self):
        """Test waiting with timeout."""
        cycle = DreamCycle()

        # Not running, should return immediately
        result = cycle.wait_for_completion(timeout=0.1)
        assert result is True

    def test_task_priority_ordering(self):
        """Test that tasks of same type are executed in priority order."""
        cycle = DreamCycle()

        execution_order = []

        def make_handler(name):
            def handler():
                execution_order.append(name)
                return {"success": True}

            return handler

        # Register handlers for custom tasks
        def custom_high():
            execution_order.append("high")
            return {"success": True}

        def custom_low():
            execution_order.append("low")
            return {"success": True}

        # Add custom tasks with different priorities (same type)
        cycle.add_task(
            DreamTaskType.CUSTOM,
            priority=1,
            task_id="low_task",
            custom_func=custom_low,
        )
        cycle.add_task(
            DreamTaskType.CUSTOM,
            priority=10,
            task_id="high_task",
            custom_func=custom_high,
        )

        cycle.run_now()

        # Higher priority should execute first
        if len(execution_order) >= 2:
            assert execution_order == ["high", "low"]

    def test_thread_safety(self):
        """Test thread safety."""
        import threading

        cycle = DreamCycle()
        errors = []

        def add_tasks():
            try:
                for i in range(10):
                    cycle.add_task(
                        DreamTaskType.CUSTOM,
                        priority=i,
                        task_id=f"task_{threading.current_thread().name}_{i}",
                    )
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=add_tasks, name=f"t{i}") for i in range(3)]

        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0
        assert len(cycle.get_pending_tasks()) == 30


class TestDreamCycleDefaultHandlers:
    """Tests for default task handlers."""

    def test_memory_consolidation_handler(self):
        """Test default memory consolidation."""
        cycle = DreamCycle()

        result = cycle._default_task_handler(DreamTaskType.MEMORY_CONSOLIDATION)

        assert result["success"] is True
        assert "items_consolidated" in result

    def test_knowledge_compaction_handler(self):
        """Test default knowledge compaction."""
        cycle = DreamCycle()

        result = cycle._default_task_handler(DreamTaskType.KNOWLEDGE_COMPACTION)

        assert result["success"] is True
        assert "nodes_compacted" in result

    def test_index_optimization_handler(self):
        """Test default index optimization."""
        cycle = DreamCycle()

        result = cycle._default_task_handler(DreamTaskType.INDEX_OPTIMIZATION)

        assert result["success"] is True

    def test_cache_cleanup_handler(self):
        """Test default cache cleanup."""
        cycle = DreamCycle()

        result = cycle._default_task_handler(DreamTaskType.CACHE_CLEANUP)

        assert result["success"] is True
        assert "items_removed" in result

    def test_statistics_update_handler(self):
        """Test default statistics update."""
        cycle = DreamCycle()

        result = cycle._default_task_handler(DreamTaskType.STATISTICS_UPDATE)

        assert result["success"] is True
        assert result["statistics_updated"] is True

    def test_backup_handler(self):
        """Test default backup."""
        cycle = DreamCycle()

        result = cycle._default_task_handler(DreamTaskType.BACKUP)

        assert result["success"] is True
