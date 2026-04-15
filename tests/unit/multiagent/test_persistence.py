"""Unit tests for Persistence Layer."""

import pytest
import asyncio
from nexus.multiagent.persistence import (
    PersistenceLayer,
    PersistenceConfig,
    MemoryBackend,
    SQLiteBackend,
)


class TestMemoryBackend:
    """Tests for MemoryBackend."""

    @pytest.mark.asyncio
    async def test_save_and_load(self):
        """Test save and load operations."""
        backend = MemoryBackend()

        await backend.save("key1", {"data": "value"})
        result = await backend.load("key1")

        assert result == {"data": "value"}

    @pytest.mark.asyncio
    async def test_delete(self):
        """Test delete operation."""
        backend = MemoryBackend()

        await backend.save("key1", "value")
        result = await backend.delete("key1")
        assert result is True

        result = await backend.delete("nonexistent")
        assert result is False

    @pytest.mark.asyncio
    async def test_exists(self):
        """Test exists check."""
        backend = MemoryBackend()

        await backend.save("key1", "value")
        assert await backend.exists("key1") is True
        assert await backend.exists("nonexistent") is False

    @pytest.mark.asyncio
    async def test_list_keys(self):
        """Test listing keys."""
        backend = MemoryBackend()

        await backend.save("agent:1:state", "data1")
        await backend.save("agent:2:state", "data2")
        await backend.save("conversation:1", "data3")

        keys = await backend.list_keys("agent:")
        assert len(keys) == 2

        keys = await backend.list_keys()
        assert len(keys) == 3


class TestSQLiteBackend:
    """Tests for SQLiteBackend."""

    @pytest.mark.asyncio
    async def test_save_and_load(self):
        """Test save and load with SQLite."""
        backend = SQLiteBackend(":memory:")

        await backend.save("key1", {"data": "value"})
        result = await backend.load("key1")

        assert result == {"data": "value"}

    @pytest.mark.asyncio
    async def test_persistence(self):
        """Test data persistence."""
        backend = SQLiteBackend(":memory:")

        await backend.save("key1", "value1")
        await backend.save("key2", "value2")

        assert await backend.load("key1") == "value1"
        assert await backend.load("key2") == "value2"

    @pytest.mark.asyncio
    async def test_update(self):
        """Test updating existing key."""
        backend = SQLiteBackend(":memory:")

        await backend.save("key1", "value1")
        await backend.save("key1", "value2")

        result = await backend.load("key1")
        assert result == "value2"

    @pytest.mark.asyncio
    async def test_list_keys_with_prefix(self):
        """Test listing keys with prefix."""
        backend = SQLiteBackend(":memory:")

        await backend.save("agent:1:data", "v1")
        await backend.save("agent:2:data", "v2")
        await backend.save("conv:1", "v3")

        keys = await backend.list_keys("agent:")
        assert len(keys) == 2


class TestPersistenceLayer:
    """Tests for PersistenceLayer."""

    @pytest.mark.asyncio
    async def test_save_and_load(self):
        """Test basic save and load."""
        persistence = PersistenceLayer(PersistenceConfig(backend="memory"))

        await persistence.save("key1", "value1")
        result = await persistence.load("key1")

        assert result == "value1"

    @pytest.mark.asyncio
    async def test_cache_hit(self):
        """Test cache hit."""
        config = PersistenceConfig(backend="memory", enable_cache=True, cache_ttl=60)
        persistence = PersistenceLayer(config)

        await persistence.save("key1", "value1")
        await persistence.load("key1")
        await persistence.load("key1")

        stats = persistence.get_stats()
        assert stats["cache_hits"] >= 1

    @pytest.mark.asyncio
    async def test_cache_expiry(self):
        """Test cache expiry."""
        config = PersistenceConfig(backend="memory", enable_cache=True, cache_ttl=0.01)
        persistence = PersistenceLayer(config)

        await persistence.save("key1", "value1", ttl=0.01)

        import time

        time.sleep(0.02)

        result = await persistence.load("key1")
        assert result == "value1"

    @pytest.mark.asyncio
    async def test_delete(self):
        """Test delete operation."""
        persistence = PersistenceLayer()

        await persistence.save("key1", "value1")
        result = await persistence.delete("key1")
        assert result is True

        result = await persistence.load("key1")
        assert result is None

    @pytest.mark.asyncio
    async def test_agent_state(self):
        """Test agent state storage."""
        persistence = PersistenceLayer()

        await persistence.save_agent_state("agent1", {"context": "test", "step": 1})
        state = await persistence.load_agent_state("agent1")

        assert state is not None
        assert state["context"] == "test"
        assert "saved_at" in state

    @pytest.mark.asyncio
    async def test_conversation_storage(self):
        """Test conversation storage."""
        persistence = PersistenceLayer()

        messages = [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi!"},
        ]

        await persistence.save_conversation("conv1", messages)
        loaded = await persistence.load_conversation("conv1")

        assert loaded is not None
        assert len(loaded) == 2

    @pytest.mark.asyncio
    async def test_json_operations(self):
        """Test JSON save/load."""
        persistence = PersistenceLayer()

        data = {"nested": {"key": "value"}, "list": [1, 2, 3]}

        await persistence.save_json("json_key", data)
        result = await persistence.load_json("json_key")

        assert result == data

    @pytest.mark.asyncio
    async def test_list_keys(self):
        """Test listing keys."""
        persistence = PersistenceLayer()

        await persistence.save("agent:1:x", "v1")
        await persistence.save("agent:2:x", "v2")
        await persistence.save("other", "v3")

        keys = await persistence.list_keys("agent:")
        assert len(keys) == 2

    @pytest.mark.asyncio
    async def test_clear_cache(self):
        """Test clearing cache."""
        persistence = PersistenceLayer(PersistenceConfig(enable_cache=True))

        await persistence.save("key1", "value1")
        await persistence.clear_cache()

    @pytest.mark.asyncio
    async def test_clear_all(self):
        """Test clearing all data."""
        persistence = PersistenceLayer()

        await persistence.save("key1", "value1")
        await persistence.save("key2", "value2")
        await persistence.clear_all()

        assert await persistence.load("key1") is None
        assert await persistence.load("key2") is None

    @pytest.mark.asyncio
    async def test_get_stats(self):
        """Test getting statistics."""
        persistence = PersistenceLayer()

        await persistence.save("k1", "v1")
        await persistence.load("k1")

        stats = persistence.get_stats()
        assert stats["saves"] == 1
        assert stats["loads"] == 1
