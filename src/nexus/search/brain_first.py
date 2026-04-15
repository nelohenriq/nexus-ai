"""Brain-First Lookup Protocol - Check internal knowledge before external APIs.

This module implements a brain-first lookup pattern that:
- Checks internal knowledge first (memory, knowledge graph)
- Falls back to external APIs when internal knowledge is insufficient
- Routes queries to appropriate sources
- Caches results for future lookups
"""

import time
import threading
import logging
from typing import Dict, List, Optional, Any, Callable, Set
from dataclasses import dataclass, field
from enum import Enum

logger = logging.getLogger(__name__)


class LookupSource(Enum):
    """Source of lookup result."""

    INTERNAL = "internal"  # Internal memory/knowledge
    EXTERNAL = "external"  # External API
    CACHE = "cache"  # Cached result
    HYBRID = "hybrid"  # Combined from multiple sources


class QueryType(Enum):
    """Type of query being made."""

    FACTUAL = "factual"  # Factual information
    CONCEPTUAL = "conceptual"  # Concept definitions
    PROCEDURAL = "procedural"  # How-to knowledge
    TEMPORAL = "temporal"  # Time-based information
    ENTITY = "entity"  # Entity information
    RELATION = "relation"  # Relationship queries


@dataclass(slots=True)
class LookupResult:
    """Result from a lookup operation."""

    query: str
    answer: str
    source: LookupSource
    confidence: float
    query_type: QueryType = QueryType.FACTUAL
    sources_consulted: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: float = field(default_factory=time.time)
    cache_key: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "query": self.query,
            "answer": self.answer,
            "source": self.source.value,
            "confidence": self.confidence,
            "query_type": self.query_type.value,
            "sources_consulted": self.sources_consulted,
            "metadata": self.metadata,
            "created_at": self.created_at,
            "cache_key": self.cache_key,
        }


@dataclass(slots=True)
class CacheEntry:
    """A cache entry for lookup results."""

    result: LookupResult
    expires_at: float
    hits: int = 0
    created_at: float = field(default_factory=time.time)

    def is_expired(self) -> bool:
        """Check if entry is expired."""
        return time.time() > self.expires_at


@dataclass
class BrainFirstLookup:
    """Brain-first lookup protocol implementation.

    Features:
    - Internal knowledge first check
    - External API fallback
    - Query routing based on type
    - Result caching with TTL
    - Thread-safe operations
    """

    # Configuration
    cache_ttl: float = 3600.0  # 1 hour default
    min_internal_confidence: float = 0.7
    max_cache_size: int = 1000
    enable_cache: bool = True

    # Internal state
    _lock: threading.RLock = field(default_factory=threading.RLock)
    _cache: Dict[str, CacheEntry] = field(default_factory=dict)
    _internal_sources: Dict[str, Callable] = field(default_factory=dict)
    _external_sources: Dict[str, Callable] = field(default_factory=dict)
    _query_routers: Dict[QueryType, List[str]] = field(default_factory=dict)

    # Statistics
    _stats: Dict[str, int] = field(
        default_factory=lambda: {
            "total_lookups": 0,
            "internal_hits": 0,
            "external_fallbacks": 0,
            "cache_hits": 0,
            "cache_misses": 0,
        }
    )

    def __post_init__(self):
        """Initialize default query routers."""
        if not self._query_routers:
            self._query_routers = {
                QueryType.FACTUAL: ["memory", "knowledge_graph", "web_search"],
                QueryType.CONCEPTUAL: ["knowledge_graph", "wikipedia", "web_search"],
                QueryType.PROCEDURAL: ["memory", "documentation", "web_search"],
                QueryType.TEMPORAL: ["memory", "knowledge_graph"],
                QueryType.ENTITY: ["knowledge_graph", "wikipedia", "web_search"],
                QueryType.RELATION: ["knowledge_graph", "memory"],
            }

    def register_internal_source(
        self,
        name: str,
        lookup_func: Callable[[str], Optional[LookupResult]],
    ) -> None:
        """Register an internal knowledge source.

        Args:
            name: Source name
            lookup_func: Function that takes a query and returns a LookupResult or None
        """
        with self._lock:
            self._internal_sources[name] = lookup_func
            logger.debug(f"Registered internal source: {name}")

    def register_external_source(
        self,
        name: str,
        lookup_func: Callable[[str], Optional[LookupResult]],
    ) -> None:
        """Register an external API source.

        Args:
            name: Source name
            lookup_func: Function that takes a query and returns a LookupResult or None
        """
        with self._lock:
            self._external_sources[name] = lookup_func
            logger.debug(f"Registered external source: {name}")

    def set_query_router(
        self,
        query_type: QueryType,
        sources: List[str],
    ) -> None:
        """Set the source routing for a query type.

        Args:
            query_type: Type of query
            sources: Ordered list of source names to try
        """
        with self._lock:
            self._query_routers[query_type] = sources

    def _generate_cache_key(self, query: str, query_type: QueryType) -> str:
        """Generate a cache key for a query.

        Args:
            query: Query string
            query_type: Type of query

        Returns:
            Cache key
        """
        normalized_query = query.lower().strip()
        return f"{query_type.value}:{hash(normalized_query)}"

    def _get_from_cache(self, cache_key: str) -> Optional[LookupResult]:
        """Get a result from cache.

        Args:
            cache_key: Cache key

        Returns:
            Cached result or None
        """
        if not self.enable_cache:
            return None

        with self._lock:
            entry = self._cache.get(cache_key)
            if entry is None:
                self._stats["cache_misses"] += 1
                return None

            if entry.is_expired():
                del self._cache[cache_key]
                self._stats["cache_misses"] += 1
                return None

            entry.hits += 1
            self._stats["cache_hits"] += 1

            # Update result source to cache
            result = entry.result
            result.source = LookupSource.CACHE
            result.cache_key = cache_key

            return result

    def _add_to_cache(self, result: LookupResult, cache_key: str) -> None:
        """Add a result to cache.

        Args:
            result: Result to cache
            cache_key: Cache key
        """
        if not self.enable_cache:
            return

        with self._lock:
            # Evict expired entries
            expired_keys = [k for k, v in self._cache.items() if v.is_expired()]
            for key in expired_keys:
                del self._cache[key]

            # Check cache size limit
            while len(self._cache) >= self.max_cache_size:
                # Remove oldest entry
                oldest_key = min(
                    self._cache.keys(),
                    key=lambda k: self._cache[k].created_at,
                )
                del self._cache[oldest_key]

            # Add new entry
            self._cache[cache_key] = CacheEntry(
                result=result,
                expires_at=time.time() + self.cache_ttl,
            )

    def _classify_query(self, query: str) -> QueryType:
        """Classify a query by type.

        Args:
            query: Query string

        Returns:
            Query type
        """
        query_lower = query.lower()

        # Temporal keywords
        if any(kw in query_lower for kw in ["when", "what time", "what date", "year"]):
            return QueryType.TEMPORAL

        # Procedural keywords
        if any(kw in query_lower for kw in ["how to", "steps", "procedure", "how do"]):
            return QueryType.PROCEDURAL

        # Entity keywords
        if any(kw in query_lower for kw in ["who is", "what is", "tell me about"]):
            return QueryType.ENTITY

        # Relation keywords
        if any(kw in query_lower for kw in ["related to", "connected to", "relationship"]):
            return QueryType.RELATION

        # Conceptual keywords
        if any(kw in query_lower for kw in ["define", "definition", "meaning of", "concept"]):
            return QueryType.CONCEPTUAL

        # Default to factual
        return QueryType.FACTUAL

    def _query_internal_sources(
        self,
        query: str,
        sources: List[str],
    ) -> Optional[LookupResult]:
        """Query internal sources.

        Args:
            query: Query string
            sources: List of internal sources to try

        Returns:
            Best result from internal sources or None
        """
        best_result: Optional[LookupResult] = None
        sources_consulted: List[str] = []

        for source_name in sources:
            if source_name not in self._internal_sources:
                continue

            try:
                lookup_func = self._internal_sources[source_name]
                result = lookup_func(query)

                if result is not None:
                    result.sources_consulted.append(source_name)
                    sources_consulted.append(source_name)

                    if best_result is None or result.confidence > best_result.confidence:
                        best_result = result
                        best_result.source = LookupSource.INTERNAL

                    # Return if confidence is high enough
                    if result.confidence >= self.min_internal_confidence:
                        return best_result

            except Exception as e:
                logger.warning(f"Internal source {source_name} failed: {e}")

        if best_result:
            best_result.sources_consulted = sources_consulted

        return best_result

    def _query_external_sources(
        self,
        query: str,
        sources: List[str],
    ) -> Optional[LookupResult]:
        """Query external sources.

        Args:
            query: Query string
            sources: List of external sources to try

        Returns:
            Best result from external sources or None
        """
        best_result: Optional[LookupResult] = None
        sources_consulted: List[str] = []

        for source_name in sources:
            if source_name not in self._external_sources:
                continue

            try:
                lookup_func = self._external_sources[source_name]
                result = lookup_func(query)

                if result is not None:
                    result.sources_consulted.append(source_name)
                    sources_consulted.append(source_name)

                    if best_result is None or result.confidence > best_result.confidence:
                        best_result = result
                        best_result.source = LookupSource.EXTERNAL

                    # Return if we have a good result
                    if result.confidence >= 0.8:
                        return best_result

            except Exception as e:
                logger.warning(f"External source {source_name} failed: {e}")

        if best_result:
            best_result.sources_consulted = sources_consulted

        return best_result

    def lookup(
        self,
        query: str,
        query_type: Optional[QueryType] = None,
        force_external: bool = False,
    ) -> LookupResult:
        """Perform a brain-first lookup.

        Args:
            query: Query string
            query_type: Optional query type (auto-detected if not provided)
            force_external: Force external lookup, skip internal

        Returns:
            Lookup result
        """
        with self._lock:
            self._stats["total_lookups"] += 1

        # Classify query
        if query_type is None:
            query_type = self._classify_query(query)

        # Check cache
        cache_key = self._generate_cache_key(query, query_type)
        cached = self._get_from_cache(cache_key)
        if cached:
            return cached

        # Get source routing
        source_order = self._query_routers.get(
            query_type,
            ["memory", "knowledge_graph", "web_search"],
        )

        # Separate internal and external sources
        internal_sources = [s for s in source_order if s in self._internal_sources]
        external_sources = [s for s in source_order if s in self._external_sources]

        result: Optional[LookupResult] = None

        # Try internal sources first (unless forced external)
        if not force_external and internal_sources:
            result = self._query_internal_sources(query, internal_sources)
            if result:
                with self._lock:
                    self._stats["internal_hits"] += 1

        # Fall back to external sources
        if result is None or result.confidence < self.min_internal_confidence:
            if external_sources:
                external_result = self._query_external_sources(query, external_sources)
                if external_result:
                    if result:
                        # Combine results
                        result.source = LookupSource.HYBRID
                        result.sources_consulted.extend(external_result.sources_consulted)
                        # Use external answer if confidence is higher
                        if external_result.confidence > result.confidence:
                            result.answer = external_result.answer
                            result.confidence = external_result.confidence
                    else:
                        result = external_result

                    with self._lock:
                        self._stats["external_fallbacks"] += 1

        # Create default result if nothing found
        if result is None:
            result = LookupResult(
                query=query,
                answer="",
                source=LookupSource.INTERNAL,
                confidence=0.0,
                query_type=query_type,
                sources_consulted=[],
            )

        # Cache result
        self._add_to_cache(result, cache_key)
        result.cache_key = cache_key

        return result

    def lookup_batch(
        self,
        queries: List[str],
        query_types: Optional[List[QueryType]] = None,
    ) -> List[LookupResult]:
        """Perform multiple lookups.

        Args:
            queries: List of query strings
            query_types: Optional list of query types

        Returns:
            List of lookup results
        """
        results = []

        for i, query in enumerate(queries):
            query_type = query_types[i] if query_types and i < len(query_types) else None
            result = self.lookup(query, query_type=query_type)
            results.append(result)

        return results

    def clear_cache(self) -> int:
        """Clear the lookup cache.

        Returns:
            Number of entries cleared
        """
        with self._lock:
            count = len(self._cache)
            self._cache.clear()
            return count

    def get_stats(self) -> Dict[str, Any]:
        """Get lookup statistics.

        Returns:
            Dictionary with stats
        """
        with self._lock:
            return {
                **self._stats,
                "cache_size": len(self._cache),
                "cache_enabled": self.enable_cache,
                "cache_ttl": self.cache_ttl,
                "internal_sources": list(self._internal_sources.keys()),
                "external_sources": list(self._external_sources.keys()),
            }

    def reset_stats(self) -> None:
        """Reset statistics."""
        with self._lock:
            self._stats = {
                "total_lookups": 0,
                "internal_hits": 0,
                "external_fallbacks": 0,
                "cache_hits": 0,
                "cache_misses": 0,
            }
