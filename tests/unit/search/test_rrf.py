"""Unit tests for RRF Fusion."""

import pytest
import time

from nexus.search.rrf import (
    RRFFusion,
    RRFConfig,
    RankedResult,
    FusionMode,
    reciprocal_rank_fusion,
    calculate_rrf_scores,
    normalize_scores,
)
from nexus.search.hybrid import SearchResult


class TestRRFConfig:
    """Tests for RRFConfig."""

    def test_init(self):
        """Test RRFConfig initialization."""
        config = RRFConfig()

        assert config.k == 60
        assert config.min_score == 0.0
        assert config.normalize is True
        assert config.weights is None

    def test_custom_config(self):
        """Test RRFConfig with custom values."""
        config = RRFConfig(
            k=100,
            min_score=0.1,
            normalize=False,
            weights={"source1": 0.7, "source2": 0.3},
        )

        assert config.k == 100
        assert config.min_score == 0.1
        assert config.normalize is False
        assert config.weights["source1"] == 0.7

    def test_to_dict(self):
        """Test RRFConfig to_dict."""
        config = RRFConfig(k=50)
        data = config.to_dict()

        assert data["k"] == 50
        assert data["normalize"] is True


class TestRankedResult:
    """Tests for RankedResult."""

    def test_init(self):
        """Test RankedResult initialization."""
        result = RankedResult(
            id="doc1",
            rank=1,
            score=0.0167,
            source="keyword",
        )

        assert result.id == "doc1"
        assert result.rank == 1
        assert result.score == 0.0167
        assert result.source == "keyword"

    def test_to_dict(self):
        """Test RankedResult to_dict."""
        result = RankedResult(
            id="doc1",
            rank=1,
            score=0.5,
            source="test",
            original_score=0.9,
        )

        data = result.to_dict()
        assert data["id"] == "doc1"
        assert data["rank"] == 1
        assert data["original_score"] == 0.9


class TestRRFFusion:
    """Tests for RRFFusion."""

    def test_init(self):
        """Test RRFFusion initialization."""
        fusion = RRFFusion()

        assert fusion.config.k == 60
        assert fusion.config.normalize is True

    def test_init_with_config(self):
        """Test RRFFusion with custom config."""
        config = RRFConfig(k=100, normalize=False)
        fusion = RRFFusion(config=config)

        assert fusion.config.k == 100
        assert fusion.config.normalize is False

    def test_calculate_rrf_score(self):
        """Test RRF score calculation."""
        fusion = RRFFusion()

        # Rank 1 with k=60: 1/(60+1) = 0.0164
        score = fusion._calculate_rrf_score(1)
        expected = 1.0 / (fusion.config.k + 1)
        assert abs(score - expected) < 0.0001

        # Rank 0 should return 0
        score = fusion._calculate_rrf_score(0)
        assert score == 0.0

    def test_fuse_two_lists(self):
        """Test fusing two result lists."""
        fusion = RRFFusion()

        # Create two result lists
        list1 = [
            SearchResult(id="a", content="doc a", score=0.9),
            SearchResult(id="b", content="doc b", score=0.8),
            SearchResult(id="c", content="doc c", score=0.7),
        ]
        list2 = [
            SearchResult(id="b", content="doc b", score=0.95),
            SearchResult(id="a", content="doc a", score=0.85),
            SearchResult(id="d", content="doc d", score=0.6),
        ]

        results = fusion.fuse_two(list1, list2)

        assert len(results) == 4  # a, b, c, d
        # Documents appearing in both lists should rank higher
        doc_ids = [r[0] for r in results]
        assert "a" in doc_ids
        assert "b" in doc_ids

    def test_fuse_multiple_lists(self):
        """Test fusing multiple result lists."""
        fusion = RRFFusion()

        result_lists = {
            "keyword": [
                SearchResult(id="a", content="doc a", score=0.9),
                SearchResult(id="b", content="doc b", score=0.8),
            ],
            "vector": [
                SearchResult(id="b", content="doc b", score=0.95),
                SearchResult(id="c", content="doc c", score=0.7),
            ],
            "semantic": [
                SearchResult(id="a", content="doc a", score=0.88),
                SearchResult(id="c", content="doc c", score=0.6),
            ],
        }

        results = fusion.fuse(result_lists)

        assert len(results) == 3  # a, b, c
        # Check that all documents are present
        doc_ids = {r[0] for r in results}
        assert doc_ids == {"a", "b", "c"}

    def test_fuse_with_weights(self):
        """Test fusing with custom weights."""
        config = RRFConfig(weights={"source1": 0.7, "source2": 0.3})
        fusion = RRFFusion(config=config)

        list1 = [
            SearchResult(id="a", content="doc a", score=0.9),
        ]
        list2 = [
            SearchResult(id="b", content="doc b", score=0.8),
        ]

        results = fusion.fuse({"source1": list1, "source2": list2})

        # Weighted fusion should affect scores
        assert len(results) == 2

    def test_fuse_with_min_score(self):
        """Test fusing with minimum score filter."""
        config = RRFConfig(min_score=0.01)
        fusion = RRFFusion(config=config)

        # Only high-ranking documents should pass
        list1 = [
            SearchResult(id="a", content="doc a", score=0.9),  # rank 1
        ]
        list2 = [
            SearchResult(id="z", content="doc z", score=0.1),  # rank 1 but low
        ]

        results = fusion.fuse({"l1": list1, "l2": list2})

        # Results below min_score should be filtered
        assert all(r[1] >= config.min_score for r in results)

    def test_get_fused_top_k(self):
        """Test getting top-k fused results."""
        fusion = RRFFusion()

        result_lists = {
            "s1": [
                SearchResult(id=f"doc{i}", content=f"content {i}", score=0.9 - i * 0.1)
                for i in range(10)
            ],
            "s2": [
                SearchResult(id=f"doc{i}", content=f"content {i}", score=0.8 - i * 0.1)
                for i in range(10)
            ],
        }

        top_5 = fusion.get_fused_top_k(result_lists, k=5)

        assert len(top_5) == 5

    def test_normalization(self):
        """Test score normalization."""
        config = RRFConfig(normalize=True)
        fusion = RRFFusion(config=config)

        list1 = [SearchResult(id="a", content="a", score=0.9)]
        list2 = [SearchResult(id="b", content="b", score=0.8)]

        results = fusion.fuse({"l1": list1, "l2": list2})

        # After normalization, scores should be in [0, 1]
        if results:
            max_score = max(r[1] for r in results)
            assert max_score <= 1.0
            # Top result should have score 1.0 after normalization
            assert results[0][1] == 1.0

    def test_get_stats(self):
        """Test getting fusion statistics."""
        fusion = RRFFusion()

        list1 = [SearchResult(id="a", content="a", score=0.9)]
        fusion.fuse({"source": list1})

        stats = fusion.get_stats()

        assert stats["total_fusions"] == 1
        assert stats["total_results_fused"] >= 1

    def test_reset_stats(self):
        """Test resetting statistics."""
        fusion = RRFFusion()

        list1 = [SearchResult(id="a", content="a", score=0.9)]
        fusion.fuse({"source": list1})

        fusion.reset_stats()

        stats = fusion.get_stats()
        assert stats["total_fusions"] == 0


class TestStandaloneFunctions:
    """Tests for standalone functions."""

    def test_reciprocal_rank_fusion(self):
        """Test standalone RRF function."""
        result_lists = {
            "keyword": [
                SearchResult(id="a", content="a", score=0.9),
                SearchResult(id="b", content="b", score=0.8),
            ],
            "vector": [
                SearchResult(id="b", content="b", score=0.95),
                SearchResult(id="c", content="c", score=0.7),
            ],
        }

        results = reciprocal_rank_fusion(result_lists, k=60)

        assert len(results) == 3
        doc_ids = {r[0] for r in results}
        assert doc_ids == {"a", "b", "c"}

    def test_calculate_rrf_scores(self):
        """Test RRF score calculation for document."""
        ranks = {"keyword": 1, "vector": 2}

        score = calculate_rrf_scores(ranks, k=60)

        # 1/(60+1) + 1/(60+2)
        expected = 1.0 / 61 + 1.0 / 62
        assert abs(score - expected) < 0.0001

    def test_calculate_rrf_scores_empty(self):
        """Test RRF score with empty ranks."""
        score = calculate_rrf_scores({})
        assert score == 0.0

    def test_normalize_scores(self):
        """Test score normalization."""
        results = [
            ("a", 0.9, {"meta": 1}),
            ("b", 0.5, {"meta": 2}),
            ("c", 0.1, {"meta": 3}),
        ]

        normalized = normalize_scores(results, target_min=0.0, target_max=1.0)

        assert len(normalized) == 3
        # First should be 1.0, last should be 0.0
        assert normalized[0][1] == 1.0
        assert normalized[2][1] == 0.0

    def test_normalize_scores_empty(self):
        """Test normalizing empty list."""
        normalized = normalize_scores([])
        assert normalized == []

    def test_normalize_scores_single(self):
        """Test normalizing single result."""
        results = [("a", 0.5, {})]
        normalized = normalize_scores(results)

        # Single result should get middle value
        assert normalized[0][1] == 0.5


class TestRRFFusionEdgeCases:
    """Tests for edge cases."""

    def test_empty_lists(self):
        """Test fusing empty lists."""
        fusion = RRFFusion()
        results = fusion.fuse({})

        assert results == []

    def test_single_list(self):
        """Test fusing single list."""
        fusion = RRFFusion()

        results = fusion.fuse({"only": [SearchResult(id="a", content="a", score=0.9)]})

        assert len(results) == 1
        assert results[0][0] == "a"

    def test_duplicate_documents(self):
        """Test handling duplicate documents."""
        fusion = RRFFusion()

        # Same document appears multiple times in different lists
        list1 = [SearchResult(id="a", content="a", score=0.9)]
        list2 = [SearchResult(id="a", content="a", score=0.8)]
        list3 = [SearchResult(id="a", content="a", score=0.95)]

        results = fusion.fuse({"l1": list1, "l2": list2, "l3": list3})

        # Should still have one result for "a"
        assert len(results) == 1
        assert results[0][0] == "a"

    def test_thread_safety(self):
        """Test thread safety of fusion operations."""
        import threading

        fusion = RRFFusion()
        errors = []

        def run_fusion():
            try:
                for i in range(10):
                    result_lists = {
                        "s1": [SearchResult(id=f"d{i}", content="c", score=0.9)],
                        "s2": [SearchResult(id=f"d{i}", content="c", score=0.8)],
                    }
                    fusion.fuse(result_lists)
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=run_fusion) for _ in range(3)]

        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0
