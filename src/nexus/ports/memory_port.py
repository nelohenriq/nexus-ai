"""Memory Port - Protocol for memory adapters."""

from typing import Any, Dict, List, Optional
from dataclasses import dataclass
from datetime import datetime


@dataclass
class MemoryEntry:
    """A memory entry."""

    id: str
    content: str
    metadata: Dict[str, Any]
    created_at: datetime
    relevance: float = 0.0


class MemoryPort:
    """Port protocol for memory adapters."""

    async def add(self, entry: MemoryEntry) -> str:
        """Add a memory entry."""
        raise NotImplementedError

    async def get(self, entry_id: str) -> Optional[MemoryEntry]:
        """Get a memory entry by ID."""
        raise NotImplementedError

    async def search(
        self,
        query: str,
        limit: int = 5,
        min_relevance: float = 0.0,
    ) -> List[MemoryEntry]:
        """Search memory."""
        raise NotImplementedError

    async def delete(self, entry_id: str) -> bool:
        """Delete a memory entry."""
        raise NotImplementedError

    async def clear(self) -> None:
        """Clear all memory."""
        raise NotImplementedError
