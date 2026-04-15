"""Prompt Cache - Prefix-based caching with TTL and deduplication."""

import hashlib
import time
import threading
from typing import Optional, Dict, Any, Tuple
from dataclasses import dataclass, field
from collections import OrderedDict


@dataclass
class CacheStats:
    """Statistics for cache operations."""

    hits: int = 0
    misses: int = 0
    evictions: int = 0
    size: int = 0

    @property
    def hit_rate(self) -> float:
        total = self.hits + self.misses
        return self.hits / total if total > 0 else 0.0


@dataclass
class CacheEntry:
    """A cached prompt response."""

    prompt_hash: str
    prefix_hash: str
    response: Any
    created_at: float
    expires_at: float
    metadata: Dict[str, Any] = field(default_factory=dict)
    access_count: int = 0
    last_accessed: float = field(default_factory=time.time)


class PromptCache:
    """Prefix-based LRU cache for LLM prompts with TTL support."""

    def __init__(
        self,
        max_size: int = 1000,
        default_ttl_seconds: float = 3600.0,
        prefix_length: int = 64,
    ):
        self.max_size = max_size
        self.default_ttl_seconds = default_ttl_seconds
        self.prefix_length = prefix_length
        self._cache: OrderedDict[str, CacheEntry] = OrderedDict()
        self._prefix_index: Dict[str, set] = {}
        self._stats = CacheStats()
        self._lock = threading.RLock()

    def _hash_prompt(self, prompt: str) -> str:
        """Generate SHA256 hash for prompt."""
        return hashlib.sha256(prompt.encode("utf-8")).hexdigest()

    def _get_prefix_hash(self, prompt: str) -> str:
        """Get hash of prompt prefix for similarity matching."""
        prefix = prompt[: self.prefix_length]
        return hashlib.sha256(prefix.encode("utf-8")).hexdigest()

    def _is_expired(self, entry: CacheEntry) -> bool:
        """Check if cache entry is expired."""
        return time.time() > entry.expires_at

    def _evict_oldest(self) -> None:
        """Evict oldest entry from cache."""
        if not self._cache:
            return

        oldest_key, oldest_entry = self._cache.popitem(last=False)
        self._stats.evictions += 1
        self._stats.size -= 1

        prefix = oldest_entry.prefix_hash
        if prefix in self._prefix_index:
            self._prefix_index[prefix].discard(oldest_key)
            if not self._prefix_index[prefix]:
                del self._prefix_index[prefix]

    def _cleanup_expired(self) -> None:
        """Remove expired entries from cache."""
        now = time.time()
        expired_keys = [k for k, v in self._cache.items() if v.expires_at <= now]
        for key in expired_keys:
            self._remove_entry(key)

    def _remove_entry(self, key: str) -> None:
        """Remove a specific entry from cache."""
        if key not in self._cache:
            return

        entry = self._cache.pop(key)
        self._stats.size -= 1

        prefix = entry.prefix_hash
        if prefix in self._prefix_index:
            self._prefix_index[prefix].discard(key)
            if not self._prefix_index[prefix]:
                del self._prefix_index[prefix]

    def get(self, prompt: str, check_prefix: bool = False) -> Tuple[Optional[Any], bool]:
        """Get cached response for prompt.

        Args:
            prompt: The prompt to look up
            check_prefix: If True, also check for prefix matches

        Returns:
            Tuple of (response, found) where response is None if not found
        """
        with self._lock:
            prompt_hash = self._hash_prompt(prompt)

            if prompt_hash in self._cache:
                entry = self._cache[prompt_hash]

                if self._is_expired(entry):
                    self._remove_entry(prompt_hash)
                    self._stats.misses += 1
                    return None, False

                entry.access_count += 1
                entry.last_accessed = time.time()
                self._cache.move_to_end(prompt_hash)
                self._stats.hits += 1
                return entry.response, True

            if check_prefix:
                prefix_hash = self._get_prefix_hash(prompt)
                if prefix_hash in self._prefix_index:
                    for key in self._prefix_index[prefix_hash]:
                        entry = self._cache.get(key)
                        if entry and not self._is_expired(entry):
                            entry.access_count += 1
                            entry.last_accessed = time.time()
                            self._cache.move_to_end(key)
                            self._stats.hits += 1
                            return entry.response, True

            self._stats.misses += 1
            return None, False

    def set(
        self,
        prompt: str,
        response: Any,
        ttl_seconds: Optional[float] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Cache a prompt response.

        Args:
            prompt: The prompt to cache
            response: The response to cache
            ttl_seconds: Time-to-live in seconds (uses default if None)
            metadata: Optional metadata to store with entry
        """
        with self._lock:
            ttl = ttl_seconds or self.default_ttl_seconds
            now = time.time()

            prompt_hash = self._hash_prompt(prompt)
            prefix_hash = self._get_prefix_hash(prompt)

            while len(self._cache) >= self.max_size:
                self._evict_oldest()

            entry = CacheEntry(
                prompt_hash=prompt_hash,
                prefix_hash=prefix_hash,
                response=response,
                created_at=now,
                expires_at=now + ttl,
                metadata=metadata or {},
                access_count=0,
                last_accessed=now,
            )

            if prompt_hash in self._cache:
                old_entry = self._cache[prompt_hash]
                if old_entry.prefix_hash in self._prefix_index:
                    self._prefix_index[old_entry.prefix_hash].discard(prompt_hash)
                del self._cache[prompt_hash]
            else:
                self._stats.size += 1

            self._cache[prompt_hash] = entry

            if prefix_hash not in self._prefix_index:
                self._prefix_index[prefix_hash] = set()
            self._prefix_index[prefix_hash].add(prompt_hash)

    def delete(self, prompt: str) -> bool:
        """Delete a cached prompt.

        Returns:
            True if entry was deleted, False if not found
        """
        with self._lock:
            prompt_hash = self._hash_prompt(prompt)
            if prompt_hash in self._cache:
                self._remove_entry(prompt_hash)
                return True
            return False

    def clear(self) -> None:
        """Clear all cached entries."""
        with self._lock:
            self._cache.clear()
            self._prefix_index.clear()
            self._stats.size = 0

    def get_stats(self) -> CacheStats:
        """Get cache statistics."""
        with self._lock:
            return CacheStats(
                hits=self._stats.hits,
                misses=self._stats.misses,
                evictions=self._stats.evictions,
                size=self._stats.size,
            )

    def get_size(self) -> int:
        """Get current cache size."""
        with self._lock:
            return len(self._cache)

    def has(self, prompt: str) -> bool:
        """Check if prompt is cached (and not expired)."""
        with self._lock:
            prompt_hash = self._hash_prompt(prompt)
            if prompt_hash in self._cache:
                entry = self._cache[prompt_hash]
                if not self._is_expired(entry):
                    return True
                self._remove_entry(prompt_hash)
            return False

    def prune_expired(self) -> int:
        """Remove all expired entries.

        Returns:
            Number of entries removed
        """
        with self._lock:
            initial_size = len(self._cache)
            self._cleanup_expired()
            return initial_size - len(self._cache)
