"""Persistence layer for NEXUS agents."""

import json
import logging
from typing import Dict, Any, Optional, List
from pathlib import Path
from dataclasses import asdict
import asyncio
import aiosqlite

from nexus.core.agent import AgentConfig
from nexus.core.checkpoint import CheckpointManager

logger = logging.getLogger(__name__)


class StorageBackend:
    """Abstract storage backend."""

    async def save(self, key: str, data: Dict[str, Any]) -> None:
        raise NotImplementedError

    async def load(self, key: str) -> Optional[Dict[str, Any]]:
        raise NotImplementedError

    async def delete(self, key: str) -> bool:
        raise NotImplementedError

    async def list_keys(self, prefix: str = "") -> List[str]:
        raise NotImplementedError


class FileStorage(StorageBackend):
    """File-based storage backend."""

    def __init__(self, storage_path: str):
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)

    def _get_file_path(self, key: str) -> Path:
        safe_key = key.replace("/", "_").replace(":", "_")
        return self.storage_path / f"{safe_key}.json"

    async def save(self, key: str, data: Dict[str, Any]) -> None:
        file_path = self._get_file_path(key)
        content = json.dumps(data, indent=2, default=str)
        await asyncio.to_thread(file_path.write_text, content)
        logger.debug(f"Saved to {file_path}")

    async def load(self, key: str) -> Optional[Dict[str, Any]]:
        file_path = self._get_file_path(key)
        if not file_path.exists():
            return None
        content = await asyncio.to_thread(file_path.read_text)
        return json.loads(content)

    async def delete(self, key: str) -> bool:
        file_path = self._get_file_path(key)
        if file_path.exists():
            file_path.unlink()
            return True
        return False

    async def list_keys(self, prefix: str = "") -> List[str]:
        pattern = f"{prefix}*.json" if prefix else "*.json"
        files = self.storage_path.glob(pattern)
        return [f.stem for f in files]


class SQLiteStorage(StorageBackend):
    """SQLite-based storage backend."""

    def __init__(self, db_path: str):
        self.db_path = db_path
        self._db: Optional[aiosqlite.Connection] = None

    async def _get_db(self) -> aiosqlite.Connection:
        if self._db is None:
            self._db = await aiosqlite.connect(self.db_path)
            await self._db.execute(
                "CREATE TABLE IF NOT EXISTS nexus_storage (key TEXT PRIMARY KEY, data TEXT)"
            )
            await self._db.commit()
        return self._db

    async def save(self, key: str, data: Dict[str, Any]) -> None:
        db = await self._get_db()
        content = json.dumps(data, default=str)
        await db.execute(
            "INSERT OR REPLACE INTO nexus_storage (key, data) VALUES (?, ?)",
            (key, content),
        )
        await db.commit()
        logger.debug(f"Saved to SQLite: {key}")

    async def load(self, key: str) -> Optional[Dict[str, Any]]:
        db = await self._get_db()
        async with db.execute("SELECT data FROM nexus_storage WHERE key = ?", (key,)) as cursor:
            row = await cursor.fetchone()
            if row:
                return json.loads(row[0])
        return None

    async def delete(self, key: str) -> bool:
        db = await self._get_db()
        cursor = await db.execute("DELETE FROM nexus_storage WHERE key = ?", (key,))
        await db.commit()
        return cursor.rowcount > 0

    async def list_keys(self, prefix: str = "") -> List[str]:
        db = await self._get_db()
        query = "SELECT key FROM nexus_storage"
        params = []
        if prefix:
            query += " WHERE key LIKE ?"
            params = [f"{prefix}%"]
        async with db.execute(query, params) as cursor:
            rows = await cursor.fetchall()
            return [row[0] for row in rows]

    async def close(self) -> None:
        if self._db:
            await self._db.close()
            self._db = None


class AgentPersistence:
    """Persistence for agents and their state."""

    def __init__(self, backend: StorageBackend):
        self.backend = backend
        self.checkpoint = CheckpointManager()

    async def save_agent(
        self,
        agent_id: str,
        config: AgentConfig,
        messages: List[Dict[str, Any]],
        metadata: Dict[str, Any] = None,
    ) -> None:
        """Save agent state."""
        data = {
            "agent_id": agent_id,
            "config": asdict(config),
            "messages": messages,
            "metadata": metadata or {},
        }
        await self.backend.save(f"agent:{agent_id}", data)
        logger.info(f"Saved agent: {agent_id}")

    async def load_agent(self, agent_id: str) -> Optional[Dict[str, Any]]:
        """Load agent state."""
        data = await self.backend.load(f"agent:{agent_id}")
        if data:
            logger.info(f"Loaded agent: {agent_id}")
        return data

    async def delete_agent(self, agent_id: str) -> bool:
        """Delete agent state."""
        result = await self.backend.delete(f"agent:{agent_id}")
        if result:
            logger.info(f"Deleted agent: {agent_id}")
        return result

    async def list_agents(self) -> List[str]:
        """List all saved agents."""
        keys = await self.backend.list_keys(prefix="agent:")
        return [k.replace("agent:", "") for k in keys]

    async def save_checkpoint(
        self,
        agent_id: str,
        state: Dict[str, Any],
    ) -> str:
        """Save agent checkpoint."""
        return await self.checkpoint.save(agent_id, state)

    async def load_checkpoint(
        self,
        agent_id: str,
        checkpoint_id: str,
    ) -> Optional[Dict[str, Any]]:
        """Load agent checkpoint."""
        return await self.checkpoint.load(agent_id, checkpoint_id)

    async def list_checkpoints(self, agent_id: str) -> List[str]:
        """List agent checkpoints."""
        return await self.checkpoint.list_checkpoints(agent_id)


def create_persistence(storage_type: str = "file", path: str = None) -> AgentPersistence:
    """Create a persistence layer."""
    if path is None:
        path = str(Path.home() / ".nexus" / "storage")

    if storage_type == "sqlite":
        backend = SQLiteStorage(path if path.endswith(".db") else f"{path}.db")
    else:
        backend = FileStorage(path)

    return AgentPersistence(backend)
