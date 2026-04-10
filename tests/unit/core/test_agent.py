"""Unit tests for Agent."""

import pytest
from unittest.mock import AsyncMock, MagicMock

from nexus.core.agent import Agent, AgentLoop, AgentConfig
from nexus.ports.llm_port import Message, MessageRole, Response


@pytest.fixture
def mock_llm():
    """Create mock LLM."""
    llm = MagicMock()
    llm.chat = AsyncMock(
        return_value=Response(
            content="Hello!",
            tool_calls=[],
            usage={"input_tokens": 10, "output_tokens": 5},
        )
    )
    return llm


@pytest.fixture
def agent_config():
    """Create agent config."""
    return AgentConfig(
        max_iterations=5,
        system_prompt="You are a helpful assistant.",
    )


def test_agent_initialization(mock_llm, agent_config):
    """Test agent initialization."""
    agent = Agent(
        llm_port=mock_llm,
        name="test_agent",
        config=agent_config,
    )

    assert agent.name == "test_agent"
    assert agent.config.max_iterations == 5


@pytest.mark.asyncio
async def test_agent_chat(mock_llm, agent_config):
    """Test agent chat."""
    agent = Agent(llm_port=mock_llm, config=agent_config)

    response = await agent.chat("Hello!")

    assert response == "Hello!"
    mock_llm.chat.assert_called_once()


@pytest.mark.asyncio
async def test_agent_get_status(mock_llm, agent_config):
    """Test agent status."""
    agent = Agent(llm_port=mock_llm, name="test", config=agent_config)

    status = agent.get_status()

    assert status["name"] == "test"
    assert "state" in status
    assert "iteration" in status


def test_agent_loop_initialization(mock_llm, agent_config):
    """Test agent loop initialization."""
    loop = AgentLoop(llm_port=mock_llm, config=agent_config)

    assert loop.config.max_iterations == 5
    assert loop._state.value == "idle"


@pytest.mark.asyncio
async def test_agent_loop_run(mock_llm, agent_config):
    """Test agent loop run."""
    loop = AgentLoop(llm_port=mock_llm, config=agent_config)

    response = await loop.run("Hello!")

    assert response.content == "Hello!"
    assert loop._state.value == "completed"


@pytest.mark.asyncio
async def test_agent_loop_with_tools(mock_llm, agent_config):
    """Test agent loop with tool calls."""
    mock_llm.chat = AsyncMock(
        return_value=Response(
            content="I'll use a tool.",
            tool_calls=[],
            usage={"input_tokens": 10, "output_tokens": 5},
        )
    )

    agent_config.tools = [{"type": "function", "function": {"name": "echo"}}]

    loop = AgentLoop(llm_port=mock_llm, config=agent_config)
    response = await loop.run("Use a tool")

    assert response.content == "I'll use a tool."


def test_agent_get_state_dict(mock_llm, agent_config):
    """Test getting serializable state."""
    loop = AgentLoop(llm_port=mock_llm, config=agent_config)

    state = loop.get_state_dict()

    assert "state" in state
    assert "messages" in state
    assert "iteration" in state
