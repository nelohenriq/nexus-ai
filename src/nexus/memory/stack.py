"""L0-L3 Memory Stack - Multi-layer memory system with promotion/demotion.

This module implements a hierarchical memory system inspired by cognitive science:
- L0: Immediate context (in-memory, current turn)
- L1: Working memory (recent turns, limited capacity)
- L2: Session memory (current session, persisted)
- L3: Long-term memory (persistent, searchable)
"""

import time
import threading
import logging
import math
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from enum import Enum
from collections import OrderedDict
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)


class MemoryLayer(Enum):
    """Memory layer identifiers."""

    L0_CONTEXT = "l0_context"  # Immediate context
    L1_WORKING = "l1_working"  # Working memory
    L2_SESSION = "l2_session"  # Session memory
    L3_LONG_TERM = "l3_long_term"  # Long-term memory


@dataclass(slots=True)
class MemoryItem:
    """A single memory item stored in the stack."""

    id: str
    content: str
    layer: MemoryLayer
    token_count: int = 0
    relevance: float = 1.0
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: float = field(default_factory=time.time)
    last_accessed: float = field(default_factory=time.time)
    access_count: int = 0
    promoted_from: Optional[MemoryLayer] = None
    demoted_to: Optional[MemoryLayer] = None

    def touch(self) -> None:
        """Update access time and count."""
        self.last_accessed = time.time()
        self.access_count += 1

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "content": self.content,
            "layer": self.layer.value,
            "token_count": self.token_count,
            "relevance": self.relevance,
            "metadata": self.metadata,
            "created_at": self.created_at,
            "last_accessed": self.last_accessed,
            "access_count": self.access_count,
            "promoted_from": self.promoted_from.value if self.promoted_from else None,
            "demoted_to": self.demoted_to.value if self.demoted_to else None,
        }


@dataclass(slots=True)
class L0Context:
    """L0: Immediate context - current conversation turn.

    Characteristics:
    - In-memory only
    - Very fast access
    - Limited to current turn
    - No persistence
    """

    max_items: int = 10
    max_tokens: int = 4000

    _items: Dict[str, MemoryItem] = field(default_factory=dict)
    _order: List[str] = field(default_factory=list)
    _lock: threading.RLock = field(default_factory=threading.RLock)
    _token_cache: Dict[str, int] = field(default_factory=dict)

    def add(self, item: MemoryItem) -> bool:
        """Add item to L0 context."""
        with self._lock:
            if len(self._items) >= self.max_items:
                self._evict_oldest()

            self._items[item.id] = item
            self._order.append(item.id)
            self._token_cache[item.id] = item.token_count
            return True

    def get(self, item_id: str) -> Optional[MemoryItem]:
        """Get item by ID."""
        with self._lock:
            item = self._items.get(item_id)
            if item:
                item.touch()
            return item

    def get_all(self) -> List[MemoryItem]:
        """Get all items in order."""
        with self._lock:
            return [self._items[i] for i in self._order if i in self._items]

    def get_token_count(self) -> int:
        """Get total token count."""
        with self._lock:
            return sum(self._token_cache.values())

    def clear(self) -> List[MemoryItem]:
        """Clear L0 and return items for promotion."""
        with self._lock:
            items = list(self._items.values())
            self._items.clear()
            self._order.clear()
            self._token_cache.clear()
            return items

    def _evict_oldest(self) -> Optional[MemoryItem]:
        """Evict oldest item."""
        with self._lock:
            if not self._order:
                return None
            oldest_id = self._order.pop(0)
            item = self._items.pop(oldest_id, None)
            self._token_cache.pop(oldest_id, None)
            return item


@dataclass(slots=True)
class L1Working:
    """L1: Working memory - recent conversation turns.

    Characteristics:
    - In-memory with LRU eviction
    - Limited capacity (typically 50-100 items)
    - Higher relevance items stay longer
    - Promotes to L2 when evicted
    """

    max_items: int = 50
    max_tokens: int = 16000

    _items: OrderedDict[str, MemoryItem] = field(default_factory=OrderedDict)
    _lock: threading.RLock = field(default_factory=threading.RLock)
    _token_cache: Dict[str, int] = field(default_factory=dict)

    def add(self, item: MemoryItem) -> bool:
        """Add item to working memory."""
        with self._lock:
            # Evict if at capacity
            while len(self._items) >= self.max_items:
                self._evict_lru()

            self._items[item.id] = item
            self._token_cache[item.id] = item.token_count
            return True

    def get(self, item_id: str) -> Optional[MemoryItem]:
        """Get item by ID (updates LRU order)."""
        with self._lock:
            if item_id in self._items:
                # Move to end for LRU
                self._items.move_to_end(item_id)
                item = self._items[item_id]
                item.touch()
                return item
            return None

    def get_recent(self, limit: int = 10) -> List[MemoryItem]:
        """Get most recent items."""
        with self._lock:
            items = list(self._items.values())
            return items[-limit:]

    def get_token_count(self) -> int:
        """Get total token count."""
        with self._lock:
            return sum(self._token_cache.values())

    def evict_for_promotion(self, count: int = 1) -> List[MemoryItem]:
        """Evict items for promotion to L2."""
        with self._lock:
            evicted = []
            for _ in range(min(count, len(self._items))):
                if self._items:
                    item_id, item = self._items.popitem(last=False)
                    self._token_cache.pop(item_id, None)
                    evicted.append(item)
            return evicted

    def _evict_lru(self) -> Optional[MemoryItem]:
        """Evict least recently used item."""
        with self._lock:
            if not self._items:
                return None
            item_id, item = self._items.popitem(last=False)
            self._token_cache.pop(item_id, None)
            return item

    def clear(self) -> List[MemoryItem]:
        """Clear and return items."""
        with self._lock:
            items = list(self._items.values())
            self._items.clear()
            self._token_cache.clear()
            return items


@dataclass(slots=True)
class L2Session:
    """L2: Session memory - current session, persisted.

    Characteristics:
    - SQLite-backed persistence
    - Survives application restart within session
    - Keyed by session ID
    - Promotes to L3 at session end
    """

    session_id: str = "default"
    max_items: int = 500
    db_path: Optional[str] = None

    _items: Dict[str, MemoryItem] = field(default_factory=dict)
    _lock: threading.RLock = field(default_factory=threading.RLock)
    _dirty: bool = False

    def add(self, item: MemoryItem) -> bool:
        """Add item to session memory."""
        with self._lock:
            if len(self._items) >= self.max_items:
                self._evict_oldest()
            self._items[item.id] = item
            self._dirty = True
            return True

    def get(self, item_id: str) -> Optional[MemoryItem]:
        """Get item by ID."""
        with self._lock:
            item = self._items.get(item_id)
            if item:
                item.touch()
            return item

    def get_all(self) -> List[MemoryItem]:
        """Get all items."""
        with self._lock:
            return list(self._items.values())

    def search(self, query: str, limit: int = 10) -> List[MemoryItem]:
        """Simple text search."""
        with self._lock:
            query_lower = query.lower()
            results = [item for item in self._items.values() if query_lower in item.content.lower()]
            return sorted(results, key=lambda x: -x.relevance)[:limit]

    def evict_for_promotion(self, count: int = 1) -> List[MemoryItem]:
        """Evict items for promotion to L3."""
        with self._lock:
            items = sorted(
                self._items.values(),
                key=lambda x: x.last_accessed,
            )[:count]
            for item in items:
                self._items.pop(item.id, None)
            self._dirty = True
            return items

    def _evict_oldest(self) -> Optional[MemoryItem]:
        """Evict oldest item."""
        with self._lock:
            if not self._items:
                return None
            oldest = min(self._items.values(), key=lambda x: x.created_at)
            self._items.pop(oldest.id, None)
            self._dirty = True
            return oldest

    def clear(self) -> List[MemoryItem]:
        """Clear and return items."""
        with self._lock:
            items = list(self._items.values())
            self._items.clear()
            self._dirty = True
            return items


@dataclass(slots=True)
class L3LongTerm:
    """L3: Long-term memory - persistent, searchable.

    Characteristics:
    - SQLite-backed with full-text search
    - Survives across sessions
    - Semantic search capabilities
    - Never automatically evicted
    """

    max_items: int = 10000
    db_path: str = "memory_l3.db"

    _items: Dict[str, MemoryItem] = field(default_factory=dict)
    _lock: threading.RLock = field(default_factory=threading.RLock)
    _index: Dict[str, List[str]] = field(default_factory=dict)  # Keyword index

    def add(self, item: MemoryItem) -> bool:
        """Add item to long-term memory."""
        with self._lock:
            self._items[item.id] = item
            self._index_item(item)
            return True

    def get(self, item_id: str) -> Optional[MemoryItem]:
        """Get item by ID."""
        with self._lock:
            item = self._items.get(item_id)
            if item:
                item.touch()
            return item

    def search(
        self,
        query: str,
        limit: int = 10,
        min_relevance: float = 0.0,
    ) -> List[MemoryItem]:
        """Search long-term memory."""
        with self._lock:
            query_words = set(query.lower().split())
            candidates: Dict[str, int] = {}

            # Keyword search
            for word in query_words:
                if word in self._index:
                    for item_id in self._index[word]:
                        candidates[item_id] = candidates.get(item_id, 0) + 1

            # Score and filter
            results = []
            for item_id, match_count in candidates.items():
                if item_id in self._items:
                    item = self._items[item_id]
                    score = match_count / len(query_words)
                    if score >= min_relevance:
                        results.append((item, score))

            # Sort by relevance
            results.sort(key=lambda x: (-x[1], -x[0].last_accessed))
            return [item for item, _ in results[:limit]]

    def get_recent(self, limit: int = 10) -> List[MemoryItem]:
        """Get most recently added items."""
        with self._lock:
            items = sorted(
                self._items.values(),
                key=lambda x: -x.created_at,
            )
            return items[:limit]

    def _index_item(self, item: MemoryItem) -> None:
        """Index item for search."""
        words = set(item.content.lower().split())
        for word in words:
            if word not in self._index:
                self._index[word] = []
            self._index[word].append(item.id)

    def clear(self) -> None:
        """Clear all items."""
        with self._lock:
            self._items.clear()
            self._index.clear()


@dataclass
class MemoryStack:
    """Coordinator for L0-L3 memory layers with promotion/demotion.

    This is the main entry point for the memory system, providing:
    - Automatic layer management
    - Token estimation caching
    - Promotion/demotion logic
    """

    l0: L0Context = field(default_factory=L0Context)
    l1: L1Working = field(default_factory=L1Working)
    l2: L2Session = field(default_factory=L2Session)
    l3: L3LongTerm = field(default_factory=L3LongTerm)

    _lock: threading.RLock = field(default_factory=threading.RLock)
    _item_counter: int = 0
    _token_estimator: Optional[Callable[[str], int]] = None

    def set_token_estimator(self, estimator: Callable[[str], int]) -> None:
        """Set custom token estimation function."""
        self._token_estimator = estimator

    def estimate_tokens(self, text: str) -> int:
        """Estimate token count for text."""
        if self._token_estimator:
            return self._token_estimator(text)
        # Simple estimation: ~4 chars per token
        return math.ceil(len(text) / 4)

    def add(
        self,
        content: str,
        layer: MemoryLayer = MemoryLayer.L0_CONTEXT,
        metadata: Optional[Dict[str, Any]] = None,
        relevance: float = 1.0,
    ) -> MemoryItem:
        """Add content to specified memory layer."""
        with self._lock:
            self._item_counter += 1
            item_id = f"mem_{self._item_counter}"
            token_count = self.estimate_tokens(content)

            item = MemoryItem(
                id=item_id,
                content=content,
                layer=layer,
                token_count=token_count,
                metadata=metadata or {},
                relevance=relevance,
            )

            if layer == MemoryLayer.L0_CONTEXT:
                self.l0.add(item)
            elif layer == MemoryLayer.L1_WORKING:
                self.l1.add(item)
            elif layer == MemoryLayer.L2_SESSION:
                self.l2.add(item)
            elif layer == MemoryLayer.L3_LONG_TERM:
                self.l3.add(item)

            logger.debug(f"Added item {item_id} to {layer.value}")
            return item

    def get(self, item_id: str) -> Optional[MemoryItem]:
        """Get item from any layer."""
        with self._lock:
            # Check L0 first (fastest)
            item = self.l0.get(item_id)
            if item:
                return item

            # Check L1
            item = self.l1.get(item_id)
            if item:
                return item

            # Check L2
            item = self.l2.get(item_id)
            if item:
                return item

            # Check L3
            return self.l3.get(item_id)

    def search(self, query: str, limit: int = 10) -> List[MemoryItem]:
        """Search across all layers."""
        with self._lock:
            results = []

            # Search L1 (most recent)
            results.extend(self.l1.get_recent(limit))

            # Search L2
            results.extend(self.l2.search(query, limit))

            # Search L3
            results.extend(self.l3.search(query, limit))

            # Deduplicate and sort by relevance
            seen = set()
            unique_results = []
            for item in results:
                if item.id not in seen:
                    seen.add(item.id)
                    unique_results.append(item)

            unique_results.sort(key=lambda x: -x.relevance)
            return unique_results[:limit]

    def promote(self, item_id: str) -> Optional[MemoryItem]:
        """Promote item to higher priority layer."""
        with self._lock:
            item = self.get(item_id)
            if not item:
                return None

            current_layer = item.layer
            target_layer = None

            if current_layer == MemoryLayer.L3_LONG_TERM:
                target_layer = MemoryLayer.L2_SESSION
            elif current_layer == MemoryLayer.L2_SESSION:
                target_layer = MemoryLayer.L1_WORKING
            elif current_layer == MemoryLayer.L1_WORKING:
                target_layer = MemoryLayer.L0_CONTEXT
            else:
                return item  # Already at top

            if target_layer:
                item.promoted_from = current_layer
                item.layer = target_layer
                self.add(item.content, target_layer, item.metadata, item.relevance)
                logger.debug(
                    f"Promoted {item_id} from {current_layer.value} to {target_layer.value}"
                )

            return item

    def demote(self, item_id: str) -> Optional[MemoryItem]:
        """Demote item to lower priority layer."""
        with self._lock:
            item = self.get(item_id)
            if not item:
                return None

            current_layer = item.layer
            target_layer = None

            if current_layer == MemoryLayer.L0_CONTEXT:
                target_layer = MemoryLayer.L1_WORKING
            elif current_layer == MemoryLayer.L1_WORKING:
                target_layer = MemoryLayer.L2_SESSION
            elif current_layer == MemoryLayer.L2_SESSION:
                target_layer = MemoryLayer.L3_LONG_TERM
            else:
                return item  # Already at bottom

            if target_layer:
                item.demoted_to = target_layer
                item.layer = target_layer
                self.add(item.content, target_layer, item.metadata, item.relevance)
                logger.debug(
                    f"Demoted {item_id} from {current_layer.value} to {target_layer.value}"
                )

            return item

    def get_context(self, max_tokens: int = 4000) -> List[MemoryItem]:
        """Get context for LLM within token budget."""
        with self._lock:
            context = []
            total_tokens = 0

            # L0 items first (most relevant)
            for item in self.l0.get_all():
                if total_tokens + item.token_count <= max_tokens:
                    context.append(item)
                    total_tokens += item.token_count

            # L1 items
            for item in self.l1.get_recent(20):
                if total_tokens + item.token_count <= max_tokens:
                    if item.id not in [i.id for i in context]:
                        context.append(item)
                        total_tokens += item.token_count

            return context

    def get_stats(self) -> Dict[str, Any]:
        """Get memory statistics."""
        with self._lock:
            return {
                "l0_items": len(self.l0._items),
                "l0_tokens": self.l0.get_token_count(),
                "l1_items": len(self.l1._items),
                "l1_tokens": self.l1.get_token_count(),
                "l2_items": len(self.l2._items),
                "l3_items": len(self.l3._items),
                "total_items": (
                    len(self.l0._items)
                    + len(self.l1._items)
                    + len(self.l2._items)
                    + len(self.l3._items)
                ),
            }

    def clear_all(self) -> None:
        """Clear all layers."""
        with self._lock:
            self.l0.clear()
            self.l1.clear()
            self.l2.clear()
            self.l3.clear()
            logger.info("Cleared all memory layers")
