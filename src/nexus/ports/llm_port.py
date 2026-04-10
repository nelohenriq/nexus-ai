"""LLM Port - Protocol for LLM adapters."""

from typing import Any, AsyncIterator, Dict, List, Optional
from dataclasses import dataclass, field
from enum import Enum


class MessageRole(Enum):
    """Message role."""

    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


@dataclass
class Message:
    """A message in a conversation."""

    role: MessageRole
    content: str
    name: Optional[str] = None
    tool_call_id: Optional[str] = None


@dataclass
class ToolCall:
    """A tool call from the model."""

    id: str
    name: str
    arguments: dict


@dataclass
class ToolResult:
    """Result from a tool execution."""

    tool_call_id: str
    content: str
    is_error: bool = False


@dataclass
class Response:
    """Response from LLM."""

    content: str
    tool_calls: List[ToolCall] = field(default_factory=list)
    usage: Dict[str, int] = field(default_factory=dict)
    model: str = ""
    finish_reason: str = "stop"


@dataclass
class ModelCapabilities:
    """Model capabilities."""

    supports_streaming: bool = True
    supports_functions: bool = True
    supports_vision: bool = False
    max_tokens: int = 4096


class LLMPort:
    """Port protocol for LLM adapters."""

    async def chat(
        self,
        messages: List[Message],
        tools: Optional[List[Dict]] = None,
        **kwargs,
    ) -> Response:
        """Send a chat request."""
        raise NotImplementedError

    async def chat_stream(
        self,
        messages: List[Message],
        tools: Optional[List[Dict]] = None,
        **kwargs,
    ) -> AsyncIterator[str]:
        """Stream chat response."""
        raise NotImplementedError

    async def is_available(self) -> bool:
        """Check if LLM is available."""
        raise NotImplementedError

    def get_capabilities(self) -> ModelCapabilities:
        """Get model capabilities."""
        raise NotImplementedError
