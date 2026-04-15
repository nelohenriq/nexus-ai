"""Workflow Orchestrator - DAG-based task execution."""

import asyncio
import threading
import logging
from typing import Dict, List, Set, Optional, Any, Callable
from dataclasses import dataclass, field
from enum import Enum
from collections import defaultdict
import uuid

logger = logging.getLogger(__name__)


class TaskStatus(Enum):
    """Status of a workflow task."""

    PENDING = "pending"
    WAITING = "waiting"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class WorkflowStatus(Enum):
    """Status of a workflow."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class TaskNode:
    """A task in the workflow DAG."""

    id: str
    name: str
    action: Callable
    dependencies: List[str] = field(default_factory=list)
    status: TaskStatus = TaskStatus.PENDING
    result: Any = None
    error: Optional[str] = None
    retries: int = 0
    max_retries: int = 3
    timeout: float = 300.0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Workflow:
    """A workflow containing tasks."""

    id: str
    name: str
    tasks: Dict[str, TaskNode] = field(default_factory=dict)
    status: WorkflowStatus = WorkflowStatus.PENDING
    created_at: float = field(
        default_factory=lambda: asyncio.get_event_loop().time()
        if asyncio.get_event_loop().is_running()
        else 0
    )
    started_at: Optional[float] = None
    completed_at: Optional[float] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def add_task(self, task: TaskNode) -> None:
        """Add a task to the workflow."""
        self.tasks[task.id] = task

    def get_ready_tasks(self) -> List[TaskNode]:
        """Get tasks ready to execute."""
        ready = []
        for task in self.tasks.values():
            if task.status != TaskStatus.PENDING:
                continue

            deps_met = all(
                self.tasks[dep_id].status == TaskStatus.COMPLETED
                for dep_id in task.dependencies
                if dep_id in self.tasks
            )

            if deps_met:
                ready.append(task)

        return ready

    def is_complete(self) -> bool:
        """Check if workflow is complete."""
        return all(
            t.status in (TaskStatus.COMPLETED, TaskStatus.CANCELLED) for t in self.tasks.values()
        )

    def has_failures(self) -> bool:
        """Check if any task failed."""
        return any(t.status == TaskStatus.FAILED for t in self.tasks.values())


class WorkflowOrchestrator:
    """Orchestrate workflow execution with DAG support."""

    def __init__(self, max_concurrent: int = 10):
        self._workflows: Dict[str, Workflow] = {}
        self._max_concurrent = max_concurrent
        self._semaphore = asyncio.Semaphore(max_concurrent)
        self._lock = threading.RLock()
        self._on_task_start: List[Callable] = []
        self._on_task_complete: List[Callable] = []
        self._on_task_fail: List[Callable] = []
        self._stats = {
            "workflows_created": 0,
            "workflows_completed": 0,
            "workflows_failed": 0,
            "tasks_executed": 0,
            "tasks_failed": 0,
        }

    def create_workflow(
        self,
        name: str,
        tasks: Optional[List[TaskNode]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Workflow:
        """Create a new workflow."""
        workflow_id = str(uuid.uuid4())
        workflow = Workflow(
            id=workflow_id,
            name=name,
            metadata=metadata or {},
        )

        if tasks:
            for task in tasks:
                workflow.add_task(task)

        with self._lock:
            self._workflows[workflow_id] = workflow
            self._stats["workflows_created"] += 1

        logger.info(f"Created workflow: {workflow_id} ({name})")
        return workflow

    def add_task(
        self,
        workflow_id: str,
        task_id: str,
        name: str,
        action: Callable,
        dependencies: Optional[List[str]] = None,
        max_retries: int = 3,
        timeout: float = 300.0,
    ) -> Optional[TaskNode]:
        """Add a task to a workflow."""
        with self._lock:
            workflow = self._workflows.get(workflow_id)
            if not workflow:
                return None

            task = TaskNode(
                id=task_id,
                name=name,
                action=action,
                dependencies=dependencies or [],
                max_retries=max_retries,
                timeout=timeout,
            )

            workflow.add_task(task)
            return task

    def validate_dag(self, workflow_id: str) -> tuple[bool, Optional[str]]:
        """Validate workflow DAG for cycles."""
        with self._lock:
            workflow = self._workflows.get(workflow_id)
            if not workflow:
                return False, "Workflow not found"

        visited = set()
        rec_stack = set()

        def has_cycle(task_id: str) -> bool:
            visited.add(task_id)
            rec_stack.add(task_id)

            task = workflow.tasks.get(task_id)
            if task:
                for dep_id in task.dependencies:
                    if dep_id not in visited:
                        if has_cycle(dep_id):
                            return True
                    elif dep_id in rec_stack:
                        return True

            rec_stack.remove(task_id)
            return False

        for task_id in workflow.tasks:
            if task_id not in visited:
                if has_cycle(task_id):
                    return False, "Cycle detected in DAG"

        return True, None

    async def execute_workflow(
        self,
        workflow_id: str,
        on_task_start: Optional[Callable] = None,
        on_task_complete: Optional[Callable] = None,
        on_task_fail: Optional[Callable] = None,
    ) -> Dict[str, Any]:
        """Execute a workflow."""
        with self._lock:
            workflow = self._workflows.get(workflow_id)
            if not workflow:
                raise ValueError(f"Workflow {workflow_id} not found")

        valid, error = self.validate_dag(workflow_id)
        if not valid:
            workflow.status = WorkflowStatus.FAILED
            raise ValueError(f"Invalid DAG: {error}")

        workflow.status = WorkflowStatus.RUNNING
        workflow.started_at = asyncio.get_event_loop().time()

        logger.info(f"Starting workflow: {workflow_id}")

        running_tasks: Set[asyncio.Task] = set()

        while not workflow.is_complete():
            if workflow.has_failures():
                for task in workflow.tasks.values():
                    if task.status == TaskStatus.PENDING:
                        task.status = TaskStatus.CANCELLED
                break

            ready_tasks = workflow.get_ready_tasks()

            for task in ready_tasks:
                task.status = TaskStatus.WAITING
                async_task = asyncio.create_task(
                    self._execute_task(
                        workflow_id, task.id, on_task_start, on_task_complete, on_task_fail
                    )
                )
                running_tasks.add(async_task)

            if running_tasks:
                done, running_tasks = await asyncio.wait(
                    running_tasks,
                    return_when=asyncio.FIRST_COMPLETED,
                )
            else:
                await asyncio.sleep(0.1)

        workflow.completed_at = asyncio.get_event_loop().time()
        workflow.status = (
            WorkflowStatus.FAILED if workflow.has_failures() else WorkflowStatus.COMPLETED
        )

        if workflow.status == WorkflowStatus.COMPLETED:
            self._stats["workflows_completed"] += 1
        else:
            self._stats["workflows_failed"] += 1

        return self.get_workflow_result(workflow_id)

    async def _execute_task(
        self,
        workflow_id: str,
        task_id: str,
        on_task_start: Optional[Callable],
        on_task_complete: Optional[Callable],
        on_task_fail: Optional[Callable],
    ) -> Any:
        """Execute a single task."""
        with self._lock:
            workflow = self._workflows.get(workflow_id)
            if not workflow:
                return None
            task = workflow.tasks.get(task_id)
            if not task:
                return None

        async with self._semaphore:
            task.status = TaskStatus.RUNNING
            self._stats["tasks_executed"] += 1

            logger.info(f"Executing task: {task_id} in workflow {workflow_id}")

            if on_task_start:
                try:
                    if asyncio.iscoroutinefunction(on_task_start):
                        await on_task_start(workflow, task)
                    else:
                        on_task_start(workflow, task)
                except Exception as e:
                    logger.error(f"on_task_start callback error: {e}")

            try:
                if asyncio.iscoroutinefunction(task.action):
                    result = await asyncio.wait_for(task.action(), timeout=task.timeout)
                else:
                    loop = asyncio.get_event_loop()
                    result = await asyncio.wait_for(
                        loop.run_in_executor(None, task.action),
                        timeout=task.timeout,
                    )

                task.result = result
                task.status = TaskStatus.COMPLETED

                if on_task_complete:
                    try:
                        if asyncio.iscoroutinefunction(on_task_complete):
                            await on_task_complete(workflow, task)
                        else:
                            on_task_complete(workflow, task)
                    except Exception as e:
                        logger.error(f"on_task_complete callback error: {e}")

                return result

            except asyncio.TimeoutError:
                task.error = "Task timed out"
                task.status = TaskStatus.FAILED
                self._stats["tasks_failed"] += 1

            except Exception as e:
                task.error = str(e)
                task.retries += 1

                if task.retries < task.max_retries:
                    task.status = TaskStatus.PENDING
                    logger.warning(f"Retrying task {task_id} ({task.retries}/{task.max_retries})")
                    return await self._execute_task(
                        workflow_id, task_id, on_task_start, on_task_complete, on_task_fail
                    )
                else:
                    task.status = TaskStatus.FAILED
                    self._stats["tasks_failed"] += 1

            if on_task_fail:
                try:
                    if asyncio.iscoroutinefunction(on_task_fail):
                        await on_task_fail(workflow, task)
                    else:
                        on_task_fail(workflow, task)
                except Exception as e:
                    logger.error(f"on_task_fail callback error: {e}")

            return None

    def get_workflow_result(self, workflow_id: str) -> Dict[str, Any]:
        """Get workflow execution result."""
        with self._lock:
            workflow = self._workflows.get(workflow_id)
            if not workflow:
                return {}

        results = {
            "workflow_id": workflow_id,
            "name": workflow.name,
            "status": workflow.status.value,
            "tasks": {},
            "started_at": workflow.started_at,
            "completed_at": workflow.completed_at,
        }

        for task_id, task in workflow.tasks.items():
            results["tasks"][task_id] = {
                "name": task.name,
                "status": task.status.value,
                "result": task.result,
                "error": task.error,
                "retries": task.retries,
            }

        return results

    def get_workflow(self, workflow_id: str) -> Optional[Workflow]:
        """Get workflow by ID."""
        with self._lock:
            return self._workflows.get(workflow_id)

    def cancel_workflow(self, workflow_id: str) -> bool:
        """Cancel a workflow."""
        with self._lock:
            workflow = self._workflows.get(workflow_id)
            if not workflow:
                return False

        workflow.status = WorkflowStatus.CANCELLED
        for task in workflow.tasks.values():
            if task.status in (TaskStatus.PENDING, TaskStatus.WAITING):
                task.status = TaskStatus.CANCELLED

        return True

    def delete_workflow(self, workflow_id: str) -> bool:
        """Delete a workflow."""
        with self._lock:
            if workflow_id in self._workflows:
                del self._workflows[workflow_id]
                return True
            return False

    def get_stats(self) -> Dict[str, Any]:
        """Get orchestrator statistics."""
        with self._lock:
            return {
                **self._stats,
                "active_workflows": len(self._workflows),
                "max_concurrent": self._max_concurrent,
            }

    def list_workflows(
        self,
        status: Optional[WorkflowStatus] = None,
    ) -> List[Dict[str, Any]]:
        """List workflows."""
        with self._lock:
            workflows = []
            for wf in self._workflows.values():
                if status and wf.status != status:
                    continue
                workflows.append(
                    {
                        "id": wf.id,
                        "name": wf.name,
                        "status": wf.status.value,
                        "task_count": len(wf.tasks),
                    }
                )
            return workflows
