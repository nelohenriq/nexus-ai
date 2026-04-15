"""Search Module - Hybrid search, RRF fusion, brain-first lookup, and dream cycle.

This module implements Sprint 10 "Search & Knowledge" of the NEXUS Framework,
providing advanced search and knowledge management capabilities.

Key Components:
- HybridSearchEngine: Combines keyword and vector search with RRF fusion
- RRFFusion: Reciprocal Rank Fusion algorithm for result merging
- BrainFirstLookup: Internal knowledge first, external fallback
- DreamCycle: Nightly maintenance for memory consolidation
"""

from nexus.search.hybrid import (
    HybridSearchEngine,
    SearchResult,
    SearchMode,
)
from nexus.search.rrf import (
    RRFFusion,
    reciprocal_rank_fusion,
    RRFConfig,
)
from nexus.search.brain_first import (
    BrainFirstLookup,
    LookupResult,
    LookupSource,
)
from nexus.search.dream_cycle import (
    DreamCycle,
    DreamTask,
    DreamPhase,
)

__all__ = [
    # Hybrid Search
    "HybridSearchEngine",
    "SearchResult",
    "SearchMode",
    # RRF Fusion
    "RRFFusion",
    "reciprocal_rank_fusion",
    "RRFConfig",
    # Brain-First Lookup
    "BrainFirstLookup",
    "LookupResult",
    "LookupSource",
    # Dream Cycle
    "DreamCycle",
    "DreamTask",
    "DreamPhase",
]
