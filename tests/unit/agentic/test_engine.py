"""Tests for agentic capabilities."""

import pytest
from unittest.mock import AsyncMock, MagicMock

from nexus.agentic.engine import (
    Task,
    Plan,
    PlanStatus,
    AutonomousPlanner,
    SelfCritique,
    MemoryConsolidator,
    MultiAgentProtocol,
    FeedbackLearner,
    AgenticEngine,
)


class TestTaskPlan:
    """Test task and plan structures."""

    def test_task_creation(self):
        task = Task(id="t1", description="Test task")
        assert task.id == "t1"
        assert task.status == PlanStatus.PENDING

    def test_plan_task_management(self):
        plan = Plan(id="p1", goal="Test goal")
        plan.tasks = [
            Task(id="t1", description="Task 1", dependencies=[]),
            Task(id="t2", description="Task 2", dependencies=["t1"]),
        ]

        assert len(plan.tasks) == 2
        assert not plan.is_complete()

        plan.tasks[0].status = PlanStatus.COMPLETED
        next_task = plan.get_next_task()
        assert next_task.id == "t2"

    def test_task_with_dependencies(self):
        task = Task(id="t2", description="Task 2", dependencies=["t1"])
        assert "t1" in task.dependencies


class TestAutonomousPlanner:
    """Test autonomous planning."""

    @pytest.mark.asyncio
    async def test_create_plan_fallback(self):
        mock_llm = MagicMock()
        mock_llm.chat = AsyncMock(side_effect=Exception("API Error"))

        planner = AutonomousPlanner(mock_llm)
        plan = await planner.create_plan("Test goal")

        assert plan.goal == "Test goal"
        assert len(plan.tasks) == 1
        assert plan.tasks[0].id == "main"


class TestMultiAgentProtocol:
    """Test multi-agent protocols."""

    @pytest.mark.asyncio
    async def test_register_agent(self):
        protocol = MultiAgentProtocol()

        mock_agent = MagicMock()
        protocol.register_agent("agent1", mock_agent)

        assert "agent1" in protocol.agents
        assert "agent1" in protocol.messages

    @pytest.mark.asyncio
    async def test_send_message(self):
        protocol = MultiAgentProtocol()

        mock_agent = MagicMock()
        protocol.register_agent("sender", mock_agent)
        protocol.register_agent("receiver", mock_agent)

        await protocol.send_message("sender", "receiver", "Hello")

        messages = protocol.get_messages("receiver")
        assert len(messages) == 1
        assert messages[0]["content"] == "Hello"

    @pytest.mark.asyncio
    async def test_broadcast(self):
        protocol = MultiAgentProtocol()

        mock_agent = MagicMock()
        protocol.register_agent("sender", mock_agent)
        protocol.register_agent("receiver1", mock_agent)
        protocol.register_agent("receiver2", mock_agent)

        await protocol.broadcast("sender", "Hello all")

        assert len(protocol.get_messages("receiver1")) == 1
        assert len(protocol.get_messages("receiver2")) == 1

    @pytest.mark.asyncio
    async def test_shared_context(self):
        protocol = MultiAgentProtocol()

        await protocol.share_context("key", "value")
        context = protocol.get_shared_context()

        assert context["key"] == "value"


class TestMemoryConsolidator:
    """Test memory consolidation."""

    @pytest.mark.asyncio
    async def test_add_experience(self):
        mock_llm = MagicMock()
        mock_llm.chat = AsyncMock(side_effect=Exception("API Error"))

        memory = MemoryConsolidator(mock_llm)
        await memory.add_experience({"task": "Test", "result": "OK"})

        assert len(memory.working_memory) == 1

    @pytest.mark.asyncio
    async def test_recall(self):
        mock_llm = MagicMock()

        memory = MemoryConsolidator(mock_llm)
        memory.long_term_memory = [{"task": "test task", "result": "ok"}]

        results = await memory.recall("test")
        assert len(results) == 1


class TestFeedbackLearner:
    """Test feedback learning."""

    @pytest.mark.asyncio
    async def test_learn_generates_improvement(self):
        mock_llm = MagicMock()
        mock_response = MagicMock()
        mock_response.content = '{"issue": "slow", "improvement": "optimize", "priority": 8}'
        mock_llm.chat = AsyncMock(return_value=mock_response)

        learner = FeedbackLearner(mock_llm)
        result = await learner.learn("action", "result", "feedback")

        assert result == "optimize"

    @pytest.mark.asyncio
    async def test_generate_guidance(self):
        mock_llm = MagicMock()

        learner = FeedbackLearner(mock_llm)
        learner.improvements = [
            {"improvement": "do it faster", "priority": 8},
            {"improvement": "be more accurate", "priority": 5},
        ]

        guidance = learner.generate_guidance()
        assert "faster" in guidance


class TestAgenticEngine:
    """Test full agentic engine."""

    @pytest.mark.asyncio
    async def test_engine_initialization(self):
        mock_llm = MagicMock()

        engine = AgenticEngine(mock_llm)

        assert engine.planner is not None
        assert engine.critic is not None
        assert engine.memory is not None
        assert engine.protocol is not None
        assert engine.learner is not None
