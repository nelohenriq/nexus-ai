"""Additional LLM Adapters for major AI providers."""

import json
import os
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


class ModelInfo:
    """Information about an available model."""

    def __init__(self, id: str, name: str = None, description: str = None):
        self.id = id
        self.name = name or id
        self.description = description or ""

    def __repr__(self):
        return f"ModelInfo(id={self.id!r}, name={self.name!r})"


async def list_nvidia_models(api_key: Optional[str] = None) -> List[ModelInfo]:
    """List available models from NVIDIA NIM (public endpoint)."""
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(
                "https://integrate.api.nvidia.com/v1/models",
                timeout=aiohttp.ClientTimeout(total=30),
            ) as resp:
                if resp.status != 200:
                    return []
                data = await resp.json()
                models = []
                for m in data.get("data", []):
                    models.append(
                        ModelInfo(
                            id=m.get("id", ""),
                            name=m.get("id", ""),
                        )
                    )
                return models
    except Exception as e:
        logger.warning(f"Failed to fetch NVIDIA models: {e}")
        return []


async def list_openrouter_models(api_key: Optional[str] = None) -> List[ModelInfo]:
    """List available models from OpenRouter."""
    api_key = api_key or os.environ.get("OPENROUTER_API_KEY", "")
    if not api_key:
        return []

    try:
        async with aiohttp.ClientSession(
            headers={
                "Authorization": f"Bearer {api_key}",
                "HTTP-Referer": "https://nexus-ai.dev",
                "X-Title": "NEXUS Framework",
            }
        ) as session:
            async with session.get(
                "https://openrouter.ai/api/v1/models",
                timeout=aiohttp.ClientTimeout(total=30),
            ) as resp:
                if resp.status != 200:
                    return []
                data = await resp.json()
                models = []
                for m in data.get("data", []):
                    models.append(
                        ModelInfo(
                            id=m.get("id", ""),
                            name=m.get("name", ""),
                            description=m.get("description", ""),
                        )
                    )
                return models
    except Exception as e:
        logger.warning(f"Failed to fetch OpenRouter models: {e}")
        return []


async def list_openai_models(api_key: Optional[str] = None) -> List[ModelInfo]:
    """List available models from OpenAI."""
    api_key = api_key or os.environ.get("OPENAI_API_KEY", "")
    if not api_key:
        return []

    try:
        async with aiohttp.ClientSession(headers={"Authorization": f"Bearer {api_key}"}) as session:
            async with session.get(
                "https://api.openai.com/v1/models",
                timeout=aiohttp.ClientTimeout(total=30),
            ) as resp:
                if resp.status != 200:
                    return []
                data = await resp.json()
                models = []
                for m in data.get("data", []):
                    models.append(
                        ModelInfo(
                            id=m.get("id", ""),
                            name=m.get("id", ""),
                        )
                    )
                return models
    except Exception as e:
        logger.warning(f"Failed to fetch OpenAI models: {e}")
        return []


async def list_mistral_models(api_key: Optional[str] = None) -> List[ModelInfo]:
    """List available models from Mistral."""
    api_key = api_key or os.environ.get("MISTRAL_API_KEY", "")
    if not api_key:
        return []

    # Mistral doesn't have a public models endpoint, return known models
    return [
        ModelInfo("mistral-large-latest", "Mistral Large"),
        ModelInfo("mistral-small-latest", "Mistral Small"),
        ModelInfo("mistral-medium-latest", "Mistral Medium"),
        ModelInfo("mistral-tiny", "Mistral Tiny"),
    ]


async def list_cohere_models(api_key: Optional[str] = None) -> List[ModelInfo]:
    """List available models from Cohere."""
    api_key = api_key or os.environ.get("COHERE_API_KEY", "")
    if not api_key:
        return []

    return [
        ModelInfo("command-r-plus", "Command R+"),
        ModelInfo("command-r", "Command R"),
        ModelInfo("command", "Command"),
        ModelInfo("command-light", "Command Light"),
    ]


async def list_together_models(api_key: Optional[str] = None) -> List[ModelInfo]:
    """List available models from Together.ai."""
    api_key = api_key or os.environ.get("TOGETHER_API_KEY", "")
    if not api_key:
        return []

    try:
        async with aiohttp.ClientSession(headers={"Authorization": f"Bearer {api_key}"}) as session:
            async with session.get(
                "https://api.together.xyz/v1/models",
                timeout=aiohttp.ClientTimeout(total=30),
            ) as resp:
                if resp.status != 200:
                    return []
                data = await resp.json()
                models = []
                for m in data.get("data", []):
                    models.append(
                        ModelInfo(
                            id=m.get("id", ""),
                            name=m.get("id", ""),
                        )
                    )
                return models
    except Exception as e:
        logger.warning(f"Failed to fetch Together models: {e}")
        return []


async def list_ollama_models(base_url: str = "http://localhost:11434") -> List[ModelInfo]:
    """List available models from Ollama."""
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{base_url}/api/tags",
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                if resp.status != 200:
                    return []
                data = await resp.json()
                models = []
                for m in data.get("models", []):
                    models.append(
                        ModelInfo(
                            id=m.get("name", ""),
                            name=m.get("name", ""),
                        )
                    )
                return models
    except Exception:
        return []


# Popular model presets for providers without API listing
MODEL_PRESETS = {
    "nvidia": [
        "meta/llama-3.1-405b-instruct",
        "meta/llama-3.1-70b-instruct",
        "meta/llama-3.1-8b-instruct",
        "nvidia/llama-3.1-nemotron-70b-instruct",
        "nvidia/llama-3.1-nemotron-8b-instruct",
        "mistralai/mixtral-8x7b-instruct-v0.1",
        "google/gemma-2-27b-it",
        "google/gemma-2-9b-it",
        "deepseek-ai/DeepSeek-V3",
        "ai21/jamba-1.5-large-instruct",
    ],
    "openrouter": [
        "openai/gpt-4o",
        "openai/gpt-4o-mini",
        "openai/gpt-4-turbo",
        "anthropic/claude-3.5-sonnet",
        "anthropic/claude-3-opus",
        "google/gemini-1.5-pro",
        "google/gemini-1.5-flash",
        "meta-llama/llama-3.1-405b-instruct",
        "meta-llama/llama-3.1-70b-instruct",
        "mistralai/mistral-large",
        "cohere/command-r-plus",
        "anthropic/claude-3-haiku",
    ],
    "openai": [
        "gpt-4o",
        "gpt-4o-mini",
        "gpt-4-turbo",
        "gpt-4",
        "gpt-3.5-turbo",
    ],
    "anthropic": [
        "claude-3.5-sonnet",
        "claude-3-opus",
        "claude-3-sonnet",
        "claude-3-haiku",
    ],
    "google": [
        "gemini-1.5-pro",
        "gemini-1.5-flash",
        "gemini-1.5-flash-8b",
        "gemini-pro",
    ],
    "mistral": [
        "mistral-large-latest",
        "mistral-small-latest",
        "mistral-medium-latest",
        "mistral-tiny",
    ],
    "cohere": [
        "command-r-plus",
        "command-r",
        "command",
        "command-light",
    ],
    "together": [
        "meta-llama/Llama-3.1-405B-Instruct",
        "meta-llama/Llama-3.1-70B-Instruct",
        "meta-llama/Llama-3.1-8B-Instruct",
        "meta-llama/Llama-3-70B-Instruct",
        "mistralai/Mixtral-8x7B-Instruct-v0.1",
        "deepseek-ai/DeepSeek-V3",
        "Qwen/Qwen2-72B-Instruct",
    ],
    "huggingface": [
        "meta-llama/Llama-3.1-405B-Instruct",
        "meta-llama/Llama-3.1-70B-Instruct",
        "meta-llama/Llama-3.1-8B-Instruct",
        "microsoft/Phi-3-mini-4k-instruct",
        "google/gemma-2-9b-it",
    ],
    "qwen": [
        "qwen-plus",
        "qwen-turbo",
        "qwen-long",
        "qwen-max",
    ],
    "moonshot": [
        "moonshot-v1-8k",
        "moonshot-v1-32k",
        "moonshot-v1-128k",
    ],
    "ollama": [],  # Dynamic - fetched from server
}


class NVIDIAAdapter(LLMPort):
    """NVIDIA NIM adapter for hosted AI models."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: str = "https://integrate.api.nvidia.com/v1",
        model: str = "meta/llama-3.1-70b-instruct",
        timeout: float = 120.0,
    ):
        self.api_key = api_key or os.environ.get("NVIDIA_API_KEY", "")
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self._session: Optional[aiohttp.ClientSession] = None

    def get_capabilities(self) -> ModelCapabilities:
        return ModelCapabilities(
            supports_streaming=True,
            supports_functions=True,
            supports_vision=False,
            max_tokens=8192,
        )

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                }
            )
        return self._session

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()

    async def is_available(self) -> bool:
        if not self.api_key:
            return False
        try:
            session = await self._get_session()
            async with session.get(
                f"{self.base_url}/models",
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                return resp.status == 200
        except Exception:
            return False

    def _convert_messages(self, messages: List[Message]) -> List[Dict]:
        result = []
        for msg in messages:
            if msg.role == MessageRole.TOOL:
                result.append(
                    {
                        "role": "tool",
                        "content": msg.content,
                        "tool_call_id": msg.tool_call_id,
                    }
                )
            else:
                item = {"role": msg.role.value, "content": msg.content}
                if msg.name:
                    item["name"] = msg.name
                result.append(item)
        return result

    async def chat(
        self,
        messages: List[Message],
        tools: Optional[List[Dict]] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        **kwargs,
    ) -> Response:
        session = await self._get_session()

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": self._convert_messages(messages),
            "temperature": temperature,
            "stream": False,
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
                raise RuntimeError(f"NVIDIA API error: {error}")

            data = await resp.json()

            choice = data["choices"][0]
            msg = choice["message"]

            tool_calls = []
            if "tool_calls" in msg and msg["tool_calls"]:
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


class GoogleAdapter(LLMPort):
    """Google Gemini API adapter."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "gemini-1.5-pro",
        timeout: float = 60.0,
    ):
        self.api_key = api_key or os.environ.get("GOOGLE_API_KEY", "")
        self.model = model
        self.timeout = timeout
        self._session: Optional[aiohttp.ClientSession] = None
        self.base_url = "https://generativelanguage.googleapis.com/v1beta"

    def get_capabilities(self) -> ModelCapabilities:
        return ModelCapabilities(
            supports_streaming=True,
            supports_functions=False,
            supports_vision=True,
            max_tokens=8192,
        )

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()

    async def is_available(self) -> bool:
        if not self.api_key:
            return False
        return True

    def _convert_messages(self, messages: List[Message]) -> List[Dict]:
        result = []
        for msg in messages:
            role = "user" if msg.role == MessageRole.USER else "model"
            result.append({"role": role, "parts": [{"text": msg.content}]})
        return result

    async def chat(
        self,
        messages: List[Message],
        tools: Optional[List[Dict]] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        **kwargs,
    ) -> Response:
        session = await self._get_session()

        contents = []
        for msg in messages:
            role = "user" if msg.role == MessageRole.USER else "model"
            contents.append({"role": role, "parts": [{"text": msg.content}]})

        payload: Dict[str, Any] = {
            "contents": contents,
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_tokens or 2048,
            },
        }

        url = f"{self.base_url}/models/{self.model}:generateContent?key={self.api_key}"

        async with session.post(
            url,
            json=payload,
            timeout=aiohttp.ClientTimeout(total=self.timeout),
        ) as resp:
            if resp.status != 200:
                error = await resp.text()
                raise RuntimeError(f"Google API error: {error}")

            data = await resp.json()

            content = ""
            if "candidates" in data and data["candidates"]:
                candidate = data["candidates"][0]
                if "content" in candidate and "parts" in candidate["content"]:
                    parts = candidate["content"]["parts"]
                    content = "".join(p.get("text", "") for p in parts)

            return Response(
                content=content,
                tool_calls=[],
                usage={"input_tokens": 0, "output_tokens": 0},
                model=self.model,
                finish_reason="stop",
            )


class MistralAdapter(LLMPort):
    """Mistral AI adapter."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "mistral-large-latest",
        timeout: float = 60.0,
    ):
        self.api_key = api_key or os.environ.get("MISTRAL_API_KEY", "")
        self.model = model
        self.timeout = timeout
        self._session: Optional[aiohttp.ClientSession] = None
        self.base_url = "https://api.mistral.ai/v1"

    def get_capabilities(self) -> ModelCapabilities:
        return ModelCapabilities(
            supports_streaming=True,
            supports_functions=True,
            supports_vision=False,
            max_tokens=8192,
        )

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                }
            )
        return self._session

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()

    async def is_available(self) -> bool:
        return bool(self.api_key)

    async def chat(
        self,
        messages: List[Message],
        tools: Optional[List[Dict]] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        **kwargs,
    ) -> Response:
        session = await self._get_session()

        chat_messages = [{"role": m.role.value, "content": m.content} for m in messages]

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": chat_messages,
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
                raise RuntimeError(f"Mistral API error: {error}")

            data = await resp.json()

            choice = data["choices"][0]
            msg = choice["message"]

            tool_calls = []
            if "tool_calls" in msg and msg["tool_calls"]:
                for tc in msg["tool_calls"]:
                    args = tc.get("arguments", {})
                    if isinstance(args, str):
                        args = json.loads(args)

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


class CohereAdapter(LLMPort):
    """Cohere AI adapter."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "command-r-plus",
        timeout: float = 60.0,
    ):
        self.api_key = api_key or os.environ.get("COHERE_API_KEY", "")
        self.model = model
        self.timeout = timeout
        self._session: Optional[aiohttp.ClientSession] = None
        self.base_url = "https://api.cohere.com/v1"

    def get_capabilities(self) -> ModelCapabilities:
        return ModelCapabilities(
            supports_streaming=True,
            supports_functions=True,
            supports_vision=False,
            max_tokens=4096,
        )

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                }
            )
        return self._session

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()

    async def is_available(self) -> bool:
        return bool(self.api_key)

    async def chat(
        self,
        messages: List[Message],
        tools: Optional[List[Dict]] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        **kwargs,
    ) -> Response:
        session = await self._get_session()

        chat_messages = [{"role": m.role.value, "content": m.content} for m in messages]

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": chat_messages,
            "temperature": temperature,
        }

        if max_tokens:
            payload["max_tokens"] = max_tokens

        url = f"{self.base_url}/chat"

        async with session.post(
            url,
            json=payload,
            timeout=aiohttp.ClientTimeout(total=self.timeout),
        ) as resp:
            if resp.status != 200:
                error = await resp.text()
                raise RuntimeError(f"Cohere API error: {error}")

            data = await resp.json()

            content = data.get("text", "")
            tool_calls = []

            if "tool_calls" in data:
                for tc in data["tool_calls"]:
                    tool_calls.append(
                        ToolCall(
                            id=tc.get("id", ""),
                            name=tc.get("name", ""),
                            arguments=tc.get("parameters", {}),
                        )
                    )

            return Response(
                content=content,
                tool_calls=[],
                usage={"input_tokens": 0, "output_tokens": 0},
                model=self.model,
                finish_reason="stop",
            )


class OpenRouterAdapter(LLMPort):
    """OpenRouter.ai adapter - access 200+ models."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "openai/gpt-4o",
        timeout: float = 120.0,
    ):
        self.api_key = api_key or os.environ.get("OPENROUTER_API_KEY", "")
        self.model = model
        self.timeout = timeout
        self._session: Optional[aiohttp.ClientSession] = None
        self.base_url = "https://openrouter.ai/api/v1"

    def get_capabilities(self) -> ModelCapabilities:
        return ModelCapabilities(
            supports_streaming=True,
            supports_functions=True,
            supports_vision=False,
            max_tokens=4096,
        )

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "https://nexus-ai.dev",
                    "X-Title": "NEXUS Framework",
                }
            )
        return self._session

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()

    async def is_available(self) -> bool:
        return bool(self.api_key)

    def _convert_messages(self, messages: List[Message]) -> List[Dict]:
        result = []
        for msg in messages:
            if msg.role == MessageRole.TOOL:
                result.append(
                    {
                        "role": "tool",
                        "content": msg.content,
                        "tool_call_id": msg.tool_call_id,
                    }
                )
            else:
                item = {"role": msg.role.value, "content": msg.content}
                if msg.name:
                    item["name"] = msg.name
                result.append(item)
        return result

    async def chat(
        self,
        messages: List[Message],
        tools: Optional[List[Dict]] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        **kwargs,
    ) -> Response:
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
                raise RuntimeError(f"OpenRouter API error: {error}")

            data = await resp.json()

            choice = data["choices"][0]
            msg = choice["message"]

            tool_calls = []
            if "tool_calls" in msg and msg["tool_calls"]:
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


class QwenAdapter(LLMPort):
    """Alibaba Cloud Qwen adapter."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "qwen-turbo",
        timeout: float = 60.0,
    ):
        self.api_key = api_key or os.environ.get("DASHSCOPE_API_KEY", "")
        self.model = model
        self.timeout = timeout
        self._session: Optional[aiohttp.ClientSession] = None
        self.base_url = "https://dashscope.aliyuncs.com/api/v1"

    def get_capabilities(self) -> ModelCapabilities:
        return ModelCapabilities(
            supports_streaming=True,
            supports_functions=True,
            supports_vision=False,
            max_tokens=8192,
        )

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                }
            )
        return self._session

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()

    async def is_available(self) -> bool:
        return bool(self.api_key)

    async def chat(
        self,
        messages: List[Message],
        tools: Optional[List[Dict]] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        **kwargs,
    ) -> Response:
        session = await self._get_session()

        chat_messages = [{"role": m.role.value, "content": m.content} for m in messages]

        payload: Dict[str, Any] = {
            "model": self.model,
            "input": {"messages": chat_messages},
            "parameters": {
                "temperature": temperature,
                "max_tokens": max_tokens or 2048,
            },
        }

        if tools:
            payload["parameters"]["tools"] = tools

        url = f"{self.base_url}/services/aigc/text-generation/generation"

        async with session.post(
            url,
            json=payload,
            timeout=aiohttp.ClientTimeout(total=self.timeout),
        ) as resp:
            if resp.status != 200:
                error = await resp.text()
                raise RuntimeError(f"Qwen API error: {error}")

            data = await resp.json()

            output = data.get("output", {})
            choices = output.get("choices", [])

            content = ""
            tool_calls = []

            if choices:
                choice = choices[0]
                msg = choice.get("message", {})
                content = msg.get("content", "")

                if "tool_calls" in msg and msg["tool_calls"]:
                    for tc in msg["tool_calls"]:
                        args = tc.get("arguments", {})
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
                usage=data.get("usage", {}),
                model=self.model,
                finish_reason="stop",
            )


class TogetherAdapter(LLMPort):
    """Together.ai adapter for open-source models."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "meta-llama/Llama-3.1-70B-Instruct-Turbo",
        timeout: float = 120.0,
    ):
        self.api_key = api_key or os.environ.get("TOGETHER_API_KEY", "")
        self.model = model
        self.timeout = timeout
        self._session: Optional[aiohttp.ClientSession] = None
        self.base_url = "https://api.together.xyz/v1"

    def get_capabilities(self) -> ModelCapabilities:
        return ModelCapabilities(
            supports_streaming=True,
            supports_functions=True,
            supports_vision=False,
            max_tokens=4096,
        )

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                }
            )
        return self._session

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()

    async def is_available(self) -> bool:
        return bool(self.api_key)

    def _convert_messages(self, messages: List[Message]) -> List[Dict]:
        return [{"role": m.role.value, "content": m.content} for m in messages]

    async def chat(
        self,
        messages: List[Message],
        tools: Optional[List[Dict]] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        **kwargs,
    ) -> Response:
        session = await self._get_session()

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": self._convert_messages(messages),
            "temperature": temperature,
            "stream": False,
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
                raise RuntimeError(f"Together API error: {error}")

            data = await resp.json()

            choice = data["choices"][0]
            msg = choice["message"]

            tool_calls = []
            if "tool_calls" in msg and msg["tool_calls"]:
                for tc in msg["tool_calls"]:
                    args = tc.get("function", {}).get("arguments", {})
                    if isinstance(args, str):
                        args = json.loads(args)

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


class HuggingFaceAdapter(LLMPort):
    """Hugging Face Inference API adapter."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "meta-llama/Llama-3.1-70B-Instruct",
        timeout: float = 120.0,
    ):
        self.api_key = api_key or os.environ.get("HF_TOKEN", "")
        self.model = model
        self.timeout = timeout
        self._session: Optional[aiohttp.ClientSession] = None

    def get_capabilities(self) -> ModelCapabilities:
        return ModelCapabilities(
            supports_streaming=False,
            supports_functions=False,
            supports_vision=False,
            max_tokens=2048,
        )

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                }
            )
        return self._session

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()

    async def is_available(self) -> bool:
        return bool(self.api_key)

    async def chat(
        self,
        messages: List[Message],
        tools: Optional[List[Dict]] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        **kwargs,
    ) -> Response:
        session = await self._get_session()

        prompt = "\n".join(f"{m.role.value}: {m.content}" for m in messages)

        payload: Dict[str, Any] = {
            "inputs": prompt,
            "parameters": {
                "temperature": temperature,
                "max_new_tokens": max_tokens or 512,
                "return_full_text": False,
            },
        }

        url = f"https://api-inference.huggingface.co/models/{self.model}"

        async with session.post(
            url,
            json=payload,
            timeout=aiohttp.ClientTimeout(total=self.timeout),
        ) as resp:
            if resp.status != 200:
                error = await resp.text()
                raise RuntimeError(f"HuggingFace API error: {error}")

            data = await resp.json()

            if isinstance(data, list) and data:
                content = data[0].get("generated_text", "")
            elif isinstance(data, dict):
                content = data.get("generated_text", "")
            else:
                content = str(data)

            return Response(
                content=content,
                tool_calls=[],
                usage={"input_tokens": 0, "output_tokens": 0},
                model=self.model,
                finish_reason="stop",
            )


class ReplicateAdapter(LLMPort):
    """Replicate API adapter."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "meta/llama-3.1-70b-instruct",
        timeout: float = 120.0,
    ):
        self.api_key = api_key or os.environ.get("REPLICATE_API_TOKEN", "")
        self.model = model
        self.timeout = timeout
        self._session: Optional[aiohttp.ClientSession] = None
        self.base_url = "https://api.replicate.com/v1"

    def get_capabilities(self) -> ModelCapabilities:
        return ModelCapabilities(
            supports_streaming=True,
            supports_functions=False,
            supports_vision=False,
            max_tokens=4096,
        )

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                headers={
                    "Authorization": f"Token {self.api_key}",
                    "Content-Type": "application/json",
                }
            )
        return self._session

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()

    async def is_available(self) -> bool:
        return bool(self.api_key)

    async def chat(
        self,
        messages: List[Message],
        tools: Optional[List[Dict]] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        **kwargs,
    ) -> Response:
        session = await self._get_session()

        prompt = "\n".join(f"{m.role.value}: {m.content}" for m in messages)

        payload = {
            "version": self.model,
            "input": {
                "prompt": prompt,
                "temperature": temperature,
                "max_tokens": max_tokens or 1024,
            },
        }

        url = f"{self.base_url}/predictions"

        async with session.post(
            url,
            json=payload,
            timeout=aiohttp.ClientTimeout(total=self.timeout),
        ) as resp:
            if resp.status not in (200, 201):
                error = await resp.text()
                raise RuntimeError(f"Replicate API error: {error}")

            data = await resp.json()

            content = ""
            if "output" in data:
                output = data["output"]
                if isinstance(output, list):
                    content = "\n".join(str(o) for o in output)
                else:
                    content = str(output)

            return Response(
                content=content,
                tool_calls=[],
                usage={"input_tokens": 0, "output_tokens": 0},
                model=self.model,
                finish_reason="stop",
            )
