"""Ports - Protocol definitions for NEXUS.

Ports define the interface contracts for external service integrations.
Each port is a protocol that adapters must implement.
"""

from .llm_port import LLMPort, Message, MessageRole, Response, ToolCall, ToolResult
from .memory_port import MemoryPort, MemoryEntry

__all__ = [
    # LLM Port
    "LLMPort",
    "Message",
    "MessageRole",
    "Response",
    "ToolCall",
    "ToolResult",
    # Memory Port
    "MemoryPort",
    "MemoryEntry",
]
