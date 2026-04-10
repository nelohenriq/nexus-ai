"""Memory management for agents."""

from typing import List, Optional, Dict, Any
from datetime import datetime

from nexus.ports.memory_port import MemoryEntry, MemoryPort


class MemoryManager:
    """Manage agent memory with persistence."""

    def __init__(self, memory_port: MemoryPort):
        self.port = memory_port

    async def add_interaction(
        self, role: str, content: str, metadata: Dict[str, Any] = None
    ) -> str:
        """Add an interaction to memory."""
        entry = MemoryEntry(
            id=f"{role}_{datetime.now().timestamp()}",
            content=content,
            metadata=metadata or {"role": role},
            created_at=datetime.now(),
        )
        return await self.port.add(entry)

    async def get_recent(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get recent interactions."""
        results = await self.port.search("", limit=limit, min_relevance=0.0)
        return [
            {
                "role": e.metadata.get("role", "unknown"),
                "content": e.content,
                "created_at": e.created_at.isoformat(),
            }
            for e in results
        ]

    async def search_memory(self, query: str, limit: int = 5) -> List[MemoryEntry]:
        """Search memory for relevant entries."""
        return await self.port.search(query, limit=limit)

    async def clear_memory(self) -> None:
        """Clear all memory."""
        await self.port.clear()
