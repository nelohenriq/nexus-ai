"""Unit tests for Heartbeat Monitor."""

import pytest
import time

from nexus.orchestration.heartbeat import (
    HeartbeatMonitor,
    AgentHealth,
    HeartbeatStatus,
)


class TestHeartbeatStatus:
    """Tests for HeartbeatStatus enum."""

    def test_all_statuses_defined(self):
        """Test all statuses are defined."""
        assert HeartbeatStatus.HEALTHY.value == "healthy"
        assert HeartbeatStatus.DEGRADED.value == "degraded"
        assert HeartbeatStatus.UNHEALTHY.value == "unhealthy"
        assert HeartbeatStatus.UNKNOWN.value == "unknown"
        assert HeartbeatStatus.OFFLINE.value == "offline"


class TestAgentHealth:
    """Tests for AgentHealth."""

    def test_init(self):
        """Test AgentHealth initialization."""
        health = AgentHealth(agent_id="agent_1")

        assert health.agent_id == "agent_1"
        assert health.status == HeartbeatStatus.UNKNOWN
        assert health.consecutive_misses == 0
        assert health.total_heartbeats == 0

    def test_to_dict(self):
        """Test AgentHealth to_dict."""
        health = AgentHealth(
            agent_id="agent_1",
            status=HeartbeatStatus.HEALTHY,
            total_heartbeats=10,
        )

        data = health.to_dict()
        assert data["agent_id"] == "agent_1"
        assert data["status"] == "healthy"
        assert data["total_heartbeats"] == 10

    def test_time_since_heartbeat(self):
        """Test time_since_heartbeat property."""
        health = AgentHealth(agent_id="agent_1")

        # No heartbeat yet
        assert health.time_since_heartbeat == float("inf")

        # After heartbeat
        health.last_heartbeat = time.time()
        assert health.time_since_heartbeat < 1.0


class TestHeartbeatMonitor:
    """Tests for HeartbeatMonitor."""

    def test_init(self):
        """Test HeartbeatMonitor initialization."""
        monitor = HeartbeatMonitor()

        assert monitor.heartbeat_timeout == 30.0
        assert monitor.degraded_timeout == 15.0
        assert monitor.max_consecutive_misses == 3

    def test_init_custom_config(self):
        """Test HeartbeatMonitor with custom config."""
        monitor = HeartbeatMonitor(
            heartbeat_timeout=60.0,
            degraded_timeout=30.0,
            max_consecutive_misses=5,
        )

        assert monitor.heartbeat_timeout == 60.0
        assert monitor.degraded_timeout == 30.0
        assert monitor.max_consecutive_misses == 5

    def test_register_agent(self):
        """Test registering an agent."""
        monitor = HeartbeatMonitor()

        health = monitor.register_agent("agent_1")

        assert health.agent_id == "agent_1"
        assert monitor.get_agent_health("agent_1") is not None

    def test_register_agent_with_metadata(self):
        """Test registering an agent with metadata."""
        monitor = HeartbeatMonitor()

        health = monitor.register_agent(
            "agent_1",
            metadata={"name": "Agent One", "type": "worker"},
        )

        assert health.metadata["name"] == "Agent One"
        assert health.metadata["type"] == "worker"

    def test_unregister_agent(self):
        """Test unregistering an agent."""
        monitor = HeartbeatMonitor()
        monitor.register_agent("agent_1")

        result = monitor.unregister_agent("agent_1")
        assert result is True
        assert monitor.get_agent_health("agent_1") is None

    def test_heartbeat(self):
        """Test recording a heartbeat."""
        monitor = HeartbeatMonitor()
        monitor.register_agent("agent_1")

        result = monitor.heartbeat("agent_1")

        assert result is True
        health = monitor.get_agent_health("agent_1")
        assert health.total_heartbeats == 1
        assert health.last_heartbeat > 0
        assert health.status == HeartbeatStatus.HEALTHY

    def test_heartbeat_auto_register(self):
        """Test heartbeat auto-registers agent."""
        monitor = HeartbeatMonitor()

        monitor.heartbeat("new_agent")

        assert monitor.get_agent_health("new_agent") is not None

    def test_check_health_healthy(self):
        """Test checking health of healthy agent."""
        monitor = HeartbeatMonitor()
        monitor.heartbeat("agent_1")

        status = monitor.check_health("agent_1")
        assert status == HeartbeatStatus.HEALTHY

    def test_check_health_unhealthy(self):
        """Test checking health of unhealthy agent."""
        monitor = HeartbeatMonitor(heartbeat_timeout=0.1)
        monitor.heartbeat("agent_1")

        # Wait for timeout
        time.sleep(0.2)

        status = monitor.check_health("agent_1")
        assert status == HeartbeatStatus.UNHEALTHY

    def test_check_all_health(self):
        """Test checking all agents health."""
        monitor = HeartbeatMonitor()
        monitor.heartbeat("agent_1")
        monitor.heartbeat("agent_2")

        results = monitor.check_all_health()

        assert len(results) == 2
        assert "agent_1" in results
        assert "agent_2" in results

    def test_get_unhealthy_agents(self):
        """Test getting unhealthy agents list."""
        monitor = HeartbeatMonitor(heartbeat_timeout=0.1, degraded_timeout=0.05)

        # Register and immediately send heartbeat for healthy agent
        monitor.heartbeat("healthy_agent")

        # Register unhealthy agent (no heartbeat)
        monitor.register_agent("unhealthy_agent")

        # Mark unhealthy agent as offline
        monitor.set_agent_offline("unhealthy_agent")

        unhealthy = monitor.get_unhealthy_agents()
        assert "unhealthy_agent" in unhealthy
        assert "healthy_agent" not in unhealthy

    def test_get_healthy_agents(self):
        """Test getting healthy agents list."""
        monitor = HeartbeatMonitor()
        monitor.heartbeat("healthy_agent")
        monitor.register_agent("other_agent")

        healthy = monitor.get_healthy_agents()
        assert "healthy_agent" in healthy
        assert "other_agent" not in healthy

    def test_add_alert_handler(self):
        """Test adding alert handler."""
        monitor = HeartbeatMonitor()
        alerts = []

        def handler(agent_id, message, data):
            alerts.append((agent_id, message))

        monitor.add_alert_handler(handler)
        monitor.register_agent("agent_1")
        monitor._trigger_status_alert(
            "agent_1",
            HeartbeatStatus.HEALTHY,
            HeartbeatStatus.UNHEALTHY,
        )

        assert len(alerts) == 1
        assert alerts[0][0] == "agent_1"

    def test_set_agent_offline(self):
        """Test setting agent offline."""
        monitor = HeartbeatMonitor()
        monitor.heartbeat("agent_1")

        result = monitor.set_agent_offline("agent_1")
        assert result is True

        health = monitor.get_agent_health("agent_1")
        assert health.status == HeartbeatStatus.OFFLINE

    def test_clear_alerts(self):
        """Test clearing alerts."""
        monitor = HeartbeatMonitor()
        monitor.register_agent("agent_1")

        health = monitor.get_agent_health("agent_1")
        health.alerts.append("test alert")

        monitor.clear_alerts("agent_1")
        assert len(health.alerts) == 0

    def test_get_stats(self):
        """Test getting statistics."""
        monitor = HeartbeatMonitor()
        monitor.heartbeat("agent_1")
        monitor.heartbeat("agent_1")

        stats = monitor.get_stats()

        assert stats["total_heartbeats"] == 2
        assert stats["total_agents"] == 1

    def test_reset_stats(self):
        """Test resetting statistics."""
        monitor = HeartbeatMonitor()
        monitor.heartbeat("agent_1")

        monitor.reset_stats()

        stats = monitor.get_stats()
        assert stats["total_heartbeats"] == 0

    def test_status_transitions(self):
        """Test status transitions trigger alerts."""
        monitor = HeartbeatMonitor()
        alert_count = [0]

        def handler(agent_id, message, data):
            alert_count[0] += 1

        monitor.add_alert_handler(handler)
        monitor.register_agent("agent_1")

        # Simulate status change
        monitor._trigger_status_alert(
            "agent_1",
            HeartbeatStatus.HEALTHY,
            HeartbeatStatus.UNHEALTHY,
        )

        assert alert_count[0] == 1
        assert monitor._stats["total_alerts"] >= 1

    def test_thread_safety(self):
        """Test thread safety."""
        import threading

        monitor = HeartbeatMonitor()
        errors = []

        def send_heartbeats():
            try:
                for i in range(10):
                    monitor.heartbeat(f"agent_{threading.current_thread().name}")
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=send_heartbeats, name=f"t{i}") for i in range(3)]

        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0
