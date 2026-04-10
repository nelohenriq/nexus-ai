"""Unit tests for OpenAI Adapter."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from nexus.adapters.llm.openai import OpenAIAdapter
from nexus.ports.llm_port import Message, MessageRole, Response


@pytest.fixture
def adapter():
    return OpenAIAdapter(api_key="test-key", model="gpt-4-turbo")


def test_convert_messages(adapter):
    messages = [
        Message(role=MessageRole.SYSTEM, content="You are helpful."),
        Message(role=MessageRole.USER, content="Hello"),
    ]

    result = adapter._convert_messages(messages)

    assert len(result) == 2
    assert result[0]["role"] == "system"
    assert result[0]["content"] == "You are helpful."
    assert result[1]["role"] == "user"
    assert result[1]["content"] == "Hello"


def test_convert_messages_with_tool(adapter):
    messages = [
        Message(
            role=MessageRole.TOOL,
            content="Result: 42",
            tool_call_id="call_123",
        ),
    ]

    result = adapter._convert_messages(messages)

    assert len(result) == 1
    assert result[0]["role"] == "tool"
    assert result[0]["tool_call_id"] == "call_123"


def test_model_capabilities_gpt4turbo(adapter):
    caps = adapter.get_capabilities()

    assert caps.max_tokens == 8192
    assert caps.supports_vision is True
    assert caps.supports_functions is True
    assert caps.supports_streaming is True


def test_model_capabilities_gpt35turbo(adapter):
    adapter.model = "gpt-3.5-turbo"
    caps = adapter.get_capabilities()

    assert caps.max_tokens == 4096
    assert caps.supports_functions is True
    assert caps.supports_vision is False


def test_negotiate_api_version(adapter):
    version = adapter._api_version

    assert version in ["1.0"]
