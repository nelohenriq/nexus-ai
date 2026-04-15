"""Unit tests for Agent Registry."""

import pytest
import time
from nexus.multiagent.registry import (
    AgentRegistry,
    AgentMetadata,
    AgentStatus,
    RegistryStats,
)


class TestAgentRegistry:
    """Tests for AgentRegistry."""

    def test_register_agent(self):
        """Test agent registration."""
        registry = AgentRegistry()
        metadata = registry.register(
            agent_id="agent1",
            name="Test Agent",
            capabilities=["chat", "code"],
            model="gpt-4",
        )

        assert metadata.agent_id == "agent1"
        assert metadata.name == "Test Agent"
        assert "chat" in metadata.capabilities
        assert metadata.status == AgentStatus.ACTIVE

    def test_unregister_agent(self):
        """Test agent unregistration."""
        registry = AgentRegistry()
        registry.register("agent1", "Test")

        result = registry.unregister("agent1")
        assert result is True

        result = registry.unregister("nonexistent")
        assert result is False

    def test_get_agent(self):
        """Test getting agent metadata."""
        registry = AgentRegistry()
        registry.register("agent1", "Test")

        metadata = registry.get("agent1")
        assert metadata is not None
        assert metadata.agent_id == "agent1"

        metadata = registry.get("nonexistent")
        assert metadata is None

    def test_find_by_capability(self):
        """Test finding agents by capability."""
        registry = AgentRegistry()
        registry.register("agent1", "Agent 1", capabilities=["chat", "code"])
        registry.register("agent2", "Agent 2", capabilities=["chat", "search"])
        registry.register("agent3", "Agent 3", capabilities=["code"])

        agents = registry.find_by_capability("chat")
        assert len(agents) == 2

        agents = registry.find_by_capability("code")
        assert len(agents) == 2

        agents = registry.find_by_capability("nonexistent")
        assert len(agents) == 0

    def test_find_by_capabilities(self):
        """Test finding agents with all capabilities."""
        registry = AgentRegistry()
        registry.register("agent1", "Agent 1", capabilities=["chat", "code", "search"])
        registry.register("agent2", "Agent 2", capabilities=["chat", "search"])

        agents = registry.find_by_capabilities(["chat", "code"])
        assert len(agents) == 1
        assert agents[0].agent_id == "agent1"

    def test_find_available(self):
        """Test finding available agents."""
        registry = AgentRegistry()
        registry.register("agent1", "Agent 1", capabilities=["chat"])
        registry.register("agent2", "Agent 2", capabilities=["chat"])
        registry.update_status("agent2", AgentStatus.BUSY)
        registry.register("agent3", "Agent 3", capabilities=["chat"])
        registry.update_status("agent3", AgentStatus.OFFLINE)

        available = registry.find_available("chat")
        agent_ids = [a.agent_id for a in available]
        assert "agent1" in agent_ids
        assert "agent2" not in agent_ids
        assert "agent3" not in agent_ids

    def test_update_status(self):
        """Test updating agent status."""
        registry = AgentRegistry()
        registry.register("agent1", "Test")

        result = registry.update_status("agent1", AgentStatus.BUSY)
        assert result is True

        metadata = registry.get("agent1")
        assert metadata.status == AgentStatus.BUSY

        result = registry.update_status("nonexistent", AgentStatus.BUSY)
        assert result is False

    def test_heartbeat(self):
        """Test heartbeat recording."""
        registry = AgentRegistry()
        registry.register("agent1", "Test")

        before = registry.get("agent1").last_heartbeat
        time.sleep(0.01)
        result = registry.heartbeat("agent1")
        assert result is True

        after = registry.get("agent1").last_heartbeat
        assert after > before

    def test_check_timeouts(self):
        """Test timeout detection."""
        registry = AgentRegistry(heartbeat_timeout=0.01)
        registry.register("agent1", "Test")

        time.sleep(0.02)
        timed_out = registry.check_timeouts()
        assert "agent1" in timed_out

        metadata = registry.get("agent1")
        assert metadata.status == AgentStatus.OFFLINE

    def test_get_stats(self):
        """Test getting registry statistics."""
        registry = AgentRegistry()
        registry.register("agent1", "Agent 1")
        registry.register("agent2", "Agent 2")
        registry.update_status("agent2", AgentStatus.BUSY)
        registry.register("agent3", "Agent 3")
        registry.update_status("agent3", AgentStatus.OFFLINE)

        stats = registry.get_stats()
        assert stats.total_agents == 3
        assert stats.active_agents == 1
        assert stats.busy_agents == 1
        assert stats.offline_agents == 1

    def test_callback_on_register(self):
        """Test registration callback."""
        registry = AgentRegistry()
        called = []

        def callback(metadata):
            called.append(metadata.agent_id)

        registry.on_register(callback)
        registry.register("agent1", "Test")

        assert "agent1" in called

    def test_callback_on_unregister(self):
        """Test unregistration callback."""
        registry = AgentRegistry()
        called = []

        def callback(metadata):
            called.append(metadata.agent_id)

        registry.on_unregister(callback)
        registry.register("agent1", "Test")
        registry.unregister("agent1")

        assert "agent1" in called

    def test_update_stats(self):
        """Test updating agent statistics."""
        registry = AgentRegistry()
        registry.register("agent1", "Test")

        result = registry.update_stats("agent1", {"tasks_completed": 5})
        assert result is True

        metadata = registry.get("agent1")
        assert metadata.stats["tasks_completed"] == 5

    def test_thread_safety(self):
        """Test thread-safe operations."""
        import threading

        registry = AgentRegistry()
        errors = []

        def register_agents(start, count):
            try:
                for i in range(count):
                    registry.register(f"agent_{start + i}", f"Agent {start + i}")
            except Exception as e:
                errors.append(e)

        threads = [
            threading.Thread(target=register_agents, args=(0, 50)),
            threading.Thread(target=register_agents, args=(50, 50)),
        ]

        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0
        assert len(registry.list_all()) == 100

    def test_select_best_agent(self):
        """Test selecting best agent."""
        registry = AgentRegistry()
        registry.register("agent1", "Agent 1", capabilities=["chat"])
        registry.register("agent2", "Agent 2", capabilities=["chat"])

        selected = registry.select_best("chat", strategy="least_busy")
        assert selected is not None
        assert selected.agent_id in ("agent1", "agent2")

    def test_clear_registry(self):
        """Test clearing registry."""
        registry = AgentRegistry()
        registry.register("agent1", "Test")
        registry.register("agent2", "Test")

        registry.clear()
        assert len(registry.list_all()) == 0
