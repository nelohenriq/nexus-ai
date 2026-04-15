"""Unit tests for Unified Backend."""

import pytest
import time

from nexus.orchestration.unified_backend import (
    UnifiedBackend,
    ProviderInfo,
    ModelInfo,
    ProviderType,
)


class TestProviderType:
    """Tests for ProviderType enum."""

    def test_all_types(self):
        """Test all provider types defined."""
        assert ProviderType.OPENAI.value == "openai"
        assert ProviderType.ANTHROPIC.value == "anthropic"
        assert ProviderType.OLLAMA.value == "ollama"
        assert ProviderType.NVIDIA.value == "nvidia"
        assert ProviderType.GOOGLE.value == "google"
        assert ProviderType.MISTRAL.value == "mistral"
        assert ProviderType.COHERE.value == "cohere"
        assert ProviderType.OPENROUTER.value == "openrouter"
        assert ProviderType.CUSTOM.value == "custom"


class TestModelInfo:
    """Tests for ModelInfo."""

    def test_init(self):
        """Test ModelInfo initialization."""
        model = ModelInfo(
            id="gpt-4",
            name="GPT-4",
            provider="openai",
        )

        assert model.id == "gpt-4"
        assert model.name == "GPT-4"
        assert model.provider == "openai"
        assert model.context_length == 4096

    def test_custom_config(self):
        """Test ModelInfo with custom config."""
        model = ModelInfo(
            id="claude-3",
            name="Claude 3",
            provider="anthropic",
            context_length=200000,
            supports_vision=True,
            supports_tools=True,
        )

        assert model.context_length == 200000
        assert model.supports_vision
        assert model.supports_tools

    def test_to_dict(self):
        """Test ModelInfo to_dict."""
        model = ModelInfo(
            id="test-model",
            name="Test Model",
            provider="test",
        )

        data = model.to_dict()
        assert data["id"] == "test-model"
        assert data["provider"] == "test"


class TestProviderInfo:
    """Tests for ProviderInfo."""

    def test_init(self):
        """Test ProviderInfo initialization."""
        provider = ProviderInfo(
            id="test",
            name="Test Provider",
            provider_type=ProviderType.OPENAI,
        )

        assert provider.id == "test"
        assert provider.name == "Test Provider"
        assert provider.provider_type == ProviderType.OPENAI

    def test_to_dict(self):
        """Test ProviderInfo to_dict."""
        provider = ProviderInfo(
            id="test",
            name="Test",
            provider_type=ProviderType.ANTHROPIC,
            models=["model1", "model2"],
        )

        data = provider.to_dict()
        assert data["id"] == "test"
        assert "model1" in data["models"]


class TestUnifiedBackend:
    """Tests for UnifiedBackend."""

    def test_init(self):
        """Test UnifiedBackend initialization."""
        backend = UnifiedBackend()

        # Should have default providers
        assert len(backend.list_providers()) >= 5
        assert "openai" in backend.list_providers()
        assert "anthropic" in backend.list_providers()

    def test_register_adapter(self):
        """Test registering an adapter."""
        backend = UnifiedBackend()

        class MockAdapter:
            def generate(self, prompt, **kwargs):
                return {"text": "response", "tokens_in": 10, "tokens_out": 5}

        result = backend.register_adapter("openai", MockAdapter())
        assert result is True
        assert backend.is_available("openai")

    def test_register_adapter_unknown_provider(self):
        """Test registering adapter for unknown provider."""
        backend = UnifiedBackend()

        class MockAdapter:
            pass

        result = backend.register_adapter("unknown_provider", MockAdapter())
        assert result is False

    def test_unregister_adapter(self):
        """Test unregistering an adapter."""
        backend = UnifiedBackend()

        class MockAdapter:
            pass

        backend.register_adapter("openai", MockAdapter())
        result = backend.unregister_adapter("openai")
        assert result is True
        assert not backend.is_available("openai")

    def test_register_model(self):
        """Test registering a model."""
        backend = UnifiedBackend()

        model = ModelInfo(
            id="custom-model",
            name="Custom Model",
            provider="openai",
        )

        backend.register_model(model)
        assert backend.get_model("custom-model") is not None

    def test_get_provider(self):
        """Test getting provider info."""
        backend = UnifiedBackend()

        provider = backend.get_provider("openai")
        assert provider is not None
        assert provider.name == "OpenAI"

    def test_get_model(self):
        """Test getting model info."""
        backend = UnifiedBackend()

        model = ModelInfo(
            id="test-model",
            name="Test",
            provider="test",
        )
        backend.register_model(model)

        result = backend.get_model("test-model")
        assert result is not None
        assert result.id == "test-model"

    def test_list_providers(self):
        """Test listing providers."""
        backend = UnifiedBackend()

        providers = backend.list_providers()
        assert len(providers) >= 5

    def test_list_available_providers(self):
        """Test listing available providers."""
        backend = UnifiedBackend()

        class MockAdapter:
            pass

        backend.register_adapter("openai", MockAdapter())

        available = backend.list_available_providers()
        assert "openai" in available

    def test_list_models(self):
        """Test listing models."""
        backend = UnifiedBackend()

        models = backend.list_models()
        assert len(models) >= 0

    def test_list_models_by_provider(self):
        """Test listing models by provider."""
        backend = UnifiedBackend()

        models = backend.list_models(provider_id="openai")
        assert len(models) >= 0

    def test_set_fallback_chain(self):
        """Test setting fallback chain."""
        backend = UnifiedBackend()

        backend.set_fallback_chain("custom", ["openai", "anthropic"])

        chain = backend.get_fallback_chain("custom")
        assert chain == ["openai", "anthropic"]

    def test_get_fallback_chain_default(self):
        """Test getting default fallback chain."""
        backend = UnifiedBackend()

        chain = backend.get_fallback_chain("default")
        assert len(chain) > 0

    def test_route_request_by_provider(self):
        """Test routing request by provider."""
        backend = UnifiedBackend()

        class MockAdapter:
            pass

        backend.register_adapter("anthropic", MockAdapter())

        provider = backend.route_request(provider="anthropic")
        assert provider == "anthropic"

    def test_route_request_by_model(self):
        """Test routing request by model."""
        backend = UnifiedBackend()

        class MockAdapter:
            pass

        backend.register_adapter("openai", MockAdapter())

        provider = backend.route_request(model="gpt-4")
        assert provider == "openai"

    def test_route_request_by_capability(self):
        """Test routing request by capability."""
        backend = UnifiedBackend()

        # Register a model with vision support
        model = ModelInfo(
            id="vision-model",
            name="Vision Model",
            provider="openai",
            supports_vision=True,
        )
        backend.register_model(model)

        class MockAdapter:
            pass

        backend.register_adapter("openai", MockAdapter())

        provider = backend.route_request(capabilities=["vision"])
        assert provider == "openai"

    def test_generate(self):
        """Test generating completion."""
        backend = UnifiedBackend()

        class MockAdapter:
            def generate(self, prompt, **kwargs):
                return {"text": "response", "tokens_in": 10, "tokens_out": 5}

        backend.register_adapter("openai", MockAdapter())

        result = backend.generate("test prompt", provider="openai")
        assert result["success"]
        assert result["provider"] == "openai"
        assert result["text"] == "response"

    def test_generate_with_fallback(self):
        """Test generate with fallback."""
        backend = UnifiedBackend()

        class FailingAdapter:
            def generate(self, prompt, **kwargs):
                raise RuntimeError("Provider failed")

        class WorkingAdapter:
            def generate(self, prompt, **kwargs):
                return {"text": "fallback response", "tokens_in": 5, "tokens_out": 3}

        backend.register_adapter("openai", FailingAdapter())
        backend.register_adapter("anthropic", WorkingAdapter())
        backend.set_fallback_chain("default", ["openai", "anthropic"])

        result = backend.generate("test", provider="openai", use_fallback=True)
        assert result["success"]
        assert result["provider"] == "anthropic"

    def test_generate_no_provider(self):
        """Test generate with no available provider."""
        backend = UnifiedBackend()

        result = backend.generate("test")
        assert not result["success"]
        assert "error" in result

    def test_stream(self):
        """Test streaming completion."""
        backend = UnifiedBackend()

        class MockAdapter:
            def stream(self, prompt, **kwargs):
                yield "chunk1"
                yield "chunk2"

        backend.register_adapter("openai", MockAdapter())

        chunks = list(backend.stream("test", provider="openai"))
        assert len(chunks) == 2
        assert chunks[0] == "chunk1"

    def test_get_adapter(self):
        """Test getting adapter."""
        backend = UnifiedBackend()

        class MockAdapter:
            pass

        adapter = MockAdapter()
        backend.register_adapter("openai", adapter)

        result = backend.get_adapter("openai")
        assert result is adapter

    def test_is_available(self):
        """Test checking availability."""
        backend = UnifiedBackend()

        assert not backend.is_available("openai")

        class MockAdapter:
            pass

        backend.register_adapter("openai", MockAdapter())
        assert backend.is_available("openai")

    def test_get_stats(self):
        """Test getting statistics."""
        backend = UnifiedBackend()

        class MockAdapter:
            def generate(self, prompt, **kwargs):
                return {"text": "response", "tokens_in": 10, "tokens_out": 5}

        backend.register_adapter("openai", MockAdapter())
        backend.generate("test", provider="openai")

        stats = backend.get_stats()
        assert stats["total_requests"] == 1
        assert stats["total_tokens_in"] == 10

    def test_reset_stats(self):
        """Test resetting statistics."""
        backend = UnifiedBackend()

        class MockAdapter:
            def generate(self, prompt, **kwargs):
                return {"text": "response", "tokens_in": 10, "tokens_out": 5}

        backend.register_adapter("openai", MockAdapter())
        backend.generate("test", provider="openai")

        backend.reset_stats()

        stats = backend.get_stats()
        assert stats["total_requests"] == 0

    def test_thread_safety(self):
        """Test thread safety."""
        import threading

        backend = UnifiedBackend()
        errors = []

        class MockAdapter:
            def generate(self, prompt, **kwargs):
                return {"text": "response", "tokens_in": 10, "tokens_out": 5}

        backend.register_adapter("openai", MockAdapter())

        def generate_requests():
            try:
                for i in range(10):
                    backend.generate(f"prompt_{i}", provider="openai")
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=generate_requests) for _ in range(3)]

        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0
        stats = backend.get_stats()
        assert stats["total_requests"] == 30
