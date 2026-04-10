"""Integration tests - placeholders."""

import pytest


@pytest.mark.integration
class TestLLMAdapters:
    """Integration tests for LLM adapters."""

    @pytest.mark.asyncio
    async def test_openai_live(self):
        """Test OpenAI adapter with live API."""
        pytest.skip("Requires API key")

    @pytest.mark.asyncio
    async def test_ollama_local(self):
        """Test Ollama adapter with local instance."""
        pytest.skip("Requires Ollama running locally")

    @pytest.mark.asyncio
    async def test_provider_switch(self):
        """Test provider switching without errors."""
        pytest.skip("Requires multiple providers configured")
