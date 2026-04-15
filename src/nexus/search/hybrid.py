"""Hybrid Search Engine - Combines keyword and vector search with RRF fusion.

This module implements a hybrid search engine that:
- Performs keyword-based search (BM25-style)
- Performs vector similarity search
- Combines results using Reciprocal Rank Fusion (RRF)
- Supports configurable weights for each search type
"""

import math
import time
import threading
import logging
from typing import Dict, List, Optional, Any, Callable, Tuple
from dataclasses import dataclass, field
from enum import Enum
from collections import defaultdict

logger = logging.getLogger(__name__)


class SearchMode(Enum):
    """Search mode for hybrid engine."""

    KEYWORD = "keyword"  # Keyword search only
    VECTOR = "vector"  # Vector search only
    HYBRID = "hybrid"  # Combined keyword + vector


@dataclass(slots=True)
class SearchResult:
    """A search result with relevance scoring."""

    id: str
    content: str
    score: float
    keyword_score: float = 0.0
    vector_score: float = 0.0
    source: str = "hybrid"
    metadata: Dict[str, Any] = field(default_factory=dict)
    highlights: List[str] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "content": self.content,
            "score": self.score,
            "keyword_score": self.keyword_score,
            "vector_score": self.vector_score,
            "source": self.source,
            "metadata": self.metadata,
            "highlights": self.highlights,
            "created_at": self.created_at,
        }


@dataclass(slots=True)
class Document:
    """A document for indexing."""

    id: str
    content: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    embedding: Optional[List[float]] = None
    created_at: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "content": self.content,
            "metadata": self.metadata,
            "created_at": self.created_at,
        }


@dataclass
class HybridSearchEngine:
    """Hybrid search engine combining keyword and vector search.

    Features:
    - Keyword search with BM25-style scoring
    - Vector similarity search
    - RRF fusion for combining results
    - Configurable weights for each search type
    """

    vector_weight: float = 0.5
    keyword_weight: float = 0.5
    embedding_dim: int = 384
    k_rrf: int = 60  # RRF parameter

    _lock: threading.RLock = field(default_factory=threading.RLock)
    _documents: Dict[str, Document] = field(default_factory=dict)
    _embeddings: Dict[str, List[float]] = field(default_factory=dict)
    _inverted_index: Dict[str, List[str]] = field(default_factory=lambda: defaultdict(list))
    _doc_lengths: Dict[str, int] = field(default_factory=dict)
    _avg_doc_length: float = 0.0
    _embedding_func: Optional[Callable[[str], List[float]]] = None

    _stats: Dict[str, int] = field(
        default_factory=lambda: {
            "documents_indexed": 0,
            "keyword_searches": 0,
            "vector_searches": 0,
            "hybrid_searches": 0,
        }
    )

    def set_embedding_function(self, func: Callable[[str], List[float]]) -> None:
        """Set custom embedding function."""
        self._embedding_func = func

    def _generate_embedding(self, text: str) -> List[float]:
        """Generate embedding for text."""
        if self._embedding_func:
            return self._embedding_func(text)

        # Simple hash-based embedding for demo
        words = text.lower().split()
        embedding = [0.0] * self.embedding_dim

        for i, word in enumerate(words):
            word_hash = hash(word) % self.embedding_dim
            embedding[word_hash] = (embedding[word_hash] + 1.0 / (i + 1)) / 2

        # Normalize
        norm = math.sqrt(sum(x * x for x in embedding))
        if norm > 0:
            embedding = [x / norm for x in embedding]

        return embedding

    def index_document(
        self,
        doc_id: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None,
        embedding: Optional[List[float]] = None,
    ) -> Document:
        """Index a document for search."""
        with self._lock:
            # Generate embedding if not provided
            if embedding is None:
                embedding = self._generate_embedding(content)

            doc = Document(
                id=doc_id,
                content=content,
                metadata=metadata or {},
                embedding=embedding,
            )

            self._documents[doc_id] = doc
            self._embeddings[doc_id] = embedding

            # Build inverted index
            words = set(content.lower().split())
            for word in words:
                if doc_id not in self._inverted_index[word]:
                    self._inverted_index[word].append(doc_id)

            # Update document lengths for BM25
            self._doc_lengths[doc_id] = len(words)
            total_length = sum(self._doc_lengths.values())
            self._avg_doc_length = total_length / len(self._doc_lengths) if self._doc_lengths else 0

            self._stats["documents_indexed"] += 1

            logger.debug(f"Indexed document: {doc_id}")
            return doc

    def index_batch(
        self,
        documents: List[Tuple[str, str, Optional[Dict[str, Any]]]],
    ) -> List[Document]:
        """Index multiple documents at once."""
        return [
            self.index_document(doc_id, content, metadata)
            for doc_id, content, metadata in documents
        ]

    def remove_document(self, doc_id: str) -> bool:
        """Remove a document from the index."""
        with self._lock:
            if doc_id not in self._documents:
                return False

            doc = self._documents[doc_id]

            # Remove from inverted index
            words = set(doc.content.lower().split())
            for word in words:
                if doc_id in self._inverted_index.get(word, []):
                    self._inverted_index[word].remove(doc_id)
                    if not self._inverted_index[word]:
                        del self._inverted_index[word]

            del self._documents[doc_id]
            del self._embeddings[doc_id]
            del self._doc_lengths[doc_id]

            # Recalculate average
            total_length = sum(self._doc_lengths.values())
            self._avg_doc_length = total_length / len(self._doc_lengths) if self._doc_lengths else 0

            return True

    def _cosine_similarity(self, a: List[float], b: List[float]) -> float:
        """Calculate cosine similarity between two vectors."""
        dot_product = sum(x * y for x, y in zip(a, b))
        norm_a = math.sqrt(sum(x * x for x in a))
        norm_b = math.sqrt(sum(x * x for x in b))

        if norm_a == 0 or norm_b == 0:
            return 0.0

        return dot_product / (norm_a * norm_b)

    def _bm25_score(
        self,
        query_words: List[str],
        doc_id: str,
        k1: float = 1.5,
        b: float = 0.75,
    ) -> float:
        """Calculate BM25 score for a document."""
        doc_length = self._doc_lengths.get(doc_id, 0)
        if doc_length == 0 or self._avg_doc_length == 0:
            return 0.0

        score = 0.0
        N = len(self._documents)

        for word in query_words:
            # Document frequency
            df = len(self._inverted_index.get(word, []))
            if df == 0:
                continue

            # IDF
            idf = math.log((N - df + 0.5) / (df + 0.5) + 1)

            # Term frequency in document
            doc = self._documents.get(doc_id)
            if not doc:
                continue

            tf = doc.content.lower().split().count(word)

            # BM25 formula
            numerator = tf * (k1 + 1)
            denominator = tf + k1 * (1 - b + b * doc_length / self._avg_doc_length)

            score += idf * numerator / denominator

        return score

    def keyword_search(
        self,
        query: str,
        limit: int = 10,
        min_score: float = 0.0,
    ) -> List[SearchResult]:
        """Perform keyword-based search using BM25."""
        with self._lock:
            self._stats["keyword_searches"] += 1

            query_words = query.lower().split()

            # Find candidate documents
            candidates: Set[str] = set()
            for word in query_words:
                candidates.update(self._inverted_index.get(word, []))

            # Score candidates
            scored: List[Tuple[str, float]] = []
            for doc_id in candidates:
                score = self._bm25_score(query_words, doc_id)
                if score >= min_score:
                    scored.append((doc_id, score))

            # Sort and limit
            scored.sort(key=lambda x: -x[1])

            results: List[SearchResult] = []
            for doc_id, score in scored[:limit]:
                doc = self._documents.get(doc_id)
                if doc:
                    # Generate highlights
                    highlights = self._get_highlights(doc.content, query_words)

                    results.append(
                        SearchResult(
                            id=doc_id,
                            content=doc.content,
                            score=score,
                            keyword_score=score,
                            source="keyword",
                            metadata=doc.metadata,
                            highlights=highlights,
                        )
                    )

            return results

    def vector_search(
        self,
        query: str,
        limit: int = 10,
        min_score: float = 0.0,
    ) -> List[SearchResult]:
        """Perform vector similarity search."""
        with self._lock:
            self._stats["vector_searches"] += 1

            query_embedding = self._generate_embedding(query)

            # Calculate similarities
            similarities: List[Tuple[str, float]] = []
            for doc_id, embedding in self._embeddings.items():
                sim = self._cosine_similarity(query_embedding, embedding)
                if sim >= min_score:
                    similarities.append((doc_id, sim))

            # Sort and limit
            similarities.sort(key=lambda x: -x[1])

            results: List[SearchResult] = []
            for doc_id, score in similarities[:limit]:
                doc = self._documents.get(doc_id)
                if doc:
                    results.append(
                        SearchResult(
                            id=doc_id,
                            content=doc.content,
                            score=score,
                            vector_score=score,
                            source="vector",
                            metadata=doc.metadata,
                        )
                    )

            return results

    def _get_highlights(self, content: str, query_words: List[str]) -> List[str]:
        """Generate highlights for search results."""
        words = content.split()
        query_set = set(w.lower() for w in query_words)
        highlights = []

        for i, word in enumerate(words):
            if word.lower().strip(".,!?") in query_set:
                start = max(0, i - 2)
                end = min(len(words), i + 3)
                highlight = " ".join(words[start:end])
                highlights.append(highlight)

        return highlights[:5]

    def hybrid_search(
        self,
        query: str,
        limit: int = 10,
        vector_weight: Optional[float] = None,
        keyword_weight: Optional[float] = None,
    ) -> List[SearchResult]:
        """Perform hybrid search combining keyword and vector search.

        Uses Reciprocal Rank Fusion (RRF) to combine results.
        """
        with self._lock:
            self._stats["hybrid_searches"] += 1

            v_weight = vector_weight if vector_weight is not None else self.vector_weight
            k_weight = keyword_weight if keyword_weight is not None else self.keyword_weight

            # Get results from both methods
            keyword_results = self.keyword_search(query, limit=limit * 2)
            vector_results = self.vector_search(query, limit=limit * 2)

            # Build rank maps
            keyword_ranks: Dict[str, int] = {}
            for i, result in enumerate(keyword_results):
                keyword_ranks[result.id] = i + 1

            vector_ranks: Dict[str, int] = {}
            for i, result in enumerate(vector_results):
                vector_ranks[result.id] = i + 1

            # RRF fusion
            all_ids = set(keyword_ranks.keys()) | set(vector_ranks.keys())
            fused_scores: List[Tuple[str, float, float, float]] = []

            for doc_id in all_ids:
                # RRF score
                k_rank = keyword_ranks.get(doc_id, 0)
                v_rank = vector_ranks.get(doc_id, 0)

                rrf_k = 1.0 / (self.k_rrf + k_rank) if k_rank > 0 else 0.0
                rrf_v = 1.0 / (self.k_rrf + v_rank) if v_rank > 0 else 0.0

                # Weighted combination
                combined = k_weight * rrf_k + v_weight * rrf_v

                # Get individual scores
                kw_score = 0.0
                vec_score = 0.0
                for r in keyword_results:
                    if r.id == doc_id:
                        kw_score = r.keyword_score
                        break
                for r in vector_results:
                    if r.id == doc_id:
                        vec_score = r.vector_score
                        break

                fused_scores.append((doc_id, combined, kw_score, vec_score))

            # Sort by fused score
            fused_scores.sort(key=lambda x: -x[1])

            # Build results
            results: List[SearchResult] = []
            for doc_id, score, kw_score, vec_score in fused_scores[:limit]:
                doc = self._documents.get(doc_id)
                if doc:
                    query_words = query.lower().split()
                    highlights = self._get_highlights(doc.content, query_words)

                    results.append(
                        SearchResult(
                            id=doc_id,
                            content=doc.content,
                            score=score,
                            keyword_score=kw_score,
                            vector_score=vec_score,
                            source="hybrid",
                            metadata=doc.metadata,
                            highlights=highlights,
                        )
                    )

            return results

    def search(
        self,
        query: str,
        limit: int = 10,
        mode: SearchMode = SearchMode.HYBRID,
    ) -> List[SearchResult]:
        """Search using the specified mode."""
        if mode == SearchMode.KEYWORD:
            return self.keyword_search(query, limit)
        elif mode == SearchMode.VECTOR:
            return self.vector_search(query, limit)
        else:
            return self.hybrid_search(query, limit)

    def get_document(self, doc_id: str) -> Optional[Document]:
        """Get a document by ID."""
        return self._documents.get(doc_id)

    def get_similar(
        self,
        doc_id: str,
        limit: int = 10,
    ) -> List[SearchResult]:
        """Find documents similar to a given document."""
        with self._lock:
            if doc_id not in self._embeddings:
                return []

            embedding = self._embeddings[doc_id]

            similarities: List[Tuple[str, float]] = []
            for other_id, other_embedding in self._embeddings.items():
                if other_id != doc_id:
                    sim = self._cosine_similarity(embedding, other_embedding)
                    similarities.append((other_id, sim))

            similarities.sort(key=lambda x: -x[1])

            results: List[SearchResult] = []
            for other_id, score in similarities[:limit]:
                doc = self._documents.get(other_id)
                if doc:
                    results.append(
                        SearchResult(
                            id=other_id,
                            content=doc.content,
                            score=score,
                            vector_score=score,
                            source="similar",
                            metadata=doc.metadata,
                        )
                    )

            return results

    def get_stats(self) -> Dict[str, Any]:
        """Get search engine statistics."""
        with self._lock:
            return {
                **self._stats,
                "total_documents": len(self._documents),
                "unique_terms": len(self._inverted_index),
                "embedding_dim": self.embedding_dim,
                "vector_weight": self.vector_weight,
                "keyword_weight": self.keyword_weight,
            }

    def clear(self) -> None:
        """Clear all indexed documents."""
        with self._lock:
            self._documents.clear()
            self._embeddings.clear()
            self._inverted_index.clear()
            self._doc_lengths.clear()
            self._avg_doc_length = 0.0
            logger.info("Cleared search index")
