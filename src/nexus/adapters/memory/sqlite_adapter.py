"""SQLite memory adapter."""

import aiosqlite
import json
from typing import List, Optional
from datetime import datetime

from nexus.ports.memory_port import MemoryEntry, MemoryPort


class SQLiteAdapter(MemoryPort):
    """SQLite-backed memory storage."""

    def __init__(self, path: str = ":memory:"):
        self.path = path
        self._db: Optional[aiosqlite.Connection] = None

    async def _get_db(self) -> aiosqlite.Connection:
        if self._db is None:
            self._db = await aiosqlite.connect(self.path)
            await self._db.execute(
                """
                CREATE TABLE IF NOT EXISTS memory_entries (
                    id TEXT PRIMARY KEY,
                    content TEXT NOT NULL,
                    metadata TEXT,
                    created_at TEXT,
                    relevance REAL DEFAULT 0.0
                )
                """
            )
            await self._db.commit()
        return self._db

    async def add(self, entry: MemoryEntry) -> str:
        db = await self._get_db()
        metadata_json = json.dumps(entry.metadata, default=str)
        await db.execute(
            "INSERT OR REPLACE INTO memory_entries VALUES (?, ?, ?, ?, ?)",
            (entry.id, entry.content, metadata_json, entry.created_at.isoformat(), entry.relevance),
        )
        await db.commit()
        return entry.id

    async def get(self, entry_id: str) -> Optional[MemoryEntry]:
        db = await self._get_db()
        async with db.execute(
            "SELECT id, content, metadata, created_at, relevance FROM memory_entries WHERE id = ?",
            (entry_id,),
        ) as cursor:
            row = await cursor.fetchone()
            if row:
                return MemoryEntry(
                    id=row[0],
                    content=row[1],
                    metadata=json.loads(row[2]) if row[2] else {},
                    created_at=datetime.fromisoformat(row[3]),
                    relevance=row[4],
                )
        return None

    async def search(
        self,
        query: str,
        limit: int = 5,
        min_relevance: float = 0.0,
    ) -> List[MemoryEntry]:
        db = await self._get_db()
        async with db.execute(
            """
            SELECT id, content, metadata, created_at, relevance 
            FROM memory_entries 
            WHERE content LIKE ? AND relevance >= ?
            ORDER BY relevance DESC
            LIMIT ?
            """,
            (f"%{query}%", min_relevance, limit),
        ) as cursor:
            rows = await cursor.fetchall()
            return [
                MemoryEntry(
                    id=row[0],
                    content=row[1],
                    metadata=json.loads(row[2]) if row[2] else {},
                    created_at=datetime.fromisoformat(row[3]),
                    relevance=row[4],
                )
                for row in rows
            ]

    async def delete(self, entry_id: str) -> bool:
        db = await self._get_db()
        cursor = await db.execute("DELETE FROM memory_entries WHERE id = ?", (entry_id,))
        await db.commit()
        return cursor.rowcount > 0

    async def clear(self) -> None:
        db = await self._get_db()
        await db.execute("DELETE FROM memory_entries")
        await db.commit()

    async def close(self) -> None:
        if self._db:
            await self._db.close()
            self._db = None
