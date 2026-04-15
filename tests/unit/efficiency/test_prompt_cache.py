"""Unit tests for PromptCache."""

import pytest
import time
from nexus.efficiency.prompt_cache import PromptCache, CacheEntry, CacheStats


class TestPromptCache:
    """Tests for PromptCache class."""

    def test_basic_set_get(self):
        """Test basic set and get operations."""
        cache = PromptCache(max_size=100)

        cache.set("What is 2+2?", "4")

        response, found = cache.get("What is 2+2?")
        assert found is True
        assert response == "4"

    def test_cache_miss(self):
        """Test cache miss returns None."""
        cache = PromptCache()

        response, found = cache.get("nonexistent prompt")
        assert found is False
        assert response is None

    def test_ttl_expiration(self):
        """Test that entries expire after TTL."""
        cache = PromptCache(default_ttl_seconds=0.1)

        cache.set("test prompt", "test response")

        response, found = cache.get("test prompt")
        assert found is True
        assert response == "test response"

        time.sleep(0.15)

        response, found = cache.get("test prompt")
        assert found is False
        assert response is None

    def test_custom_ttl(self):
        """Test custom TTL per entry."""
        cache = PromptCache(default_ttl_seconds=3600)

        cache.set("short lived", "data", ttl_seconds=0.1)
        cache.set("long lived", "data2")

        time.sleep(0.15)

        response, found = cache.get("short lived")
        assert found is False

        response, found = cache.get("long lived")
        assert found is True

    def test_max_size_eviction(self):
        """Test LRU eviction when max size reached."""
        cache = PromptCache(max_size=3)

        cache.set("prompt1", "response1")
        cache.set("prompt2", "response2")
        cache.set("prompt3", "response3")

        assert cache.get_size() == 3

        cache.set("prompt4", "response4")

        assert cache.get_size() == 3

        response, found = cache.get("prompt1")
        assert found is False

        response, found = cache.get("prompt2")
        assert found is True

    def test_lru_ordering(self):
        """Test that LRU ordering works correctly."""
        cache = PromptCache(max_size=3)

        cache.set("a", "1")
        cache.set("b", "2")
        cache.set("c", "3")

        cache.get("a")

        cache.set("d", "4")

        assert cache.has("a")
        assert not cache.has("b")
        assert cache.has("c")
        assert cache.has("d")

    def test_delete(self):
        """Test explicit deletion."""
        cache = PromptCache()

        cache.set("to_delete", "value")
        assert cache.has("to_delete")

        result = cache.delete("to_delete")
        assert result is True
        assert not cache.has("to_delete")

        result = cache.delete("nonexistent")
        assert result is False

    def test_clear(self):
        """Test clearing the cache."""
        cache = PromptCache()

        cache.set("a", "1")
        cache.set("b", "2")
        cache.set("c", "3")

        cache.clear()

        assert cache.get_size() == 0
        assert not cache.has("a")

    def test_statistics(self):
        """Test cache statistics tracking."""
        cache = PromptCache()

        cache.set("prompt1", "response1")

        cache.get("prompt1")
        cache.get("prompt1")
        cache.get("nonexistent")

        stats = cache.get_stats()
        assert stats.hits == 2
        assert stats.misses == 1
        assert stats.hit_rate == pytest.approx(2 / 3)

    def test_eviction_stats(self):
        """Test that evictions are tracked."""
        cache = PromptCache(max_size=2)

        cache.set("a", "1")
        cache.set("b", "2")
        cache.set("c", "3")

        stats = cache.get_stats()
        assert stats.evictions == 1

    def test_metadata(self):
        """Test storing metadata with entries."""
        cache = PromptCache()

        metadata = {"model": "gpt-4", "tokens": 150}
        cache.set("prompt", "response", metadata=metadata)

        cache._lock.acquire()
        try:
            prompt_hash = cache._hash_prompt("prompt")
            entry = cache._cache[prompt_hash]
            assert entry.metadata == metadata
        finally:
            cache._lock.release()

    def test_access_count(self):
        """Test that access count is tracked."""
        cache = PromptCache()

        cache.set("prompt", "response")

        for _ in range(5):
            cache.get("prompt")

        cache._lock.acquire()
        try:
            prompt_hash = cache._hash_prompt("prompt")
            entry = cache._cache[prompt_hash]
            assert entry.access_count == 5
        finally:
            cache._lock.release()

    def test_same_prompt_overwrites(self):
        """Test that setting same prompt overwrites previous entry."""
        cache = PromptCache()

        cache.set("prompt", "response1")
        cache.set("prompt", "response2")

        response, found = cache.get("prompt")
        assert found is True
        assert response == "response2"

        assert cache.get_size() == 1

    def test_prune_expired(self):
        """Test pruning expired entries."""
        cache = PromptCache(default_ttl_seconds=0.1)

        cache.set("expired1", "v1")
        cache.set("expired2", "v2")
        cache.set("long_lived", "v3", ttl_seconds=3600)

        time.sleep(0.15)

        pruned = cache.prune_expired()

        assert pruned == 2
        assert cache.has("long_lived")
        assert not cache.has("expired1")

    def test_thread_safety(self):
        """Test that cache is thread-safe."""
        import threading

        cache = PromptCache(max_size=100)
        errors = []

        def writer(start, count):
            try:
                for i in range(count):
                    cache.set(f"prompt_{start + i}", f"response_{start + i}")
            except Exception as e:
                errors.append(e)

        def reader(start, count):
            try:
                for i in range(count):
                    cache.get(f"prompt_{start + i}")
            except Exception as e:
                errors.append(e)

        threads = [
            threading.Thread(target=writer, args=(0, 50)),
            threading.Thread(target=writer, args=(50, 50)),
            threading.Thread(target=reader, args=(0, 50)),
            threading.Thread(target=reader, args=(50, 50)),
        ]

        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0
