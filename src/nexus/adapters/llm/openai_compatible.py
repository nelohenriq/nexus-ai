"""OpenAI Compatible LLM Adapter."""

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


class OpenAICompatibleAdapter(LLMPort):
    """OpenAI-compatible API adapter (for NVIDIA, LocalAI, vLLM, etc.)."""

    def __init__(
        self,
        api_key: str = "dummy",
        base_url: str = "http://localhost:8000/v1",
        model: str = "gpt-3.5-turbo",
        timeout: float = 60.0,
    ):
        self.api_key = api_key
        self.base_url = (base_url or "http://localhost:8000/v1").rstrip("/")
        self.model = model
        self.timeout = timeout
        self._session: Optional[aiohttp.ClientSession] = None

    def get_capabilities(self) -> ModelCapabilities:
        """Get model capabilities."""
        return ModelCapabilities(
            supports_streaming=True,
            supports_functions=True,
            supports_vision=False,
            max_tokens=4096,
        )

    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session."""
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                }
            )
        return self._session

    async def close(self) -> None:
        """Close the session."""
        if self._session and not self._session.closed:
            await self._session.close()

    async def is_available(self) -> bool:
        """Check if the API is available."""
        try:
            session = await self._get_session()
            async with session.get(
                f"{self.base_url}/models",
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                return resp.status == 200
        except Exception as e:
            logger.warning(f"OpenAI-compatible availability check failed: {e}")
            return False

    def _convert_messages(self, messages: List[Message]) -> List[Dict]:
        """Convert messages to OpenAI format."""
        result = []
        for msg in messages:
            role = msg.role.value
            if msg.role == MessageRole.TOOL:
                role = "tool"
                result.append(
                    {
                        "role": role,
                        "content": msg.content,
                        "tool_call_id": msg.tool_call_id,
                    }
                )
            else:
                result.append({"role": role, "content": msg.content})
                if msg.name:
                    result[-1]["name"] = msg.name
        return result

    async def chat(
        self,
        messages: List[Message],
        tools: Optional[List[Dict]] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        **kwargs,
    ) -> Response:
        """Send chat request."""
        session = await self._get_session()

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": self._convert_messages(messages),
            "temperature": temperature,
        }

        if max_tokens:
            payload["max_tokens"] = max_tokens

        if tools:
            payload["tools"] = tools

        url = f"{self.base_url}/chat/completions"

        async with session.post(
            url,
            json=payload,
            timeout=aiohttp.ClientTimeout(total=self.timeout),
        ) as resp:
            if resp.status != 200:
                error = await resp.text()
                raise RuntimeError(f"API error: {error}")

            data = await resp.json()

            choice = data["choices"][0]
            msg = choice["message"]

            tool_calls = []
            if "tool_calls" in msg:
                for tc in msg["tool_calls"]:
                    args = tc.get("function", {}).get("arguments", {})
                    if isinstance(args, str):
                        try:
                            args = json.loads(args)
                        except json.JSONDecodeError:
                            args = {"raw": args}

                    tool_calls.append(
                        ToolCall(
                            id=tc.get("id", ""),
                            name=tc["function"]["name"],
                            arguments=args,
                        )
                    )

            return Response(
                content=msg.get("content") or "",
                tool_calls=tool_calls,
                usage=data.get("usage", {}),
                model=self.model,
                finish_reason=choice.get("finish_reason", "stop"),
            )

    async def chat_stream(
        self,
        messages: List[Message],
        tools: Optional[List[Dict]] = None,
        **kwargs,
    ) -> AsyncIterator[str]:
        """Stream chat response."""
        session = await self._get_session()

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": self._convert_messages(messages),
            "stream": True,
        }

        if tools:
            payload["tools"] = tools

        url = f"{self.base_url}/chat/completions"

        async with session.post(
            url,
            json=payload,
            timeout=aiohttp.ClientTimeout(total=self.timeout),
        ) as resp:
            if resp.status != 200:
                error = await resp.text()
                raise RuntimeError(f"API error: {error}")

            async for line in resp.content:
                if line:
                    line = line.decode("utf-8")
                    if line.startswith("data: "):
                        data = line[6:]
                        if data == "[DONE]":
                            break
                        try:
                            chunk = json.loads(data)
                            if "choices" in chunk:
                                delta = chunk["choices"][0].get("delta", {})
                                if "content" in delta:
                                    yield delta["content"]
                        except json.JSONDecodeError:
                            continue
