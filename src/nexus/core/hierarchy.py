"""Multi-agent coordination and hierarchy."""

from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field
from enum import Enum
import asyncio


class AgentRole(Enum):
    """Agent roles in hierarchy."""

    COORDINATOR = "coordinator"
    SPECIALIST = "specialist"
    WORKER = "worker"
    ORCHESTRATOR = "orchestrator"
    SUPERIOR = "superior"
    SUBORDINATE = "subordinate"


@dataclass
class DelegationRequest:
    """Request to delegate task to another agent."""

    task: str
    target_role: AgentRole
    context: Dict[str, Any] = field(default_factory=dict)
    priority: int = 0


@dataclass
class DelegationTask:
    """Task for delegation."""

    task: str
    context: Dict[str, Any] = field(default_factory=dict)
    required_capabilities: List[str] = field(default_factory=list)


@dataclass
class DelegationResult:
    """Result from delegation."""

    success: bool
    result: Any = None
    agent_id: str = ""


class AgentInfo:
    """Information about an agent."""

    def __init__(
        self,
        agent_id: str,
        name: str,
        model: str,
        role: AgentRole = AgentRole.WORKER,
        capabilities: List[str] = None,
        parent_id: str = None,
    ):
        self.agent_id = agent_id
        self.name = name
        self.model = model
        self.role = role
        self.capabilities = capabilities or []
        self.parent_id = parent_id


class AgentHierarchy:
    """Manage multiple agents in a hierarchy."""

    def __init__(self):
        self._agents: Dict[str, AgentInfo] = {}
        self._role_assignments: Dict[str, AgentRole] = {}
        self._task_queue: asyncio.Queue = asyncio.Queue()
        self._results: Dict[str, Any] = {}

    def add_agent(
        self,
        agent_id: str,
        name: str,
        model: str,
        role: AgentRole = AgentRole.WORKER,
        capabilities: List[str] = None,
        parent_id: str = None,
    ) -> None:
        """Add an agent to the hierarchy."""
        info = AgentInfo(
            agent_id=agent_id,
            name=name,
            model=model,
            role=role,
            capabilities=capabilities or [],
            parent_id=parent_id,
        )
        self._agents[agent_id] = info
        self._role_assignments[agent_id] = role

    def register_agent(self, agent_id: str, agent: Any, role: AgentRole = AgentRole.WORKER) -> None:
        """Register an agent with a role."""
        self._agents[agent_id] = agent
        self._role_assignments[agent_id] = role

    def unregister_agent(self, agent_id: str) -> bool:
        """Unregister an agent."""
        if agent_id in self._agents:
            del self._agents[agent_id]
            self._role_assignments.pop(agent_id, None)
            return True
        return False

    def get_agents_by_role(self, role: AgentRole) -> List[str]:
        """Get all agent IDs with a specific role."""
        return [aid for aid, r in self._role_assignments.items() if r == role]

    def get_coordinator(self) -> Optional[str]:
        """Get the coordinator agent ID."""
        coordinators = self.get_agents_by_role(AgentRole.COORDINATOR)
        return coordinators[0] if coordinators else None

    def get_orchestrator(self) -> Optional[str]:
        """Get the orchestrator agent ID."""
        orchestrators = self.get_agents_by_role(AgentRole.ORCHESTRATOR)
        return orchestrators[0] if orchestrators else None

    async def delegate_task(self, from_agent: str, request) -> DelegationResult:
        """Delegate a task to appropriate agents."""
        # Support both DelegationRequest and DelegationTask
        if hasattr(request, "target_role"):
            target_role = request.target_role
        else:
            # For DelegationTask, find agents with required capabilities
            target_role = AgentRole.WORKER
            for agent_id, info in self._agents.items():
                caps = getattr(info, "capabilities", [])
                if request.required_capabilities:
                    if all(c in caps for c in request.required_capabilities):
                        return DelegationResult(
                            success=True,
                            result=f"Task delegated: {request.task}",
                            agent_id=agent_id,
                        )
            target_role = AgentRole.SUBORDINATE

        target_ids = self.get_agents_by_role(target_role)

        if not target_ids:
            return DelegationResult(
                success=False,
                result=f"No agents available for role: {target_role.value}",
                agent_id="",
            )

        target_id = target_ids[0]
        return DelegationResult(success=True, result="Task delegated", agent_id=target_id)

    async def delegate_task_simple(self, from_agent: str, task: str) -> DelegationResult:
        """Simple task delegation."""
        workers = self.get_agents_by_role(AgentRole.WORKER)
        if not workers:
            workers = self.get_agents_by_role(AgentRole.SUBORDINATE)

        if not workers:
            return DelegationResult(success=False, result="No workers available", agent_id="")

        return DelegationResult(success=True, result=f"Delegated: {task}", agent_id=workers[0])

    async def execute_delegated_task(self, task_id: str, agent_id: str, result: Any) -> None:
        """Store result from delegated task."""
        if task_id in self._results:
            self._results[task_id]["result"] = result
            self._results[task_id]["status"] = "completed"

    def get_task_status(self, task_id: str) -> Optional[Dict[str, Any]]:
        """Get status of a delegated task."""
        return self._results.get(task_id)

    def list_agents(self) -> Dict[str, Dict[str, Any]]:
        """List all registered agents with their roles."""
        return {
            aid: {
                "role": self._role_assignments[aid].value,
                "name": self._agents[aid].name if hasattr(self._agents[aid], "name") else aid,
            }
            for aid in self._agents
        }


class DelegationProtocol:
    """Protocol for handling delegation results."""

    def __init__(self, hierarchy: AgentHierarchy):
        self.hierarchy = hierarchy

    async def aggregate_results(
        self, results: List[DelegationResult], strategy: str = "merge"
    ) -> Dict[str, Any]:
        """Aggregate results from multiple agents."""
        success_count = sum(1 for r in results if r.success)
        failure_count = len(results) - success_count

        return {
            "success_count": success_count,
            "failure_count": failure_count,
            "total": len(results),
            "strategy": strategy,
            "results": [r.result for r in results if r.success],
        }


class KnowledgeGraph:
    """Knowledge graph for entity relationships."""

    def __init__(self):
        self._entities: Dict[str, Dict[str, Any]] = {}
        self._relationships: List[Dict[str, str]] = []

    async def add_entity(
        self, entity_id: str, entity_type: str, properties: Dict[str, Any]
    ) -> None:
        """Add an entity to the graph."""
        self._entities[entity_id] = {
            "type": entity_type,
            "properties": properties,
        }

    async def get_entity(self, entity_id: str) -> Optional[Dict[str, Any]]:
        """Get an entity."""
        return self._entities.get(entity_id)

    async def add_relationship(
        self, rel_id: str, from_id: str, to_id: str, relationship_type: str
    ) -> None:
        """Add a relationship between entities."""
        self._relationships.append(
            {
                "id": rel_id,
                "from": from_id,
                "to": to_id,
                "type": relationship_type,
            }
        )

    async def find_paths(self, from_id: str, to_id: str, max_depth: int = 3) -> List[List[str]]:
        """Find paths between entities."""
        paths = []
        visited = set()

        def dfs(current: str, path: List[str], depth: int):
            if depth > max_depth:
                return
            if current == to_id:
                paths.append(path + [current])
                return

            visited.add(current)

            for rel in self._relationships:
                if rel["from"] == current and rel["to"] not in visited:
                    dfs(rel["to"], path + [current], depth + 1)

            visited.remove(current)

        dfs(from_id, [], 0)
        return paths


class SemanticSearch:
    """Semantic search for documents."""

    def __init__(self):
        self._documents: Dict[str, str] = {}

    async def index_document(self, doc_id: str, content: str) -> None:
        """Index a document."""
        self._documents[doc_id] = content

    async def search(self, query: str) -> List[Dict[str, Any]]:
        """Search documents."""
        results = []
        query_words = query.lower().split()

        for doc_id, content in self._documents.items():
            content_lower = content.lower()
            matches = sum(1 for word in query_words if word in content_lower)
            if matches > 0:
                results.append(
                    {
                        "doc_id": doc_id,
                        "score": matches / len(query_words),
                        "content": content,
                    }
                )

        return sorted(results, key=lambda x: x["score"], reverse=True)


class StateManager:
    """Manage agent state with versioning."""

    def __init__(self, storage_path: str = None):
        self.storage_path = storage_path
        self._states: Dict[str, List[Dict[str, Any]]] = {}

    async def save_state(self, agent_id: str, state: Dict[str, Any]) -> None:
        """Save agent state."""
        if agent_id not in self._states:
            self._states[agent_id] = []
        self._states[agent_id].append(state.copy())

    async def load_state(self, agent_id: str) -> Optional[Dict[str, Any]]:
        """Load latest state."""
        states = self._states.get(agent_id, [])
        return states[-1] if states else None

    async def list_versions(self, agent_id: str) -> List[int]:
        """List available versions."""
        return list(range(len(self._states.get(agent_id, []))))

    async def diff_states(self, agent_id: str, version1: int, version2: int) -> Dict[str, Any]:
        """Diff between two versions."""
        states = self._states.get(agent_id, [])
        if version1 >= len(states) or version2 >= len(states):
            return {}

        old = states[version1]
        new = states[version2]

        diff = {"changed": {}, "added": {}, "removed": {}}

        for key in new:
            if key not in old:
                diff["added"][key] = new[key]
            elif old[key] != new[key]:
                diff["changed"][key] = {"old": old[key], "new": new[key]}

        for key in old:
            if key not in new:
                diff["removed"][key] = old[key]

        return diff
