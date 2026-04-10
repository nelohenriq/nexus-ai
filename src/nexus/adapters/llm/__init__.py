"""LLM Adapters for NEXUS."""

import os
from typing import Optional, List

from .openai import OpenAIAdapter
from .ollama import OllamaAdapter
from .anthropic import AnthropicAdapter
from .openai_compatible import OpenAICompatibleAdapter
from .providers import (
    NVIDIAAdapter,
    GoogleAdapter,
    MistralAdapter,
    CohereAdapter,
    TogetherAdapter,
    HuggingFaceAdapter,
    ReplicateAdapter,
    OpenRouterAdapter,
    QwenAdapter,
    ModelInfo,
    list_nvidia_models,
    list_openrouter_models,
    list_openai_models,
    list_mistral_models,
    list_cohere_models,
    list_together_models,
    list_ollama_models,
    MODEL_PRESETS,
)

__all__ = [
    "OpenAIAdapter",
    "OllamaAdapter",
    "AnthropicAdapter",
    "OpenAICompatibleAdapter",
    "NVIDIAAdapter",
    "GoogleAdapter",
    "MistralAdapter",
    "CohereAdapter",
    "TogetherAdapter",
    "HuggingFaceAdapter",
    "ReplicateAdapter",
    "OpenRouterAdapter",
    "QwenAdapter",
    "ModelInfo",
    "list_nvidia_models",
    "list_openrouter_models",
    "list_openai_models",
    "list_mistral_models",
    "list_cohere_models",
    "list_together_models",
    "list_ollama_models",
    "MODEL_PRESETS",
    "create_llm_adapter",
    "list_provider_models",
]


def list_provider_models(provider: str, api_key: str = None, _loop=None) -> List[ModelInfo]:
    """List available models for a provider."""
    import asyncio

    provider = provider.lower()

    # Get or create event loop
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # If loop is running, we need to use a different approach
            # Return presets only for async providers when loop is running
            if provider == "nvidia":
                return [ModelInfo(m) for m in MODEL_PRESETS.get("nvidia", [])]
            elif provider == "openrouter":
                return [ModelInfo(m) for m in MODEL_PRESETS.get("openrouter", [])]
            elif provider == "openai":
                return [ModelInfo(m) for m in MODEL_PRESETS.get("openai", [])]
            elif provider == "ollama":
                return []
            elif provider in MODEL_PRESETS:
                return [ModelInfo(m) for m in MODEL_PRESETS[provider]]
            return []
    except RuntimeError:
        pass

    # Use provided loop or create new one
    if _loop:
        return _loop.run_until_complete(_list_models_sync(provider, api_key))

    # NVIDIA - public endpoint, no API key needed
    if provider == "nvidia":
        try:
            models = asyncio.run(list_nvidia_models(api_key))
            if not models:
                models = [ModelInfo(m) for m in MODEL_PRESETS.get("nvidia", [])]
            return models
        except RuntimeError:
            return [ModelInfo(m) for m in MODEL_PRESETS.get("nvidia", [])]
    # OpenRouter - requires API key
    elif provider == "openrouter":
        if not api_key:
            api_key = os.environ.get("OPENROUTER_API_KEY", "")
        try:
            models = asyncio.run(list_openrouter_models(api_key)) if api_key else []
        except RuntimeError:
            models = []
        if not models:
            models = [ModelInfo(m) for m in MODEL_PRESETS.get("openrouter", [])]
        return models
    # OpenAI - requires API key
    elif provider == "openai":
        if not api_key:
            api_key = os.environ.get("OPENAI_API_KEY", "")
        try:
            models = asyncio.run(list_openai_models(api_key)) if api_key else []
        except RuntimeError:
            models = []
        if not models:
            models = [ModelInfo(m) for m in MODEL_PRESETS.get("openai", [])]
        return models
    elif provider == "ollama":
        try:
            return asyncio.run(list_ollama_models())
        except RuntimeError:
            return []
    elif provider == "mistral":
        models = [ModelInfo(m) for m in MODEL_PRESETS.get("mistral", [])]
        return models
    elif provider == "cohere":
        models = [ModelInfo(m) for m in MODEL_PRESETS.get("cohere", [])]
        return models
    elif provider == "together":
        models = [ModelInfo(m) for m in MODEL_PRESETS.get("together", [])]
        return models

    # Providers with preset lists only
    if provider in MODEL_PRESETS:
        return [ModelInfo(m) for m in MODEL_PRESETS[provider]]

    return []


def create_llm_adapter(
    provider: str,
    model: str = "gpt-4",
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
    **kwargs,
):
    """Create an LLM adapter based on provider."""
    provider = provider.lower()

    if provider == "openai":
        return OpenAIAdapter(
            model=model, api_key=api_key, base_url=base_url or "https://api.openai.com/v1", **kwargs
        )
    elif provider == "ollama":
        return OllamaAdapter(model=model, base_url=base_url or "http://localhost:11434", **kwargs)
    elif provider == "anthropic":
        return AnthropicAdapter(model=model, api_key=api_key, **kwargs)
    elif provider in ("openai-compatible", "moonshot", "kimi"):
        return OpenAICompatibleAdapter(
            model=model,
            api_key=api_key,
            base_url=base_url or "https://api.moonshot.cn/v1",
            **kwargs,
        )
    elif provider == "nvidia":
        return NVIDIAAdapter(
            model=model,
            api_key=api_key,
            base_url=base_url or "https://integrate.api.nvidia.com/v1",
            **kwargs,
        )
    elif provider in ("google", "gemini"):
        return GoogleAdapter(model=model, api_key=api_key, **kwargs)
    elif provider == "mistral":
        return MistralAdapter(model=model, api_key=api_key, **kwargs)
    elif provider == "cohere":
        return CohereAdapter(model=model, api_key=api_key, **kwargs)
    elif provider == "together":
        return TogetherAdapter(model=model, api_key=api_key, **kwargs)
    elif provider in ("huggingface", "hf"):
        return HuggingFaceAdapter(model=model, api_key=api_key, **kwargs)
    elif provider == "replicate":
        return ReplicateAdapter(model=model, api_key=api_key, **kwargs)
    elif provider == "openrouter":
        return OpenRouterAdapter(model=model, api_key=api_key, **kwargs)
    elif provider in ("qwen", "alibaba"):
        return QwenAdapter(model=model, api_key=api_key, **kwargs)
    else:
        raise ValueError(f"Unknown provider: {provider}")
