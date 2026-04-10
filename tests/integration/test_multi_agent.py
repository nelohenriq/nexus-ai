"""Integration tests for multi-agent scenarios."""

import pytest
from unittest.mock import AsyncMock, MagicMock

from nexus.core.hierarchy import (
    AgentHierarchy,
    AgentRole,
    DelegationRequest,
    DelegationTask,
    DelegationResult,
    DelegationProtocol,
    KnowledgeGraph,
    SemanticSearch,
    StateManager,
)


@pytest.mark.integration
class TestMultiAgent:
    """Integration tests for multi-agent scenarios."""

    @pytest.mark.asyncio
    async def test_delegation_flow(self):
        """Test task delegation from superior to subordinate."""
        hierarchy = AgentHierarchy()

        hierarchy.add_agent(
            agent_id="manager",
            name="Manager",
            model="gpt-4",
            role=AgentRole.SUPERIOR,
            capabilities=["coordination"],
        )

        hierarchy.add_agent(
            agent_id="worker",
            name="Worker",
            model="gpt-3.5",
            role=AgentRole.SUBORDINATE,
            capabilities=["execution"],
            parent_id="manager",
        )

        request = DelegationTask(
            task="Process data",
            context={"input": "test"},
            required_capabilities=["execution"],
        )

        result = await hierarchy.delegate_task("manager", request)

        assert result.success is True
        assert result.agent_id == "worker"

    @pytest.mark.asyncio
    async def test_result_aggregation(self):
        """Test aggregating results from multiple subordinates."""
        hierarchy = AgentHierarchy()

        hierarchy.add_agent("supervisor", "Supervisor", "gpt-4")

        hierarchy.add_agent("worker1", "Worker1", "gpt-3.5", parent_id="supervisor")
        hierarchy.add_agent("worker2", "Worker2", "gpt-3.5", parent_id="supervisor")

        from nexus.core.hierarchy import DelegationResult

        results = [
            DelegationResult(success=True, result="Result 1", agent_id="worker1"),
            DelegationResult(success=True, result="Result 2", agent_id="worker2"),
        ]

        protocol = DelegationProtocol(hierarchy)
        merged = await protocol.aggregate_results(results, "merge")

        assert merged["success_count"] == 2
        assert merged["failure_count"] == 0


@pytest.mark.integration
class TestKnowledgeGraph:
    """Integration tests for knowledge graph."""

    @pytest.mark.asyncio
    async def test_entity_and_relationship(self):
        """Test adding entities and relationships."""
        graph = KnowledgeGraph()

        await graph.add_entity("person1", "Person", {"name": "Alice"})
        await graph.add_entity("person2", "Person", {"name": "Bob"})

        await graph.add_relationship(
            "rel1",
            "person1",
            "person2",
            "knows",
        )

        entity = await graph.get_entity("person1")
        assert entity is not None
        assert entity["properties"]["name"] == "Alice"

    @pytest.mark.asyncio
    async def test_find_paths(self):
        """Test finding paths between entities."""
        graph = KnowledgeGraph()

        await graph.add_entity("a", "Node", {})
        await graph.add_entity("b", "Node", {})
        await graph.add_entity("c", "Node", {})

        await graph.add_relationship("r1", "a", "b", "link")
        await graph.add_relationship("r2", "b", "c", "link")

        paths = await graph.find_paths("a", "c", max_depth=3)

        assert len(paths) > 0
        assert "a" in paths[0]
        assert "c" in paths[0]


@pytest.mark.integration
class TestSemanticSearch:
    """Integration tests for semantic search."""

    @pytest.mark.asyncio
    async def test_index_and_search(self):
        """Test indexing and searching documents."""
        search = SemanticSearch()

        await search.index_document("doc1", "Python is a programming language")
        await search.index_document("doc2", "JavaScript is for web development")
        await search.index_document("doc3", "Machine learning with Python")

        results = await search.search("Python programming")

        assert len(results) > 0
        assert results[0]["score"] > 0


@pytest.mark.integration
class TestStateManager:
    """Integration tests for state management."""

    @pytest.mark.asyncio
    async def test_versioning(self):
        """Test state versioning."""
        import tempfile
        import shutil

        temp_dir = tempfile.mkdtemp()

        try:
            manager = StateManager(storage_path=temp_dir)

            await manager.save_state("agent1", {"key": "value1"})
            await manager.save_state("agent1", {"key": "value2"})
            await manager.save_state("agent1", {"key": "value3"})

            versions = await manager.list_versions("agent1")

            assert len(versions) == 3

            state = await manager.load_state("agent1")
            assert state["key"] == "value3"

        finally:
            shutil.rmtree(temp_dir)

    @pytest.mark.asyncio
    async def test_state_diff(self):
        """Test diff between versions."""
        import tempfile
        import shutil

        temp_dir = tempfile.mkdtemp()

        try:
            manager = StateManager(storage_path=temp_dir)

            await manager.save_state("agent1", {"a": 1, "b": 2})
            await manager.save_state("agent1", {"a": 1, "b": 3, "c": 4})

            diff = await manager.diff_states("agent1", 0, 1)

            assert "changed" in diff
            assert diff["changed"]["b"]["old"] == 2
            assert diff["changed"]["b"]["new"] == 3
            assert "added" in diff
            assert "c" in diff["added"]

        finally:
            shutil.rmtree(temp_dir)
