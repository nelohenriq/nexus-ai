"""Agent Registry - Thread-safe agent registration and discovery."""

import threading
import time
import logging
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime

logger = logging.getLogger(__name__)


class AgentStatus(Enum):
    """Status of a registered agent."""

    ACTIVE = "active"
    BUSY = "busy"
    IDLE = "idle"
    OFFLINE = "offline"
    ERROR = "error"


@dataclass
class AgentMetadata:
    """Metadata for a registered agent."""

    agent_id: str
    name: str
    capabilities: List[str] = field(default_factory=list)
    model: Optional[str] = None
    status: AgentStatus = AgentStatus.ACTIVE
    created_at: float = field(default_factory=time.time)
    last_heartbeat: float = field(default_factory=time.time)
    tags: List[str] = field(default_factory=list)
    config: Dict[str, Any] = field(default_factory=dict)
    stats: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RegistryStats:
    """Statistics for the registry."""

    total_agents: int = 0
    active_agents: int = 0
    busy_agents: int = 0
    offline_agents: int = 0
    total_tasks_completed: int = 0


class AgentRegistry:
    """Thread-safe registry for agents with discovery and heartbeat."""

    def __init__(self, heartbeat_timeout: float = 60.0):
        self._agents: Dict[str, AgentMetadata] = {}
        self._agent_instances: Dict[str, Any] = {}
        self._capability_index: Dict[str, set] = {}
        self._lock = threading.RLock()
        self._heartbeat_timeout = heartbeat_timeout
        self._on_register_callbacks: List[Callable] = []
        self._on_unregister_callbacks: List[Callable] = []

    def register(
        self,
        agent_id: str,
        name: str,
        capabilities: Optional[List[str]] = None,
        model: Optional[str] = None,
        tags: Optional[List[str]] = None,
        config: Optional[Dict[str, Any]] = None,
        instance: Optional[Any] = None,
    ) -> AgentMetadata:
        """Register an agent with the registry."""
        with self._lock:
            metadata = AgentMetadata(
                agent_id=agent_id,
                name=name,
                capabilities=capabilities or [],
                model=model,
                tags=tags or [],
                config=config or {},
                status=AgentStatus.ACTIVE,
            )

            self._agents[agent_id] = metadata

            if instance is not None:
                self._agent_instances[agent_id] = instance

            for cap in metadata.capabilities:
                if cap not in self._capability_index:
                    self._capability_index[cap] = set()
                self._capability_index[cap].add(agent_id)

            logger.info(f"Registered agent: {agent_id} with capabilities: {capabilities}")

            for callback in self._on_register_callbacks:
                try:
                    callback(metadata)
                except Exception as e:
                    logger.error(f"Callback error: {e}")

            return metadata

    def unregister(self, agent_id: str) -> bool:
        """Unregister an agent."""
        with self._lock:
            if agent_id not in self._agents:
                return False

            metadata = self._agents[agent_id]

            for cap in metadata.capabilities:
                if cap in self._capability_index:
                    self._capability_index[cap].discard(agent_id)
                    if not self._capability_index[cap]:
                        del self._capability_index[cap]

            del self._agents[agent_id]
            self._agent_instances.pop(agent_id, None)

            logger.info(f"Unregistered agent: {agent_id}")

            for callback in self._on_unregister_callbacks:
                try:
                    callback(metadata)
                except Exception as e:
                    logger.error(f"Callback error: {e}")

            return True

    def get(self, agent_id: str) -> Optional[AgentMetadata]:
        """Get agent metadata by ID."""
        with self._lock:
            return self._agents.get(agent_id)

    def get_instance(self, agent_id: str) -> Optional[Any]:
        """Get agent instance by ID."""
        with self._lock:
            return self._agent_instances.get(agent_id)

    def update_status(self, agent_id: str, status: AgentStatus) -> bool:
        """Update agent status."""
        with self._lock:
            if agent_id not in self._agents:
                return False
            self._agents[agent_id].status = status
            return True

    def heartbeat(self, agent_id: str) -> bool:
        """Record heartbeat for an agent."""
        with self._lock:
            if agent_id not in self._agents:
                return False
            self._agents[agent_id].last_heartbeat = time.time()
            return True

    def find_by_capability(self, capability: str) -> List[AgentMetadata]:
        """Find agents with a specific capability."""
        with self._lock:
            agent_ids = self._capability_index.get(capability, set())
            return [
                self._agents[aid]
                for aid in agent_ids
                if aid in self._agents and self._agents[aid].status != AgentStatus.OFFLINE
            ]

    def find_by_capabilities(self, capabilities: List[str]) -> List[AgentMetadata]:
        """Find agents with all specified capabilities."""
        if not capabilities:
            return []

        with self._lock:
            agent_sets = [self._capability_index.get(cap, set()) for cap in capabilities]
            matching_ids = set.intersection(*agent_sets) if agent_sets else set()

            return [
                self._agents[aid]
                for aid in matching_ids
                if aid in self._agents and self._agents[aid].status != AgentStatus.OFFLINE
            ]

    def find_available(self, capability: Optional[str] = None) -> List[AgentMetadata]:
        """Find available agents (active or idle)."""
        with self._lock:
            candidates = []

            if capability:
                candidates = self.find_by_capability(capability)
            else:
                candidates = list(self._agents.values())

            return [a for a in candidates if a.status in (AgentStatus.ACTIVE, AgentStatus.IDLE)]

    def select_best(self, capability: str, strategy: str = "least_busy") -> Optional[AgentMetadata]:
        """Select best agent for a task."""
        agents = self.find_by_capability(capability)
        available = [a for a in agents if a.status in (AgentStatus.ACTIVE, AgentStatus.IDLE)]

        if not available:
            return None

        if strategy == "random":
            import random

            return random.choice(available)
        elif strategy == "least_busy":
            return min(available, key=lambda a: a.stats.get("tasks_running", 0))
        elif strategy == "round_robin":
            return min(available, key=lambda a: a.stats.get("last_selected", float("inf")))
        else:
            return available[0]

    def list_all(self) -> List[AgentMetadata]:
        """List all registered agents."""
        with self._lock:
            return list(self._agents.values())

    def check_timeouts(self) -> List[str]:
        """Check for timed-out agents and mark them offline."""
        now = time.time()
        timed_out = []

        with self._lock:
            for agent_id, metadata in self._agents.items():
                if metadata.status == AgentStatus.OFFLINE:
                    continue

                if now - metadata.last_heartbeat > self._heartbeat_timeout:
                    metadata.status = AgentStatus.OFFLINE
                    timed_out.append(agent_id)
                    logger.warning(f"Agent {agent_id} timed out")

        return timed_out

    def update_stats(self, agent_id: str, stats: Dict[str, Any]) -> bool:
        """Update agent statistics."""
        with self._lock:
            if agent_id not in self._agents:
                return False
            self._agents[agent_id].stats.update(stats)
            return True

    def get_stats(self) -> RegistryStats:
        """Get registry statistics."""
        with self._lock:
            total = len(self._agents)
            active = sum(1 for a in self._agents.values() if a.status == AgentStatus.ACTIVE)
            busy = sum(1 for a in self._agents.values() if a.status == AgentStatus.BUSY)
            offline = sum(1 for a in self._agents.values() if a.status == AgentStatus.OFFLINE)
            tasks = sum(a.stats.get("tasks_completed", 0) for a in self._agents.values())

            return RegistryStats(
                total_agents=total,
                active_agents=active,
                busy_agents=busy,
                offline_agents=offline,
                total_tasks_completed=tasks,
            )

    def on_register(self, callback: Callable) -> None:
        """Add callback for agent registration."""
        self._on_register_callbacks.append(callback)

    def on_unregister(self, callback: Callable) -> None:
        """Add callback for agent unregistration."""
        self._on_unregister_callbacks.append(callback)

    def clear(self) -> None:
        """Clear all registered agents."""
        with self._lock:
            self._agents.clear()
            self._agent_instances.clear()
            self._capability_index.clear()
