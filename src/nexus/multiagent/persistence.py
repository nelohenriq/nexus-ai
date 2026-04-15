"""Persistence Layer - Multi-backend storage."""

import asyncio
import json
import threading
import logging
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from abc import ABC, abstractmethod
from datetime import datetime
import time

logger = logging.getLogger(__name__)


@dataclass
class PersistenceConfig:
    """Configuration for persistence."""

    backend: str = "sqlite"
    sqlite_path: str = ":memory:"
    redis_url: Optional[str] = None
    vector_db_url: Optional[str] = None
    enable_cache: bool = True
    cache_ttl: float = 3600.0


class StorageBackend(ABC):
    """Abstract storage backend."""

    @abstractmethod
    async def save(self, key: str, value: Any) -> bool:
        """Save a value."""
        pass

    @abstractmethod
    async def load(self, key: str) -> Optional[Any]:
        """Load a value."""
        pass

    @abstractmethod
    async def delete(self, key: str) -> bool:
        """Delete a value."""
        pass

    @abstractmethod
    async def exists(self, key: str) -> bool:
        """Check if key exists."""
        pass

    @abstractmethod
    async def list_keys(self, prefix: str = "") -> List[str]:
        """List keys with prefix."""
        pass


class MemoryBackend(StorageBackend):
    """In-memory storage backend."""

    def __init__(self):
        self._store: Dict[str, Any] = {}
        self._lock = threading.RLock()

    async def save(self, key: str, value: Any) -> bool:
        with self._lock:
            self._store[key] = value
            return True

    async def load(self, key: str) -> Optional[Any]:
        with self._lock:
            return self._store.get(key)

    async def delete(self, key: str) -> bool:
        with self._lock:
            if key in self._store:
                del self._store[key]
                return True
            return False

    async def exists(self, key: str) -> bool:
        with self._lock:
            return key in self._store

    async def list_keys(self, prefix: str = "") -> List[str]:
        with self._lock:
            if prefix:
                return [k for k in self._store.keys() if k.startswith(prefix)]
            return list(self._store.keys())


class SQLiteBackend(StorageBackend):
    """SQLite storage backend."""

    def __init__(self, path: str = ":memory:"):
        self._path = path
        self._lock = threading.RLock()
        self._initialized = False

    def _init_db(self) -> None:
        """Initialize database."""
        if self._initialized:
            return

        import sqlite3

        self._conn = sqlite3.connect(self._path, check_same_thread=False)
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS storage (
                key TEXT PRIMARY KEY,
                value TEXT,
                created_at REAL,
                updated_at REAL
            )
        """)
        self._conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_key_prefix ON storage(key)
        """)
        self._conn.commit()
        self._initialized = True

    async def save(self, key: str, value: Any) -> bool:
        self._init_db()
        with self._lock:
            import sqlite3

            now = time.time()
            serialized = json.dumps(value) if not isinstance(value, str) else value
            try:
                self._conn.execute(
                    """
                    INSERT OR REPLACE INTO storage (key, value, created_at, updated_at)
                    VALUES (?, ?, COALESCE((SELECT created_at FROM storage WHERE key = ?), ?), ?)
                    """,
                    (key, serialized, key, now, now),
                )
                self._conn.commit()
                return True
            except Exception as e:
                logger.error(f"SQLite save error: {e}")
                return False

    async def load(self, key: str) -> Optional[Any]:
        self._init_db()
        with self._lock:
            cursor = self._conn.execute(
                "SELECT value FROM storage WHERE key = ?",
                (key,),
            )
            row = cursor.fetchone()
            if row:
                try:
                    return json.loads(row[0])
                except json.JSONDecodeError:
                    return row[0]
            return None

    async def delete(self, key: str) -> bool:
        self._init_db()
        with self._lock:
            cursor = self._conn.execute(
                "DELETE FROM storage WHERE key = ?",
                (key,),
            )
            self._conn.commit()
            return cursor.rowcount > 0

    async def exists(self, key: str) -> bool:
        self._init_db()
        with self._lock:
            cursor = self._conn.execute(
                "SELECT 1 FROM storage WHERE key = ?",
                (key,),
            )
            return cursor.fetchone() is not None

    async def list_keys(self, prefix: str = "") -> List[str]:
        self._init_db()
        with self._lock:
            if prefix:
                cursor = self._conn.execute(
                    "SELECT key FROM storage WHERE key LIKE ?",
                    (prefix + "%",),
                )
            else:
                cursor = self._conn.execute("SELECT key FROM storage")
            return [row[0] for row in cursor.fetchall()]


class PersistenceLayer:
    """Unified persistence layer with multiple backends."""

    def __init__(self, config: Optional[PersistenceConfig] = None):
        self.config = config or PersistenceConfig()
        self._primary: StorageBackend
        self._cache: Optional[MemoryBackend] = None
        self._lock = threading.RLock()
        self._stats = {
            "saves": 0,
            "loads": 0,
            "cache_hits": 0,
            "cache_misses": 0,
        }

        self._init_backends()

    def _init_backends(self) -> None:
        """Initialize storage backends."""
        if self.config.backend == "sqlite":
            self._primary = SQLiteBackend(self.config.sqlite_path)
        else:
            self._primary = MemoryBackend()

        if self.config.enable_cache:
            self._cache = MemoryBackend()

    async def save(self, key: str, value: Any, ttl: Optional[float] = None) -> bool:
        """Save a value with optional TTL."""
        self._stats["saves"] += 1

        result = await self._primary.save(key, value)

        if result and self._cache:
            cache_value = {
                "value": value,
                "expires_at": time.time() + (ttl or self.config.cache_ttl) if ttl else None,
            }
            await self._cache.save(key, cache_value)

        return result

    async def load(self, key: str) -> Optional[Any]:
        """Load a value."""
        self._stats["loads"] += 1

        if self._cache:
            cached = await self._cache.load(key)
            if cached:
                if cached.get("expires_at") and time.time() > cached["expires_at"]:
                    await self._cache.delete(key)
                else:
                    self._stats["cache_hits"] += 1
                    return cached.get("value")

            self._stats["cache_misses"] += 1

        value = await self._primary.load(key)

        if value is not None and self._cache:
            cache_value = {
                "value": value,
                "expires_at": time.time() + self.config.cache_ttl,
            }
            await self._cache.save(key, cache_value)

        return value

    async def delete(self, key: str) -> bool:
        """Delete a value."""
        if self._cache:
            await self._cache.delete(key)
        return await self._primary.delete(key)

    async def exists(self, key: str) -> bool:
        """Check if key exists."""
        return await self._primary.exists(key)

    async def list_keys(self, prefix: str = "") -> List[str]:
        """List keys with prefix."""
        return await self._primary.list_keys(prefix)

    async def save_json(self, key: str, value: Dict[str, Any]) -> bool:
        """Save JSON data."""
        return await self.save(key, value)

    async def load_json(self, key: str) -> Optional[Dict[str, Any]]:
        """Load JSON data."""
        value = await self.load(key)
        if isinstance(value, dict):
            return value
        return None

    async def save_agent_state(
        self,
        agent_id: str,
        state: Dict[str, Any],
    ) -> bool:
        """Save agent state."""
        key = f"agent:{agent_id}:state"
        state["saved_at"] = time.time()
        return await self.save(key, state)

    async def load_agent_state(self, agent_id: str) -> Optional[Dict[str, Any]]:
        """Load agent state."""
        key = f"agent:{agent_id}:state"
        return await self.load_json(key)

    async def save_conversation(
        self,
        conversation_id: str,
        messages: List[Dict[str, Any]],
    ) -> bool:
        """Save conversation history."""
        key = f"conversation:{conversation_id}"
        return await self.save(key, {"messages": messages, "saved_at": time.time()})

    async def load_conversation(
        self,
        conversation_id: str,
    ) -> Optional[List[Dict[str, Any]]]:
        """Load conversation history."""
        key = f"conversation:{conversation_id}"
        data = await self.load_json(key)
        return data.get("messages") if data else None

    def get_stats(self) -> Dict[str, Any]:
        """Get persistence statistics."""
        with self._lock:
            total = self._stats["cache_hits"] + self._stats["cache_misses"]
            hit_rate = self._stats["cache_hits"] / total if total > 0 else 0
            return {
                **self._stats,
                "cache_hit_rate": hit_rate,
                "backend": self.config.backend,
            }

    async def clear_cache(self) -> None:
        """Clear the cache."""
        if self._cache:
            keys = await self._cache.list_keys()
            for key in keys:
                await self._cache.delete(key)

    async def clear_all(self) -> None:
        """Clear all data."""
        keys = await self._primary.list_keys()
        for key in keys:
            await self._primary.delete(key)
        if self._cache:
            await self.clear_cache()
