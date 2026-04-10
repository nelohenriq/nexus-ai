"""Ollama LLM Adapter."""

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


class OllamaAdapter(LLMPort):
    """Ollama local LLM adapter."""

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        model: str = "llama3.2",
        timeout: float = 120.0,
    ):
        self.base_url = base_url.rstrip("/")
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
            self._session = aiohttp.ClientSession()
        return self._session

    async def close(self) -> None:
        """Close the session."""
        if self._session and not self._session.closed:
            await self._session.close()

    async def is_available(self) -> bool:
        """Check if Ollama is running."""
        try:
            session = await self._get_session()
            async with session.get(
                f"{self.base_url}/api/tags",
                timeout=aiohttp.ClientTimeout(total=5),
            ) as resp:
                return resp.status == 200
        except Exception as e:
            logger.warning(f"Ollama availability check failed: {e}")
            return False

    def _convert_messages(self, messages: List[Message]) -> List[Dict]:
        """Convert messages to Ollama format."""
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
        return result

    async def chat(
        self,
        messages: List[Message],
        tools: Optional[List[Dict]] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        **kwargs,
    ) -> Response:
        """Send chat request to Ollama."""
        session = await self._get_session()

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": self._convert_messages(messages),
            "stream": False,
        }

        if temperature != 0.7:
            payload["options"] = {"temperature": temperature}
        if max_tokens:
            if "options" not in payload:
                payload["options"] = {}
            payload["options"]["num_predict"] = max_tokens
        if tools:
            payload["tools"] = tools

        url = f"{self.base_url}/api/chat"

        async with session.post(
            url,
            json=payload,
            timeout=aiohttp.ClientTimeout(total=self.timeout),
        ) as resp:
            if resp.status != 200:
                error = await resp.text()
                raise RuntimeError(f"Ollama API error: {error}")

            response = await resp.json()

            content = response.get("message", {}).get("content", "")

            tool_calls = []
            if "tool_calls" in response.get("message", {}):
                for tc in response["message"]["tool_calls"]:
                    args = tc.get("function", {}).get("arguments", {})
                    if isinstance(args, str):
                        try:
                            args = json.loads(args)
                        except json.JSONDecodeError:
                            args = {"raw": args}

                    tool_calls.append(
                        ToolCall(
                            id=tc.get("id", ""),
                            name=tc.get("function", {}).get("name", ""),
                            arguments=args,
                        )
                    )

            return Response(
                content=content,
                tool_calls=tool_calls,
                usage={
                    "input_tokens": response.get("prompt_eval_count", 0),
                    "output_tokens": response.get("eval_count", 0),
                },
                model=self.model,
                finish_reason=response.get("done", True) and "stop" or "length",
            )

    async def chat_stream(
        self,
        messages: List[Message],
        tools: Optional[List[Dict]] = None,
        **kwargs,
    ) -> AsyncIterator[str]:
        """Stream chat response from Ollama."""
        session = await self._get_session()

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": self._convert_messages(messages),
            "stream": True,
        }

        if tools:
            payload["tools"] = tools

        url = f"{self.base_url}/api/chat"

        async with session.post(
            url,
            json=payload,
            timeout=aiohttp.ClientTimeout(total=self.timeout),
        ) as resp:
            if resp.status != 200:
                error = await resp.text()
                raise RuntimeError(f"Ollama API error: {error}")

            async for line in resp.content:
                if line:
                    try:
                        chunk = json.loads(line.decode("utf-8"))
                        if "message" in chunk:
                            content = chunk["message"].get("content", "")
                            if content:
                                yield content
                    except (json.JSONDecodeError, UnicodeDecodeError):
                        continue
