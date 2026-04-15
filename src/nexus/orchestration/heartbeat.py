"""Heartbeat Monitor - Agent health tracking and alerting.

This module provides:
- Agent health tracking
- Heartbeat registration
- Unhealthy detection
- Alert triggers
"""

import time
import threading
import logging
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class HeartbeatStatus(Enum):
    """Status of agent heartbeat."""

    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"
    OFFLINE = "offline"


@dataclass(slots=True)
class AgentHealth:
    """Health status of an agent."""

    agent_id: str
    status: HeartbeatStatus = HeartbeatStatus.UNKNOWN
    last_heartbeat: float = 0.0
    consecutive_misses: int = 0
    total_heartbeats: int = 0
    uptime_seconds: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)
    alerts: List[str] = field(default_factory=list)
    registered_at: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "agent_id": self.agent_id,
            "status": self.status.value,
            "last_heartbeat": self.last_heartbeat,
            "consecutive_misses": self.consecutive_misses,
            "total_heartbeats": self.total_heartbeats,
            "uptime_seconds": self.uptime_seconds,
            "metadata": self.metadata,
            "alerts": self.alerts,
            "registered_at": self.registered_at,
        }

    @property
    def time_since_heartbeat(self) -> float:
        """Get seconds since last heartbeat."""
        if self.last_heartbeat == 0:
            return float("inf")
        return time.time() - self.last_heartbeat


@dataclass
class HeartbeatMonitor:
    """Monitor for agent heartbeats.

    Features:
    - Agent health tracking
    - Heartbeat registration
    - Unhealthy detection
    - Alert triggers
    - Thread-safe operations
    """

    # Configuration
    heartbeat_timeout: float = 30.0  # Seconds before considering unhealthy
    degraded_timeout: float = 15.0  # Seconds before considering degraded
    max_consecutive_misses: int = 3  # Misses before marking unhealthy
    check_interval: float = 5.0  # How often to check health

    # Internal state
    _lock: threading.RLock = field(default_factory=threading.RLock)
    _agents: Dict[str, AgentHealth] = field(default_factory=dict)
    _alert_handlers: List[Callable[[str, str, Dict[str, Any]], None]] = field(default_factory=list)
    _health_check_thread: Optional[threading.Thread] = field(default=None, repr=False)
    _running: bool = field(default=False, repr=False)
    _stats: Dict[str, int] = field(
        default_factory=lambda: {
            "total_heartbeats": 0,
            "total_alerts": 0,
            "agents_registered": 0,
            "agents_unhealthy": 0,
        }
    )

    def register_agent(
        self,
        agent_id: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> AgentHealth:
        """Register an agent for monitoring.

        Args:
            agent_id: Unique agent identifier
            metadata: Optional agent metadata

        Returns:
            Agent health record
        """
        with self._lock:
            if agent_id in self._agents:
                return self._agents[agent_id]

            health = AgentHealth(
                agent_id=agent_id,
                metadata=metadata or {},
            )

            self._agents[agent_id] = health
            self._stats["agents_registered"] += 1

            logger.debug(f"Registered agent: {agent_id}")
            return health

    def unregister_agent(self, agent_id: str) -> bool:
        """Unregister an agent.

        Args:
            agent_id: Agent identifier

        Returns:
            True if agent was removed
        """
        with self._lock:
            if agent_id in self._agents:
                del self._agents[agent_id]
                return True
            return False

    def heartbeat(
        self,
        agent_id: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """Record a heartbeat for an agent.

        Args:
            agent_id: Agent identifier
            metadata: Optional metadata update

        Returns:
            True if heartbeat recorded
        """
        with self._lock:
            if agent_id not in self._agents:
                # Auto-register if not already registered
                self.register_agent(agent_id)

            health = self._agents[agent_id]
            health.last_heartbeat = time.time()
            health.consecutive_misses = 0
            health.total_heartbeats += 1
            health.status = HeartbeatStatus.HEALTHY

            if metadata:
                health.metadata.update(metadata)

            self._stats["total_heartbeats"] += 1

            return True

    def check_health(self, agent_id: str) -> HeartbeatStatus:
        """Check health status of an agent.

        Args:
            agent_id: Agent identifier

        Returns:
            Health status
        """
        with self._lock:
            if agent_id not in self._agents:
                return HeartbeatStatus.UNKNOWN

            health = self._agents[agent_id]

            if health.last_heartbeat == 0:
                return HeartbeatStatus.UNKNOWN

            time_since = health.time_since_heartbeat

            if time_since > self.heartbeat_timeout:
                return HeartbeatStatus.UNHEALTHY
            elif time_since > self.degraded_timeout:
                return HeartbeatStatus.DEGRADED
            elif health.consecutive_misses >= self.max_consecutive_misses:
                return HeartbeatStatus.UNHEALTHY
            else:
                return HeartbeatStatus.HEALTHY

    def check_all_health(self) -> Dict[str, HeartbeatStatus]:
        """Check health of all registered agents.

        Returns:
            Dictionary of agent_id to status
        """
        with self._lock:
            results = {}
            for agent_id in self._agents:
                results[agent_id] = self._check_and_update_health(agent_id)
            return results

    def _check_and_update_health(self, agent_id: str) -> HeartbeatStatus:
        """Check and update health status for an agent.

        Args:
            agent_id: Agent identifier

        Returns:
            Updated health status
        """
        health = self._agents[agent_id]
        old_status = health.status
        new_status = self.check_health(agent_id)

        # Update consecutive misses for non-healthy states
        if new_status in [HeartbeatStatus.DEGRADED, HeartbeatStatus.UNHEALTHY]:
            health.consecutive_misses += 1

        health.status = new_status

        # Track uptime for healthy agents
        if new_status == HeartbeatStatus.HEALTHY:
            health.uptime_seconds += self.check_interval

        # Trigger alerts on status changes
        if old_status != new_status:
            self._trigger_status_alert(agent_id, old_status, new_status)

        return new_status

    def _trigger_status_alert(
        self,
        agent_id: str,
        old_status: HeartbeatStatus,
        new_status: HeartbeatStatus,
    ) -> None:
        """Trigger alert for status change.

        Args:
            agent_id: Agent identifier
            old_status: Previous status
            new_status: New status
        """
        health = self._agents.get(agent_id)
        if not health:
            return

        alert_msg = f"Agent {agent_id} status changed: {old_status.value} -> {new_status.value}"
        health.alerts.append(f"{time.time()}: {alert_msg}")

        self._stats["total_alerts"] += 1

        if new_status == HeartbeatStatus.UNHEALTHY:
            self._stats["agents_unhealthy"] += 1

        # Call alert handlers
        alert_data = {
            "agent_id": agent_id,
            "old_status": old_status.value,
            "new_status": new_status.value,
            "timestamp": time.time(),
            "health": health.to_dict(),
        }

        for handler in self._alert_handlers:
            try:
                handler(agent_id, alert_msg, alert_data)
            except Exception as e:
                logger.warning(f"Alert handler failed: {e}")

        logger.info(alert_msg)

    def add_alert_handler(
        self,
        handler: Callable[[str, str, Dict[str, Any]], None],
    ) -> None:
        """Add an alert handler.

        Args:
            handler: Function to call on alerts (agent_id, message, data)
        """
        self._alert_handlers.append(handler)

    def get_agent_health(self, agent_id: str) -> Optional[AgentHealth]:
        """Get health record for an agent.

        Args:
            agent_id: Agent identifier

        Returns:
            Health record or None
        """
        with self._lock:
            return self._agents.get(agent_id)

    def get_unhealthy_agents(self) -> List[str]:
        """Get list of unhealthy agent IDs.

        Returns:
            List of unhealthy agent IDs
        """
        with self._lock:
            return [
                agent_id
                for agent_id, health in self._agents.items()
                if health.status in [HeartbeatStatus.UNHEALTHY, HeartbeatStatus.OFFLINE]
            ]

    def get_healthy_agents(self) -> List[str]:
        """Get list of healthy agent IDs.

        Returns:
            List of healthy agent IDs
        """
        with self._lock:
            return [
                agent_id
                for agent_id, health in self._agents.items()
                if health.status == HeartbeatStatus.HEALTHY
            ]

    def start_monitoring(self) -> None:
        """Start background health monitoring."""
        with self._lock:
            if self._running:
                return

            self._running = True
            self._health_check_thread = threading.Thread(
                target=self._monitor_loop,
                daemon=True,
            )
            self._health_check_thread.start()
            logger.info("Started heartbeat monitoring")

    def stop_monitoring(self) -> None:
        """Stop background health monitoring."""
        with self._lock:
            self._running = False

        if self._health_check_thread:
            self._health_check_thread.join(timeout=5.0)
            self._health_check_thread = None

        logger.info("Stopped heartbeat monitoring")

    def _monitor_loop(self) -> None:
        """Background monitoring loop."""
        while self._running:
            try:
                self.check_all_health()
            except Exception as e:
                logger.error(f"Health check error: {e}")

            # Sleep in small increments to allow quick shutdown
            for _ in range(int(self.check_interval * 10)):
                if not self._running:
                    return
                time.sleep(0.1)

    def get_stats(self) -> Dict[str, Any]:
        """Get monitoring statistics.

        Returns:
            Statistics dictionary
        """
        with self._lock:
            return {
                **self._stats,
                "total_agents": len(self._agents),
                "healthy_count": len(self.get_healthy_agents()),
                "unhealthy_count": len(self.get_unhealthy_agents()),
                "is_monitoring": self._running,
            }

    def reset_stats(self) -> None:
        """Reset statistics."""
        with self._lock:
            self._stats = {
                "total_heartbeats": 0,
                "total_alerts": 0,
                "agents_registered": 0,
                "agents_unhealthy": 0,
            }

    def clear_alerts(self, agent_id: str) -> bool:
        """Clear alerts for an agent.

        Args:
            agent_id: Agent identifier

        Returns:
            True if cleared
        """
        with self._lock:
            if agent_id in self._agents:
                self._agents[agent_id].alerts.clear()
                return True
            return False

    def set_agent_offline(self, agent_id: str) -> bool:
        """Mark an agent as offline.

        Args:
            agent_id: Agent identifier

        Returns:
            True if agent was found
        """
        with self._lock:
            if agent_id in self._agents:
                health = self._agents[agent_id]
                old_status = health.status
                health.status = HeartbeatStatus.OFFLINE
                self._trigger_status_alert(agent_id, old_status, HeartbeatStatus.OFFLINE)
                return True
            return False
