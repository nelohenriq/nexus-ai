"""RRF (Reciprocal Rank Fusion) Algorithm Module.

This module implements the Reciprocal Rank Fusion algorithm for combining
multiple ranked result lists into a single unified ranking.

RRF Formula: score(d) = sum(1 / (k + rank(d)) for each ranked list)

Where:
- d is a document
- k is a constant (typically 60)
- rank(d) is the position of d in a ranked list
"""

import threading
from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass, field
from enum import Enum

from nexus.search.hybrid import SearchResult


class FusionMode(Enum):
    """Fusion mode for combining results."""

    RRF = "rrf"  # Reciprocal Rank Fusion
    WEIGHTED = "weighted"  # Weighted sum of scores
    MAX = "max"  # Maximum score
    MIN = "min"  # Minimum score


@dataclass(slots=True)
class RRFConfig:
    """Configuration for RRF fusion."""

    k: int = 60  # RRF constant
    min_score: float = 0.0  # Minimum score threshold
    normalize: bool = True  # Normalize scores to [0, 1]
    weights: Optional[Dict[str, float]] = None  # Weights per result list

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "k": self.k,
            "min_score": self.min_score,
            "normalize": self.normalize,
            "weights": self.weights,
        }


@dataclass(slots=True)
class RankedResult:
    """A result with its rank information."""

    id: str
    rank: int
    score: float
    source: str
    original_score: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "rank": self.rank,
            "score": self.score,
            "source": self.source,
            "original_score": self.original_score,
        }


@dataclass
class RRFFusion:
    """Reciprocal Rank Fusion for combining multiple ranked result lists.

    Features:
    - Configurable k parameter
    - Score normalization
    - Weighted combination of result lists
    - Thread-safe operations
    """

    config: RRFConfig = field(default_factory=RRFConfig)
    _lock: threading.RLock = field(default_factory=threading.RLock)
    _fusion_stats: Dict[str, int] = field(
        default_factory=lambda: {
            "total_fusions": 0,
            "total_results_fused": 0,
            "cache_hits": 0,
        }
    )

    def _calculate_rrf_score(self, rank: int) -> float:
        """Calculate RRF score for a given rank.

        RRF score = 1 / (k + rank)

        Args:
            rank: Position in ranked list (1-indexed)

        Returns:
            RRF score
        """
        if rank < 1:
            return 0.0
        return 1.0 / (self.config.k + rank)

    def _build_rank_map(self, results: List[SearchResult], source: str) -> Dict[str, RankedResult]:
        """Build a rank map from search results.

        Args:
            results: List of search results
            source: Source identifier for this result list

        Returns:
            Dictionary mapping doc_id to RankedResult
        """
        rank_map: Dict[str, RankedResult] = {}

        for i, result in enumerate(results):
            rank = i + 1  # 1-indexed
            rrf_score = self._calculate_rrf_score(rank)

            rank_map[result.id] = RankedResult(
                id=result.id,
                rank=rank,
                score=rrf_score,
                source=source,
                original_score=result.score,
            )

        return rank_map

    def fuse(
        self,
        result_lists: Dict[str, List[SearchResult]],
    ) -> List[Tuple[str, float, Dict[str, RankedResult]]]:
        """Fuse multiple result lists using RRF.

        Args:
            result_lists: Dictionary mapping source name to result list

        Returns:
            List of (doc_id, fused_score, source_results) tuples, sorted by score
        """
        with self._lock:
            self._fusion_stats["total_fusions"] += 1

            # Build rank maps for each source
            rank_maps: Dict[str, Dict[str, RankedResult]] = {}

            for source, results in result_lists.items():
                rank_maps[source] = self._build_rank_map(results, source)

            # Get all unique document IDs
            all_doc_ids: set = set()
            for rank_map in rank_maps.values():
                all_doc_ids.update(rank_map.keys())

            # Calculate fused scores
            fused_results: List[Tuple[str, float, Dict[str, RankedResult]]] = []

            for doc_id in all_doc_ids:
                fused_score = 0.0
                source_results: Dict[str, RankedResult] = {}

                for source, rank_map in rank_maps.items():
                    if doc_id in rank_map:
                        ranked_result = rank_map[doc_id]
                        weight = 1.0

                        # Apply custom weights if configured
                        if self.config.weights and source in self.config.weights:
                            weight = self.config.weights[source]

                        fused_score += weight * ranked_result.score
                        source_results[source] = ranked_result

                # Apply minimum score threshold
                if fused_score >= self.config.min_score:
                    fused_results.append((doc_id, fused_score, source_results))
                    self._fusion_stats["total_results_fused"] += 1

            # Sort by fused score (descending)
            fused_results.sort(key=lambda x: -x[1])

            # Normalize if configured
            if self.config.normalize and fused_results:
                max_score = fused_results[0][1]
                if max_score > 0:
                    fused_results = [
                        (doc_id, score / max_score, sources)
                        for doc_id, score, sources in fused_results
                    ]

            return fused_results

    def fuse_two(
        self,
        list1: List[SearchResult],
        list2: List[SearchResult],
        source1: str = "list1",
        source2: str = "list2",
    ) -> List[Tuple[str, float, Dict[str, RankedResult]]]:
        """Fuse two result lists using RRF.

        Args:
            list1: First result list
            list2: Second result list
            source1: Name for first list
            source2: Name for second list

        Returns:
            Fused results sorted by score
        """
        return self.fuse({source1: list1, source2: list2})

    def get_fused_top_k(
        self,
        result_lists: Dict[str, List[SearchResult]],
        k: int = 10,
    ) -> List[Tuple[str, float, Dict[str, RankedResult]]]:
        """Get top-k fused results.

        Args:
            result_lists: Dictionary mapping source name to result list
            k: Number of results to return

        Returns:
            Top-k fused results
        """
        fused = self.fuse(result_lists)
        return fused[:k]

    def get_stats(self) -> Dict[str, Any]:
        """Get fusion statistics.

        Returns:
            Dictionary with fusion stats
        """
        with self._lock:
            return {
                **self._fusion_stats,
                "config": self.config.to_dict(),
            }

    def reset_stats(self) -> None:
        """Reset fusion statistics."""
        with self._lock:
            self._fusion_stats = {
                "total_fusions": 0,
                "total_results_fused": 0,
                "cache_hits": 0,
            }


def reciprocal_rank_fusion(
    result_lists: Dict[str, List[SearchResult]],
    k: int = 60,
    normalize: bool = True,
    weights: Optional[Dict[str, float]] = None,
) -> List[Tuple[str, float, Dict[str, Any]]]:
    """Standalone function for RRF fusion.

    This is a convenience function that creates a temporary RRFFusion
    instance and performs fusion.

    Args:
        result_lists: Dictionary mapping source name to result list
        k: RRF constant (default: 60)
        normalize: Whether to normalize scores (default: True)
        weights: Optional weights per source

    Returns:
        List of (doc_id, fused_score, source_info) tuples
    """
    config = RRFConfig(k=k, normalize=normalize, weights=weights)
    fusion = RRFFusion(config=config)
    return fusion.fuse(result_lists)


def calculate_rrf_scores(
    ranks: Dict[str, int],
    k: int = 60,
) -> float:
    """Calculate RRF score for a document appearing in multiple lists.

    Args:
        ranks: Dictionary mapping source to rank position
        k: RRF constant (default: 60)

    Returns:
        Combined RRF score
    """
    if not ranks:
        return 0.0

    total_score = 0.0
    for source, rank in ranks.items():
        if rank >= 1:
            total_score += 1.0 / (k + rank)

    return total_score


def normalize_scores(
    results: List[Tuple[str, float, Any]],
    target_min: float = 0.0,
    target_max: float = 1.0,
) -> List[Tuple[str, float, Any]]:
    """Normalize scores to a target range.

    Args:
        results: List of (id, score, metadata) tuples
        target_min: Target minimum score
        target_max: Target maximum score

    Returns:
        Results with normalized scores
    """
    if not results:
        return []

    scores = [score for _, score, _ in results]
    min_score = min(scores)
    max_score = max(scores)

    # Avoid division by zero
    if max_score == min_score:
        return [
            (doc_id, target_min + (target_max - target_min) / 2, meta)
            for doc_id, _, meta in results
        ]

    # Normalize to target range
    normalized = []
    for doc_id, score, meta in results:
        normalized_score = target_min + (target_max - target_min) * (
            (score - min_score) / (max_score - min_score)
        )
        normalized.append((doc_id, normalized_score, meta))

    return normalized
