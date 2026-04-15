"""Unified Backend - Single API for all LLM providers.

This module provides:
- Single API for all LLM providers
- Provider registry
- Model discovery
- Automatic routing
"""

import time
import threading
import logging
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from enum import Enum
from collections import defaultdict

logger = logging.getLogger(__name__)


class ProviderType(Enum):
    """Types of LLM providers."""

    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    OLLAMA = "ollama"
    NVIDIA = "nvidia"
    GOOGLE = "google"
    MISTRAL = "mistral"
    COHERE = "cohere"
    OPENROUTER = "openrouter"
    CUSTOM = "custom"


@dataclass(slots=True)
class ModelInfo:
    """Information about a model."""

    id: str
    name: str
    provider: str
    context_length: int = 4096
    supports_streaming: bool = True
    supports_tools: bool = False
    supports_vision: bool = False
    supports_audio: bool = False
    max_output_tokens: int = 4096
    pricing_input: float = 0.0  # Per 1M tokens
    pricing_output: float = 0.0  # Per 1M tokens
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "name": self.name,
            "provider": self.provider,
            "context_length": self.context_length,
            "supports_streaming": self.supports_streaming,
            "supports_tools": self.supports_tools,
            "supports_vision": self.supports_vision,
            "supports_audio": self.supports_audio,
            "max_output_tokens": self.max_output_tokens,
            "pricing_input": self.pricing_input,
            "pricing_output": self.pricing_output,
            "metadata": self.metadata,
        }


@dataclass(slots=True)
class ProviderInfo:
    """Information about a provider."""

    id: str
    name: str
    provider_type: ProviderType
    models: List[str] = field(default_factory=list)
    is_available: bool = False
    api_key_required: bool = True
    base_url: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "name": self.name,
            "provider_type": self.provider_type.value,
            "models": self.models,
            "is_available": self.is_available,
            "api_key_required": self.api_key_required,
            "base_url": self.base_url,
            "metadata": self.metadata,
        }


@dataclass
class UnifiedBackend:
    """Unified API for all LLM providers.

    Features:
    - Single API for all providers
    - Provider registry
    - Model discovery
    - Automatic routing
    - Fallback chains
    """

    default_provider: str = "openai"
    default_model: str = "gpt-4"

    _lock: threading.RLock = field(default_factory=threading.RLock)
    _providers: Dict[str, ProviderInfo] = field(default_factory=dict)
    _models: Dict[str, ModelInfo] = field(default_factory=dict)
    _adapters: Dict[str, Any] = field(default_factory=dict)  # Actual LLM adapters
    _fallback_chains: Dict[str, List[str]] = field(default_factory=dict)
    _model_index: Dict[str, set] = field(default_factory=lambda: defaultdict(set))
    _stats: Dict[str, int] = field(
        default_factory=lambda: {
            "total_requests": 0,
            "total_tokens_in": 0,
            "total_tokens_out": 0,
            "total_errors": 0,
            "fallback_used": 0,
        }
    )

    def __post_init__(self):
        """Initialize with default providers."""
        self._register_default_providers()

    def _register_default_providers(self) -> None:
        """Register default provider information."""
        # OpenAI
        self._register_provider_info(
            ProviderInfo(
                id="openai",
                name="OpenAI",
                provider_type=ProviderType.OPENAI,
                models=["gpt-4", "gpt-4-turbo", "gpt-3.5-turbo", "gpt-4o", "gpt-4o-mini"],
                api_key_required=True,
            )
        )

        # Anthropic
        self._register_provider_info(
            ProviderInfo(
                id="anthropic",
                name="Anthropic",
                provider_type=ProviderType.ANTHROPIC,
                models=["claude-3-opus", "claude-3-sonnet", "claude-3-haiku", "claude-3.5-sonnet"],
                api_key_required=True,
            )
        )

        # Ollama (local)
        self._register_provider_info(
            ProviderInfo(
                id="ollama",
                name="Ollama",
                provider_type=ProviderType.OLLAMA,
                models=["llama3", "mistral", "codellama", "llava"],
                api_key_required=False,
                base_url="http://localhost:11434",
            )
        )

        # NVIDIA
        self._register_provider_info(
            ProviderInfo(
                id="nvidia",
                name="NVIDIA NIM",
                provider_type=ProviderType.NVIDIA,
                models=["meta/llama-3.1-8b-instruct", "meta/llama-3.1-70b-instruct"],
                api_key_required=True,
                base_url="https://integrate.api.nvidia.com/v1",
            )
        )

        # Google
        self._register_provider_info(
            ProviderInfo(
                id="google",
                name="Google AI",
                provider_type=ProviderType.GOOGLE,
                models=["gemini-pro", "gemini-1.5-pro", "gemini-1.5-flash"],
                api_key_required=True,
            )
        )

        # Mistral
        self._register_provider_info(
            ProviderInfo(
                id="mistral",
                name="Mistral AI",
                provider_type=ProviderType.MISTRAL,
                models=["mistral-large", "mistral-medium", "mistral-small", "codestral"],
                api_key_required=True,
            )
        )

        # Set default fallback chain
        self._fallback_chains["default"] = ["openai", "anthropic", "ollama"]

    def _register_provider_info(self, provider: ProviderInfo) -> None:
        """Register provider info without validation."""
        self._providers[provider.id] = provider
        for model_id in provider.models:
            self._model_index[provider.id].add(model_id)

    def register_adapter(
        self,
        provider_id: str,
        adapter: Any,
    ) -> bool:
        """Register an LLM adapter for a provider.

        Args:
            provider_id: Provider identifier
            adapter: LLM adapter instance

        Returns:
            True if registered successfully
        """
        with self._lock:
            if provider_id not in self._providers:
                logger.warning(f"Unknown provider: {provider_id}")
                return False

            self._adapters[provider_id] = adapter
            self._providers[provider_id].is_available = True

            logger.info(f"Registered adapter for provider: {provider_id}")
            return True

    def unregister_adapter(self, provider_id: str) -> bool:
        """Unregister an adapter.

        Args:
            provider_id: Provider identifier

        Returns:
            True if adapter was removed
        """
        with self._lock:
            if provider_id in self._adapters:
                del self._adapters[provider_id]
                if provider_id in self._providers:
                    self._providers[provider_id].is_available = False
                return True
            return False

    def register_model(self, model: ModelInfo) -> None:
        """Register a model.

        Args:
            model: Model information
        """
        with self._lock:
            self._models[model.id] = model
            if model.provider in self._providers:
                if model.id not in self._providers[model.provider].models:
                    self._providers[model.provider].models.append(model.id)
            self._model_index[model.provider].add(model.id)

    def get_provider(self, provider_id: str) -> Optional[ProviderInfo]:
        """Get provider information.

        Args:
            provider_id: Provider identifier

        Returns:
            Provider info or None
        """
        with self._lock:
            return self._providers.get(provider_id)

    def get_model(self, model_id: str) -> Optional[ModelInfo]:
        """Get model information.

        Args:
            model_id: Model identifier

        Returns:
            Model info or None
        """
        with self._lock:
            return self._models.get(model_id)

    def list_providers(self) -> List[str]:
        """List all registered providers.

        Returns:
            List of provider IDs
        """
        with self._lock:
            return list(self._providers.keys())

    def list_available_providers(self) -> List[str]:
        """List providers with registered adapters.

        Returns:
            List of available provider IDs
        """
        with self._lock:
            return [pid for pid, provider in self._providers.items() if provider.is_available]

    def list_models(self, provider_id: Optional[str] = None) -> List[str]:
        """List all registered models.

        Args:
            provider_id: Optional provider filter

        Returns:
            List of model IDs
        """
        with self._lock:
            if provider_id:
                return list(self._model_index.get(provider_id, set()))
            return list(self._models.keys())

    def discover_models(self, provider_id: str) -> List[str]:
        """Discover available models for a provider.

        Args:
            provider_id: Provider identifier

        Returns:
            List of discovered model IDs
        """
        adapter = self._adapters.get(provider_id)
        if not adapter:
            return []

        # Try to get models from adapter
        try:
            if hasattr(adapter, "list_models"):
                models = adapter.list_models()
                with self._lock:
                    self._providers[provider_id].models = models
                    self._model_index[provider_id] = set(models)
                return models
        except Exception as e:
            logger.warning(f"Model discovery failed for {provider_id}: {e}")

        return self.list_models(provider_id)

    def set_fallback_chain(
        self,
        name: str,
        providers: List[str],
    ) -> None:
        """Set a fallback chain.

        Args:
            name: Chain name
            providers: Ordered list of provider IDs
        """
        with self._lock:
            self._fallback_chains[name] = providers

    def get_fallback_chain(self, name: str) -> List[str]:
        """Get a fallback chain.

        Args:
            name: Chain name

        Returns:
            List of provider IDs
        """
        with self._lock:
            return self._fallback_chains.get(name, self._fallback_chains.get("default", []))

    def route_request(
        self,
        model: Optional[str] = None,
        provider: Optional[str] = None,
        capabilities: Optional[List[str]] = None,
    ) -> Optional[str]:
        """Route a request to the best provider.

        Args:
            model: Optional model requirement
            provider: Optional provider requirement
            capabilities: Optional capability requirements

        Returns:
            Selected provider ID or None
        """
        with self._lock:
            # Direct provider selection
            if provider:
                if provider in self._providers and self._providers[provider].is_available:
                    return provider

            # Model-based routing
            if model:
                for prov_id, prov in self._providers.items():
                    if prov.is_available and model in prov.models:
                        return prov_id

            # Capability-based routing
            if capabilities:
                for prov_id, prov in self._providers.items():
                    if not prov.is_available:
                        continue
                    # Check if any model has the capabilities
                    for model_id in prov.models:
                        model_info = self._models.get(model_id)
                        if model_info:
                            if all(
                                getattr(model_info, f"supports_{cap}", False)
                                for cap in capabilities
                            ):
                                return prov_id

            # Default to first available
            available = self.list_available_providers()
            if available:
                return available[0]

            return None

    def generate(
        self,
        prompt: str,
        model: Optional[str] = None,
        provider: Optional[str] = None,
        use_fallback: bool = True,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """Generate a completion.

        Args:
            prompt: Input prompt
            model: Optional model
            provider: Optional provider
            use_fallback: Use fallback chain on failure
            **kwargs: Additional arguments

        Returns:
            Generation result
        """
        self._stats["total_requests"] += 1

        # Route to provider
        selected_provider = self.route_request(model, provider)

        if not selected_provider:
            self._stats["total_errors"] += 1
            return {"error": "No available provider", "success": False}

        # Get fallback chain
        fallback_providers = (
            self.get_fallback_chain("default") if use_fallback else [selected_provider]
        )

        # Ensure selected provider is first
        if selected_provider in fallback_providers:
            fallback_providers.remove(selected_provider)
            fallback_providers.insert(0, selected_provider)

        # Try providers in order
        last_error = None
        for prov_id in fallback_providers:
            adapter = self._adapters.get(prov_id)
            if not adapter:
                continue

            try:
                result = adapter.generate(prompt, model=model, **kwargs)
                self._stats["total_tokens_in"] += result.get("tokens_in", 0)
                self._stats["total_tokens_out"] += result.get("tokens_out", 0)
                result["provider"] = prov_id
                result["success"] = True
                return result

            except Exception as e:
                last_error = str(e)
                logger.warning(f"Provider {prov_id} failed: {e}")
                if use_fallback:
                    self._stats["fallback_used"] += 1

        self._stats["total_errors"] += 1
        return {"error": last_error, "success": False}

    def stream(
        self,
        prompt: str,
        model: Optional[str] = None,
        provider: Optional[str] = None,
        **kwargs: Any,
    ) -> Any:
        """Stream a completion.

        Args:
            prompt: Input prompt
            model: Optional model
            provider: Optional provider
            **kwargs: Additional arguments

        Yields:
            Completion chunks
        """
        selected_provider = self.route_request(model, provider)

        if not selected_provider:
            raise RuntimeError("No available provider")

        adapter = self._adapters.get(selected_provider)
        if not adapter:
            raise RuntimeError(f"No adapter for provider: {selected_provider}")

        self._stats["total_requests"] += 1

        try:
            for chunk in adapter.stream(prompt, model=model, **kwargs):
                yield chunk
        except Exception as e:
            self._stats["total_errors"] += 1
            raise

    def get_adapter(self, provider_id: str) -> Optional[Any]:
        """Get adapter for a provider.

        Args:
            provider_id: Provider identifier

        Returns:
            Adapter instance or None
        """
        return self._adapters.get(provider_id)

    def is_available(self, provider_id: str) -> bool:
        """Check if a provider is available.

        Args:
            provider_id: Provider identifier

        Returns:
            True if available
        """
        with self._lock:
            provider = self._providers.get(provider_id)
            return provider.is_available if provider else False

    def get_stats(self) -> Dict[str, Any]:
        """Get backend statistics.

        Returns:
            Statistics dictionary
        """
        with self._lock:
            return {
                **self._stats,
                "providers_count": len(self._providers),
                "available_providers": len(self.list_available_providers()),
                "models_count": len(self._models),
            }

    def reset_stats(self) -> None:
        """Reset statistics."""
        with self._lock:
            self._stats = {
                "total_requests": 0,
                "total_tokens_in": 0,
                "total_tokens_out": 0,
                "total_errors": 0,
                "fallback_used": 0,
            }
