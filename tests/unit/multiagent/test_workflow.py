"""Unit tests for Workflow Orchestrator."""

import pytest
import asyncio
from nexus.multiagent.workflow import (
    WorkflowOrchestrator,
    Workflow,
    TaskNode,
    TaskStatus,
    WorkflowStatus,
)


class TestTaskNode:
    """Tests for TaskNode."""

    def test_task_creation(self):
        """Test creating a task."""

        def action():
            return "result"

        task = TaskNode(
            id="task1",
            name="Test Task",
            action=action,
        )

        assert task.id == "task1"
        assert task.status == TaskStatus.PENDING
        assert task.max_retries == 3


class TestWorkflow:
    """Tests for Workflow."""

    def test_workflow_creation(self):
        """Test creating a workflow."""
        workflow = Workflow(id="wf1", name="Test Workflow")

        assert workflow.id == "wf1"
        assert workflow.status == WorkflowStatus.PENDING

    def test_add_task(self):
        """Test adding a task to workflow."""
        workflow = Workflow(id="wf1", name="Test")
        task = TaskNode(id="task1", name="Task", action=lambda: None)

        workflow.add_task(task)
        assert len(workflow.tasks) == 1

    def test_get_ready_tasks(self):
        """Test getting ready tasks."""
        workflow = Workflow(id="wf1", name="Test")

        task1 = TaskNode(id="task1", name="Task 1", action=lambda: None, dependencies=[])
        task2 = TaskNode(id="task2", name="Task 2", action=lambda: None, dependencies=["task1"])

        workflow.add_task(task1)
        workflow.add_task(task2)

        ready = workflow.get_ready_tasks()
        assert len(ready) == 1
        assert ready[0].id == "task1"

        task1.status = TaskStatus.COMPLETED
        ready = workflow.get_ready_tasks()
        assert len(ready) == 1
        assert ready[0].id == "task2"

    def test_is_complete(self):
        """Test checking if workflow is complete."""
        workflow = Workflow(id="wf1", name="Test")
        task = TaskNode(id="task1", name="Task", action=lambda: None)
        workflow.add_task(task)

        assert not workflow.is_complete()

        task.status = TaskStatus.COMPLETED
        assert workflow.is_complete()


class TestWorkflowOrchestrator:
    """Tests for WorkflowOrchestrator."""

    def test_create_workflow(self):
        """Test creating a workflow."""
        orchestrator = WorkflowOrchestrator()
        workflow = orchestrator.create_workflow("Test Workflow")

        assert workflow is not None
        assert workflow.name == "Test Workflow"
        assert orchestrator.get_workflow(workflow.id) is not None

    def test_add_task(self):
        """Test adding a task."""
        orchestrator = WorkflowOrchestrator()
        workflow = orchestrator.create_workflow("Test")

        task = orchestrator.add_task(
            workflow_id=workflow.id,
            task_id="task1",
            name="Task",
            action=lambda: "result",
        )

        assert task is not None
        assert task.id == "task1"

    def test_validate_dag(self):
        """Test DAG validation."""
        orchestrator = WorkflowOrchestrator()
        workflow = orchestrator.create_workflow("Test")

        orchestrator.add_task(workflow.id, "task1", "T1", lambda: None, dependencies=["task2"])
        orchestrator.add_task(workflow.id, "task2", "T2", lambda: None, dependencies=["task1"])

        valid, error = orchestrator.validate_dag(workflow.id)
        assert not valid
        assert "Cycle" in error

    def test_validate_dag_valid(self):
        """Test valid DAG."""
        orchestrator = WorkflowOrchestrator()
        workflow = orchestrator.create_workflow("Test")

        orchestrator.add_task(workflow.id, "task1", "T1", lambda: None, dependencies=[])
        orchestrator.add_task(workflow.id, "task2", "T2", lambda: None, dependencies=["task1"])

        valid, error = orchestrator.validate_dag(workflow.id)
        assert valid

    @pytest.mark.asyncio
    async def test_execute_workflow(self):
        """Test executing a workflow."""
        orchestrator = WorkflowOrchestrator()
        workflow = orchestrator.create_workflow("Test")

        results = []

        def task1_action():
            results.append("task1")
            return "result1"

        async def task2_action():
            results.append("task2")
            return "result2"

        orchestrator.add_task(workflow.id, "task1", "Task 1", task1_action)
        orchestrator.add_task(workflow.id, "task2", "Task 2", task2_action, dependencies=["task1"])

        result = await orchestrator.execute_workflow(workflow.id)

        assert result["status"] == "completed"
        assert "task1" in results
        assert "task2" in results

    @pytest.mark.asyncio
    async def test_execute_workflow_parallel(self):
        """Test parallel task execution."""
        orchestrator = WorkflowOrchestrator(max_concurrent=5)
        workflow = orchestrator.create_workflow("Test")

        async def slow_task():
            await asyncio.sleep(0.1)
            return "done"

        orchestrator.add_task(workflow.id, "task1", "T1", slow_task)
        orchestrator.add_task(workflow.id, "task2", "T2", slow_task)
        orchestrator.add_task(workflow.id, "task3", "T3", slow_task)

        start = asyncio.get_event_loop().time()
        await orchestrator.execute_workflow(workflow.id)
        elapsed = asyncio.get_event_loop().time() - start

        assert elapsed < 0.5

    @pytest.mark.asyncio
    async def test_task_failure(self):
        """Test handling task failure."""
        orchestrator = WorkflowOrchestrator()
        workflow = orchestrator.create_workflow("Test")

        def failing_task():
            raise ValueError("Task failed!")

        orchestrator.add_task(workflow.id, "task1", "T1", failing_task)

        result = await orchestrator.execute_workflow(workflow.id)

        assert result["status"] == "failed"
        assert "task1" in result["tasks"]
        assert result["tasks"]["task1"]["status"] == "failed"

    @pytest.mark.asyncio
    async def test_workflow_cancellation(self):
        """Test cancelling a workflow."""
        orchestrator = WorkflowOrchestrator()
        workflow = orchestrator.create_workflow("Test")

        async def slow_task():
            await asyncio.sleep(10)
            return "done"

        orchestrator.add_task(workflow.id, "task1", "T1", slow_task)

        cancelled = orchestrator.cancel_workflow(workflow.id)
        assert cancelled is True

        wf = orchestrator.get_workflow(workflow.id)
        assert wf.status == WorkflowStatus.CANCELLED

    def test_delete_workflow(self):
        """Test deleting a workflow."""
        orchestrator = WorkflowOrchestrator()
        workflow = orchestrator.create_workflow("Test")

        result = orchestrator.delete_workflow(workflow.id)
        assert result is True

        result = orchestrator.delete_workflow("nonexistent")
        assert result is False

    def test_get_stats(self):
        """Test getting orchestrator stats."""
        orchestrator = WorkflowOrchestrator()
        orchestrator.create_workflow("Test")

        stats = orchestrator.get_stats()
        assert "workflows_created" in stats
        assert stats["workflows_created"] == 1

    def test_list_workflows(self):
        """Test listing workflows."""
        orchestrator = WorkflowOrchestrator()
        orchestrator.create_workflow("Test 1")
        orchestrator.create_workflow("Test 2")

        workflows = orchestrator.list_workflows()
        assert len(workflows) == 2

    @pytest.mark.asyncio
    async def test_callbacks(self):
        """Test task callbacks."""
        orchestrator = WorkflowOrchestrator()
        workflow = orchestrator.create_workflow("Test")

        started = []
        completed = []

        orchestrator.add_task(workflow.id, "task1", "T1", lambda: "result")

        async def on_start(wf, task):
            started.append(task.id)

        async def on_complete(wf, task):
            completed.append(task.id)

        await orchestrator.execute_workflow(
            workflow.id,
            on_task_start=on_start,
            on_task_complete=on_complete,
        )

        assert "task1" in started
        assert "task1" in completed

    @pytest.mark.asyncio
    async def test_task_timeout(self):
        """Test task timeout handling."""
        orchestrator = WorkflowOrchestrator()
        workflow = orchestrator.create_workflow("Test")

        async def slow_task():
            await asyncio.sleep(10)
            return "done"

        orchestrator.add_task(workflow.id, "task1", "T1", slow_task, timeout=0.1)

        result = await orchestrator.execute_workflow(workflow.id)

        assert result["status"] == "failed"
        assert result["tasks"]["task1"]["error"] == "Task timed out"

    @pytest.mark.asyncio
    async def test_task_retry(self):
        """Test task retry logic."""
        orchestrator = WorkflowOrchestrator()
        workflow = orchestrator.create_workflow("Test")

        attempts = [0]

        def flaky_task():
            attempts[0] += 1
            if attempts[0] < 3:
                raise ValueError("Not yet")
            return "success"

        orchestrator.add_task(workflow.id, "task1", "T1", flaky_task, max_retries=5)

        result = await orchestrator.execute_workflow(workflow.id)

        assert result["status"] == "completed"
        assert attempts[0] >= 3
