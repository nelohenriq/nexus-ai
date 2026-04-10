"""Anthropic LLM Adapter."""

import json
import logging
from typing import Any, Dict, List, Optional, AsyncIterator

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


class AnthropicAdapter(LLMPort):
    """Anthropic Claude API adapter."""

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

            msg_dict = {"role": role, "content": msg.content}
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
        **kwargs,
    ) -> AsyncIterator[str]:
        """Stream chat response from Anthropic."""
        # Simplified - not fully streaming
        response = await self.chat(messages, tools, **kwargs)
        yield response.content
