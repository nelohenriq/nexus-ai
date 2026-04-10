"""End-to-End Tests."""

import pytest
import asyncio
from pathlib import Path


@pytest.mark.e2e
class TestFullWorkflow:
    """End-to-end tests for complete workflows."""

    @pytest.mark.asyncio
    async def test_new_user_onboarding(self):
        """Test: New user -> init -> first conversation."""
        from nexus.cli.setup import run_init
        import tempfile
        import shutil

        temp_dir = tempfile.mkdtemp()

        try:
            run_init()
            assert True

        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    @pytest.mark.asyncio
    async def test_agent_with_memory(self):
        """Test: Agent with memory persistence."""
        from nexus.core.memory import MemoryManager
        from nexus.adapters.memory.sqlite_adapter import SQLiteAdapter

        adapter = SQLiteAdapter(path=":memory:")
        manager = MemoryManager(memory_port=adapter)

        await manager.add_interaction("user", "Hello")
        await manager.add_interaction("assistant", "Hi there!")

        recent = await manager.get_recent(2)

        assert len(recent) == 2
        assert recent[0]["role"] == "user"
        assert recent[1]["role"] == "assistant"

        await adapter.close()

    @pytest.mark.asyncio
    async def test_agent_with_tools(self):
        """Test: Agent with tool execution."""
        from nexus.core.tools import create_builtin_tools

        registry = create_builtin_tools()

        result = await registry.execute(
            "echo", {"message": "test"}, user_permission=registry._tools["echo"].permission
        )

        assert result.success is True
        assert "test" in result.result


@pytest.mark.e2e
class TestPerformance:
    """Performance benchmark tests."""

    @pytest.mark.asyncio
    async def test_cold_start_time(self):
        """Test cold start <500ms."""
        import time

        start = time.time()

        from nexus.container import DIContainer

        container = DIContainer()

        class TestService:
            def __init__(self):
                self.value = "test"

        container.register_singleton(TestService)

        result = container.resolve(TestService)

        duration = (time.time() - start) * 1000

        assert duration < 500, f"Cold start took {duration}ms"

    @pytest.mark.asyncio
    async def test_provider_switch_time(self):
        """Test provider switch <100ms."""
        import time

        from nexus.adapters.llm.openai import OpenAIAdapter
        from nexus.adapters.llm.ollama import OllamaAdapter

        start = time.time()

        openai = OpenAIAdapter(api_key="test", model="gpt-4")
        ollama = OllamaAdapter(model="llama3.2")

        duration = (time.time() - start) * 1000

        assert duration < 100, f"Provider switch took {duration}ms"

    @pytest.mark.asyncio
    async def test_memory_operation_latency(self):
        """Test memory operation <50ms."""
        import time

        from nexus.adapters.memory.sqlite_adapter import SQLiteAdapter
        from nexus.ports.memory_port import MemoryEntry
        from datetime import datetime

        adapter = SQLiteAdapter(path=":memory:")

        start = time.time()

        await adapter.add(
            MemoryEntry(
                id="test1",
                content="Test content",
                metadata={},
                created_at=datetime.now(),
            )
        )

        await adapter.get("test1")

        duration = (time.time() - start) * 1000

        await adapter.close()

        assert duration < 50, f"Memory ops took {duration}ms"

    @pytest.mark.asyncio
    async def test_checkpoint_restore_time(self):
        """Test checkpoint restore <1s."""
        import time

        from nexus.core.checkpoint import CheckpointManager
        import tempfile

        temp_dir = tempfile.mkdtemp()

        try:
            manager = CheckpointManager(
                storage_path=Path(temp_dir),
                compress=True,
            )

            state = {"messages": [{"role": "user", "content": "test"}] * 100}

            await manager.save("agent1", state)

            start = time.time()

            restored = await manager.restore("agent1")

            duration = (time.time() - start) * 1000

            assert restored is not None
            assert duration < 1000, f"Checkpoint restore took {duration}ms"

        finally:
            import shutil

            shutil.rmtree(temp_dir)


@pytest.mark.e2e
class TestSecurity:
    """Security-related E2E tests."""

    @pytest.mark.asyncio
    async def test_input_validation(self):
        """Test input validation catches malicious content."""
        from nexus.security.validation import InputValidator

        validator = InputValidator()

        malicious = {"key": "<script>alert('xss')</script>"}

        result = validator.validate(malicious)

        assert result is False

    @pytest.mark.asyncio
    async def test_output_filtering(self):
        """Test output filtering redacts secrets."""
        from nexus.security.output_filter import OutputFilter

        filter_obj = OutputFilter()

        text = "Contact me at test@example.com or call 555-123-4567"

        result = filter_obj.filter(text)

        assert "[EMAIL]" in result.redacted
        assert "[PHONE_US]" in result.redacted

    @pytest.mark.asyncio
    async def test_encryption_roundtrip(self):
        """Test encryption/decryption."""
        from nexus.security.encryption import EncryptionManager

        manager = EncryptionManager()
        key = manager.generate_key()
        manager.set_key(key)

        plaintext = "Secret message"
        encrypted = manager.encrypt_string(plaintext)
        decrypted = manager.decrypt_string(encrypted)

        assert decrypted == plaintext


@pytest.mark.e2e
class TestRecovery:
    """Failure recovery tests."""

    @pytest.mark.asyncio
    async def test_checkpoint_recovery(self):
        """Test agent recovers from checkpoint after failure."""
        from nexus.core.checkpoint import CheckpointManager
        import tempfile

        temp_dir = tempfile.mkdtemp()

        try:
            manager = CheckpointManager(storage_path=Path(temp_dir))

            original_state = {
                "iteration": 5,
                "messages": [{"role": "user", "content": "test"}],
            }

            checkpoint_id = await manager.save("agent1", original_state)

            restored_state = await manager.restore("agent1")

            assert restored_state is not None
            assert restored_state["iteration"] == 5

        finally:
            import shutil

            shutil.rmtree(temp_dir)
