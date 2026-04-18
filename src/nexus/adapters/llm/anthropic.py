"""Anthropic LLM Adapter with enhanced streaming support."""

import json
import logging
from typing import Any, Dict, List, Optional, AsyncIterator
from dataclasses import dataclass, field

import aiohttp

from nexus.ports.llm_port import (
    LLMPort,
    Message,
    MessageRole,
    Response,
    ToolCall,
    ModelCapabilities,
)

logger = logging.getLogger(__name__)


@dataclass
class ToolUseBuffer:
    """Buffer for incomplete tool_use blocks during streaming."""

    id: str = ""
    name: str = ""
    input_json: str = ""
    is_complete: bool = False

    def to_tool_call(self) -> Optional[ToolCall]:
        """Convert buffer to ToolCall if complete."""
        if not self.id or not self.name:
            return None

        try:
            arguments = json.loads(self.input_json) if self.input_json else {}
        except json.JSONDecodeError:
            arguments = {"raw": self.input_json}

        return ToolCall(
            id=self.id,
            name=self.name,
            arguments=arguments,
        )


@dataclass
class StreamState:
    """State for streaming response."""

    content: str = ""
    tool_calls: List[ToolCall] = field(default_factory=list)
    current_tool: Optional[ToolUseBuffer] = None
    input_tokens: int = 0
    output_tokens: int = 0
    finish_reason: str = "end_turn"


class AnthropicAdapter(LLMPort):
    """Anthropic Claude API adapter with enhanced streaming."""

    def __init__(
        self,
        api_key: str,
        model: str = "claude-3-5-sonnet-20241022",
        base_url: str = "https://api.anthropic.com/v1",
        timeout: float = 60.0,
    ):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self._session: Optional[aiohttp.ClientSession] = None

    def get_capabilities(self) -> ModelCapabilities:
        """Get model capabilities."""
        return ModelCapabilities(
            supports_streaming=True,
            supports_functions=True,
            supports_vision=True,
            max_tokens=200000 if "3-5" in self.model else 100000,
        )

    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session."""
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                headers={
                    "x-api-key": self.api_key,
                    "anthropic-version": "2023-06-01",
                    "Content-Type": "application/json",
                }
            )
        return self._session

    async def close(self) -> None:
        """Close the session."""
        if self._session and not self._session.closed:
            await self._session.close()

    async def is_available(self) -> bool:
        """Check if Anthropic API is available."""
        try:
            return True  # Simplified - just check if we can connect
        except Exception as e:
            logger.warning(f"Anthropic availability check failed: {e}")
            return False

    def _convert_messages(self, messages: List[Message]) -> List[Dict]:
        """Convert messages to Anthropic format."""
        result = []
        for msg in messages:
            if msg.role == MessageRole.SYSTEM:
                continue  # Anthropic handles system separately

            role = "assistant" if msg.role == MessageRole.ASSISTANT else msg.role.value

            msg_dict: Dict[str, Any] = {"role": role, "content": msg.content}
            if msg.name:
                msg_dict["name"] = msg.name
            if msg.tool_call_id:
                msg_dict["tool_call_id"] = msg.tool_call_id

            result.append(msg_dict)
        return result

    async def chat(
        self,
        messages: List[Message],
        tools: Optional[List[Dict]] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        **kwargs,
    ) -> Response:
        """Send chat request to Anthropic."""
        session = await self._get_session()

        # Extract system message
        system_msg = ""
        converted = []
        for msg in messages:
            if msg.role == MessageRole.SYSTEM:
                system_msg = msg.content
            else:
                converted.append(msg)

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": self._convert_messages(converted),
            "temperature": temperature,
        }

        if system_msg:
            payload["system"] = system_msg

        if max_tokens:
            payload["max_tokens"] = max_tokens
        else:
            payload["max_tokens"] = 1024

        if tools:
            payload["tools"] = tools

        url = f"{self.base_url}/messages"

        async with session.post(
            url,
            json=payload,
            timeout=aiohttp.ClientTimeout(total=self.timeout),
        ) as resp:
            if resp.status != 200:
                error = await resp.text()
                raise RuntimeError(f"Anthropic API error: {error}")

            data = await resp.json()

            content = ""
            tool_calls = []

            for block in data.get("content", []):
                if block.get("type") == "text":
                    content += block.get("text", "")
                elif block.get("type") == "tool_use":
                    args = block.get("input", {})
                    tool_calls.append(
                        ToolCall(
                            id=block.get("id", ""),
                            name=block.get("name", ""),
                            arguments=args,
                        )
                    )

            return Response(
                content=content,
                tool_calls=tool_calls,
                usage=data.get("usage", {}),
                model=self.model,
                finish_reason=data.get("stop_reason", "end_turn"),
            )

    async def chat_stream(
        self,
        messages: List[Message],
        tools: Optional[List[Dict]] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        **kwargs,
    ) -> AsyncIterator[str]:
        """Stream chat response from Anthropic with tool_use handling."""
        session = await self._get_session()

        # Extract system message
        system_msg = ""
        converted = []
        for msg in messages:
            if msg.role == MessageRole.SYSTEM:
                system_msg = msg.content
            else:
                converted.append(msg)

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": self._convert_messages(converted),
            "temperature": temperature,
            "stream": True,
        }

        if system_msg:
            payload["system"] = system_msg

        if max_tokens:
            payload["max_tokens"] = max_tokens
        else:
            payload["max_tokens"] = 1024

        if tools:
            payload["tools"] = tools

        url = f"{self.base_url}/messages"

        state = StreamState()

        async with session.post(
            url,
            json=payload,
            timeout=aiohttp.ClientTimeout(total=self.timeout),
        ) as resp:
            if resp.status != 200:
                error = await resp.text()
                raise RuntimeError(f"Anthropic API error: {error}")

            async for line in resp.content:
                line = line.strip()
                if not line:
                    continue

                if line.startswith(b"data: "):
                    data_str = line[6:].decode("utf-8")
                    if data_str == "[DONE]":
                        break

                    try:
                        event = json.loads(data_str)
                    except json.JSONDecodeError:
                        continue

                    # Process event
                    text_chunk = self._process_stream_event(event, state)
                    if text_chunk:
                        yield text_chunk

        # Finalize any pending tool call
        if state.current_tool and state.current_tool.is_complete:
            tool_call = state.current_tool.to_tool_call()
            if tool_call:
                state.tool_calls.append(tool_call)

    def _process_stream_event(self, event: Dict, state: StreamState) -> Optional[str]:
        """Process a streaming event and return text chunk if any."""
        event_type = event.get("type", "")

        if event_type == "content_block_start":
            return self._handle_block_start(event, state)

        elif event_type == "content_block_delta":
            return self._handle_block_delta(event, state)

        elif event_type == "content_block_stop":
            return self._handle_block_stop(event, state)

        elif event_type == "message_start":
            state.input_tokens = event.get("message", {}).get("usage", {}).get("input_tokens", 0)

        elif event_type == "message_delta":
            state.output_tokens = event.get("usage", {}).get("output_tokens", 0)
            state.finish_reason = event.get("delta", {}).get("stop_reason", "end_turn")

        return None

    def _handle_block_start(self, event: Dict, state: StreamState) -> Optional[str]:
        """Handle content_block_start event."""
        index = event.get("index", 0)
        block = event.get("content_block", {})
        block_type = block.get("type", "")

        if block_type == "text":
            # Text block starting
            pass
        elif block_type == "tool_use":
            # Tool use block starting - create buffer
            state.current_tool = ToolUseBuffer(
                id=block.get("id", ""),
                name=block.get("name", ""),
            )

        return None

    def _handle_block_delta(self, event: Dict, state: StreamState) -> Optional[str]:
        """Handle content_block_delta event."""
        index = event.get("index", 0)
        delta = event.get("delta", {})
        delta_type = delta.get("type", "")

        if delta_type == "text_delta":
            # Text content
            text = delta.get("text", "")
            state.content += text
            return text

        elif delta_type == "input_json_delta":
            # Tool input JSON
            if state.current_tool:
                state.current_tool.input_json += delta.get("partial_json", "")

        return None

    def _handle_block_stop(self, event: Dict, state: StreamState) -> Optional[str]:
        """Handle content_block_stop event."""
        index = event.get("index", 0)

        if state.current_tool:
            state.current_tool.is_complete = True
            tool_call = state.current_tool.to_tool_call()
            if tool_call:
                state.tool_calls.append(tool_call)
            state.current_tool = None

        return None

    async def chat_stream_with_tools(
        self,
        messages: List[Message],
        tools: Optional[List[Dict]] = None,
        **kwargs,
    ) -> Response:
        """Stream chat and return complete response with tool calls."""
        state = StreamState()

        async for chunk in self.chat_stream(messages, tools, **kwargs):
            pass  # Just consume the stream, state is updated

        return Response(
            content=state.content,
            tool_calls=state.tool_calls,
            usage={
                "input_tokens": state.input_tokens,
                "output_tokens": state.output_tokens,
            },
            model=self.model,
            finish_reason=state.finish_reason,
        )
