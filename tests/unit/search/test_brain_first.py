"""Unit tests for Brain-First Lookup."""

import pytest
import time

from nexus.search.brain_first import (
    BrainFirstLookup,
    LookupResult,
    LookupSource,
    QueryType,
    CacheEntry,
)


class TestLookupSource:
    """Tests for LookupSource enum."""

    def test_values(self):
        """Test LookupSource values."""
        assert LookupSource.INTERNAL.value == "internal"
        assert LookupSource.EXTERNAL.value == "external"
        assert LookupSource.CACHE.value == "cache"
        assert LookupSource.HYBRID.value == "hybrid"


class TestQueryType:
    """Tests for QueryType enum."""

    def test_values(self):
        """Test QueryType values."""
        assert QueryType.FACTUAL.value == "factual"
        assert QueryType.CONCEPTUAL.value == "conceptual"
        assert QueryType.PROCEDURAL.value == "procedural"
        assert QueryType.TEMPORAL.value == "temporal"
        assert QueryType.ENTITY.value == "entity"
        assert QueryType.RELATION.value == "relation"


class TestLookupResult:
    """Tests for LookupResult."""

    def test_init(self):
        """Test LookupResult initialization."""
        result = LookupResult(
            query="What is Python?",
            answer="Python is a programming language",
            source=LookupSource.INTERNAL,
            confidence=0.95,
        )

        assert result.query == "What is Python?"
        assert result.answer == "Python is a programming language"
        assert result.source == LookupSource.INTERNAL
        assert result.confidence == 0.95

    def test_to_dict(self):
        """Test LookupResult to_dict."""
        result = LookupResult(
            query="test query",
            answer="test answer",
            source=LookupSource.INTERNAL,
            confidence=0.9,
            query_type=QueryType.FACTUAL,
        )

        data = result.to_dict()
        assert data["query"] == "test query"
        assert data["source"] == "internal"
        assert data["confidence"] == 0.9


class TestCacheEntry:
    """Tests for CacheEntry."""

    def test_init(self):
        """Test CacheEntry initialization."""
        result = LookupResult(
            query="test",
            answer="answer",
            source=LookupSource.INTERNAL,
            confidence=0.9,
        )
        entry = CacheEntry(result=result, expires_at=time.time() + 3600)

        assert entry.result == result
        assert entry.hits == 0

    def test_is_expired(self):
        """Test expiration check."""
        result = LookupResult(
            query="test",
            answer="answer",
            source=LookupSource.INTERNAL,
            confidence=0.9,
        )

        # Not expired
        entry = CacheEntry(result=result, expires_at=time.time() + 3600)
        assert not entry.is_expired()

        # Expired
        entry = CacheEntry(result=result, expires_at=time.time() - 1)
        assert entry.is_expired()


class TestBrainFirstLookup:
    """Tests for BrainFirstLookup."""

    def test_init(self):
        """Test BrainFirstLookup initialization."""
        lookup = BrainFirstLookup()

        assert lookup.cache_ttl == 3600.0
        assert lookup.min_internal_confidence == 0.7
        assert lookup.enable_cache is True

    def test_init_custom_config(self):
        """Test BrainFirstLookup with custom config."""
        lookup = BrainFirstLookup(
            cache_ttl=7200.0,
            min_internal_confidence=0.8,
            max_cache_size=500,
        )

        assert lookup.cache_ttl == 7200.0
        assert lookup.min_internal_confidence == 0.8
        assert lookup.max_cache_size == 500

    def test_register_internal_source(self):
        """Test registering internal source."""
        lookup = BrainFirstLookup()

        def internal_lookup(query):
            return LookupResult(
                query=query,
                answer="internal answer",
                source=LookupSource.INTERNAL,
                confidence=0.9,
            )

        lookup.register_internal_source("memory", internal_lookup)

        assert "memory" in lookup._internal_sources

    def test_register_external_source(self):
        """Test registering external source."""
        lookup = BrainFirstLookup()

        def external_lookup(query):
            return LookupResult(
                query=query,
                answer="external answer",
                source=LookupSource.EXTERNAL,
                confidence=0.85,
            )

        lookup.register_external_source("web_search", external_lookup)

        assert "web_search" in lookup._external_sources

    def test_classify_query_factual(self):
        """Test classifying factual queries."""
        lookup = BrainFirstLookup()

        # "What is" is classified as ENTITY, so use a pure factual query
        assert lookup._classify_query("The capital of France") == QueryType.FACTUAL

    def test_classify_query_temporal(self):
        """Test classifying temporal queries."""
        lookup = BrainFirstLookup()

        assert lookup._classify_query("When was Python created?") == QueryType.TEMPORAL
        assert lookup._classify_query("What year did WW2 end?") == QueryType.TEMPORAL

    def test_classify_query_procedural(self):
        """Test classifying procedural queries."""
        lookup = BrainFirstLookup()

        assert lookup._classify_query("How to bake a cake?") == QueryType.PROCEDURAL
        assert lookup._classify_query("How do I install Python?") == QueryType.PROCEDURAL

    def test_classify_query_entity(self):
        """Test classifying entity queries."""
        lookup = BrainFirstLookup()

        assert lookup._classify_query("Who is Guido van Rossum?") == QueryType.ENTITY
        assert lookup._classify_query("Tell me about Albert Einstein") == QueryType.ENTITY

    def test_classify_query_conceptual(self):
        """Test classifying conceptual queries."""
        lookup = BrainFirstLookup()

        assert lookup._classify_query("Define machine learning") == QueryType.CONCEPTUAL
        assert lookup._classify_query("What is the meaning of life?") == QueryType.ENTITY

    def test_classify_query_relation(self):
        """Test classifying relation queries."""
        lookup = BrainFirstLookup()

        assert lookup._classify_query("How is Python related to C?") == QueryType.RELATION

    def test_lookup_internal_first(self):
        """Test that internal sources are checked first."""
        lookup = BrainFirstLookup()

        # Register internal source
        def internal(query):
            return LookupResult(
                query=query,
                answer="from memory",
                source=LookupSource.INTERNAL,
                confidence=0.95,
            )

        lookup.register_internal_source("memory", internal)

        result = lookup.lookup("test query")

        assert result.source == LookupSource.INTERNAL
        assert result.answer == "from memory"
        assert result.confidence == 0.95

    def test_lookup_external_fallback(self):
        """Test external fallback when internal fails."""
        lookup = BrainFirstLookup(min_internal_confidence=0.95)

        # Low confidence internal source
        def internal_low(query):
            return LookupResult(
                query=query,
                answer="uncertain answer",
                source=LookupSource.INTERNAL,
                confidence=0.5,  # Below threshold
            )

        # External source - needs to match the default router
        def external(query):
            return LookupResult(
                query=query,
                answer="external answer",
                source=LookupSource.EXTERNAL,
                confidence=0.9,
            )

        lookup.register_internal_source("memory", internal_low)
        lookup.register_external_source("web_search", external)

        result = lookup.lookup("test query")

        # Should have consulted both internal and external
        assert "memory" in result.sources_consulted
        assert "web_search" in result.sources_consulted

    def test_lookup_caching(self):
        """Test result caching."""
        lookup = BrainFirstLookup(cache_ttl=3600)

        call_count = [0]

        def internal(query):
            call_count[0] += 1
            return LookupResult(
                query=query,
                answer="cached answer",
                source=LookupSource.INTERNAL,
                confidence=0.9,
            )

        lookup.register_internal_source("memory", internal)

        # First lookup
        result1 = lookup.lookup("test query")
        assert result1.source == LookupSource.INTERNAL

        # Second lookup should use cache
        result2 = lookup.lookup("test query")
        assert result2.source == LookupSource.CACHE
        assert call_count[0] == 1  # Internal not called again

    def test_lookup_force_external(self):
        """Test forcing external lookup."""
        lookup = BrainFirstLookup()

        def internal(query):
            return LookupResult(
                query=query,
                answer="internal",
                source=LookupSource.INTERNAL,
                confidence=0.9,
            )

        def external(query):
            return LookupResult(
                query=query,
                answer="external",
                source=LookupSource.EXTERNAL,
                confidence=0.85,
            )

        lookup.register_internal_source("memory", internal)
        lookup.register_external_source("web_search", external)

        result = lookup.lookup("test", force_external=True)

        assert result.source == LookupSource.EXTERNAL
        assert result.answer == "external"

    def test_lookup_no_sources(self):
        """Test lookup with no sources registered."""
        lookup = BrainFirstLookup()

        result = lookup.lookup("unknown query")

        assert result.confidence == 0.0
        assert result.answer == ""

    def test_lookup_batch(self):
        """Test batch lookup."""
        lookup = BrainFirstLookup()

        def internal(query):
            return LookupResult(
                query=query,
                answer=f"answer for {query}",
                source=LookupSource.INTERNAL,
                confidence=0.9,
            )

        lookup.register_internal_source("memory", internal)

        queries = ["query1", "query2", "query3"]
        results = lookup.lookup_batch(queries)

        assert len(results) == 3
        assert all(r.answer.startswith("answer for") for r in results)

    def test_clear_cache(self):
        """Test clearing cache."""
        lookup = BrainFirstLookup()

        def internal(query):
            return LookupResult(
                query=query,
                answer="answer",
                source=LookupSource.INTERNAL,
                confidence=0.9,
            )

        lookup.register_internal_source("memory", internal)

        # Populate cache
        lookup.lookup("test")
        lookup.lookup("test2")

        count = lookup.clear_cache()
        assert count >= 2

        stats = lookup.get_stats()
        assert stats["cache_size"] == 0

    def test_get_stats(self):
        """Test getting statistics."""
        lookup = BrainFirstLookup()

        def internal(query):
            return LookupResult(
                query=query,
                answer="answer",
                source=LookupSource.INTERNAL,
                confidence=0.9,
            )

        lookup.register_internal_source("memory", internal)

        lookup.lookup("test")

        stats = lookup.get_stats()

        assert stats["total_lookups"] == 1
        assert "internal_hits" in stats
        assert "memory" in stats["internal_sources"]

    def test_reset_stats(self):
        """Test resetting statistics."""
        lookup = BrainFirstLookup()

        def internal(query):
            return LookupResult(
                query=query,
                answer="answer",
                source=LookupSource.INTERNAL,
                confidence=0.9,
            )

        lookup.register_internal_source("memory", internal)
        lookup.lookup("test")

        lookup.reset_stats()

        stats = lookup.get_stats()
        assert stats["total_lookups"] == 0

    def test_set_query_router(self):
        """Test setting query router."""
        lookup = BrainFirstLookup()

        lookup.set_query_router(QueryType.FACTUAL, ["custom_source1", "custom_source2"])

        sources = lookup._query_routers.get(QueryType.FACTUAL)
        assert sources == ["custom_source1", "custom_source2"]

    def test_cache_expiration(self):
        """Test cache expiration."""
        lookup = BrainFirstLookup(cache_ttl=0.01)  # 10ms TTL

        call_count = [0]

        def internal(query):
            call_count[0] += 1
            return LookupResult(
                query=query,
                answer="answer",
                source=LookupSource.INTERNAL,
                confidence=0.9,
            )

        lookup.register_internal_source("memory", internal)

        # First lookup
        lookup.lookup("test")

        # Wait for expiration
        time.sleep(0.02)

        # Should call internal again
        lookup.lookup("test")
        assert call_count[0] == 2

    def test_thread_safety(self):
        """Test thread safety."""
        import threading

        lookup = BrainFirstLookup()

        def internal(query):
            return LookupResult(
                query=query,
                answer=f"answer for {query}",
                source=LookupSource.INTERNAL,
                confidence=0.9,
            )

        lookup.register_internal_source("memory", internal)

        errors = []

        def do_lookups():
            try:
                for i in range(10):
                    lookup.lookup(f"query_{i}")
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=do_lookups) for _ in range(3)]

        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0
