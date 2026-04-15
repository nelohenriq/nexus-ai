"""Semantic Search - Vector embeddings and similarity search."""

import sqlite3
import json
import threading
import time
import logging
import hashlib
import math
from typing import Dict, List, Optional, Any, Tuple, Callable, Set
from dataclasses import dataclass, field
from enum import Enum
from collections import defaultdict

logger = logging.getLogger(__name__)


class EmbeddingModel(Enum):
    """Types of embedding models."""

    SIMPLE = "simple"
    OPENAI = "openai"
    SENTENCE_TRANSFORMER = "sentence_transformer"
    CUSTOM = "custom"


@dataclass
class Document:
    """A document for indexing."""

    id: str
    content: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    embedding: Optional[List[float]] = None
    created_at: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "content": self.content,
            "metadata": self.metadata,
            "created_at": self.created_at,
        }


@dataclass
class SearchResult:
    """A search result with relevance score."""

    document: Document
    score: float
    match_type: str = "vector"
    highlights: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "document": self.document.to_dict(),
            "score": self.score,
            "match_type": self.match_type,
            "highlights": self.highlights,
        }


class SemanticSearch:
    """Semantic search with vector embeddings and hybrid retrieval."""

    def __init__(
        self,
        db_path: Optional[str] = None,
        embedding_dim: int = 384,
        embedding_model: EmbeddingModel = EmbeddingModel.SIMPLE,
    ):
        self._db_path = db_path or ":memory:"
        self._embedding_dim = embedding_dim
        self._embedding_model = embedding_model
        self._lock = threading.RLock()

        self._documents: Dict[str, Document] = {}
        self._embeddings: Dict[str, List[float]] = {}
        self._keyword_index: Dict[str, List[str]] = defaultdict(list)
        self._embedding_func: Optional[Callable[[str], List[float]]] = None

        if self._db_path != ":memory:":
            self._init_db()

        self._stats = {
            "documents_indexed": 0,
            "searches_executed": 0,
            "vector_searches": 0,
            "keyword_searches": 0,
            "hybrid_searches": 0,
        }

    def _init_db(self) -> None:
        """Initialize SQLite database."""
        conn = sqlite3.connect(self._db_path)
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY,
                content TEXT NOT NULL,
                metadata TEXT DEFAULT '{}',
                embedding BLOB,
                created_at REAL
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS embeddings (
                doc_id TEXT PRIMARY KEY,
                embedding BLOB NOT NULL,
                FOREIGN KEY (doc_id) REFERENCES documents(id)
            )
        """)

        conn.commit()
        conn.close()

    def set_embedding_function(self, func: Callable[[str], List[float]]) -> None:
        """Set custom embedding function."""
        self._embedding_func = func

    def _generate_embedding(self, text: str) -> List[float]:
        """Generate embedding for text."""
        if self._embedding_func:
            return self._embedding_func(text)

        words = text.lower().split()
        embedding = [0.0] * self._embedding_dim

        for i, word in enumerate(words):
            word_hash = hashlib.md5(word.encode()).hexdigest()
            word_value = int(word_hash[:8], 16) / (16**8)

            for j in range(min(len(word), self._embedding_dim)):
                idx = (ord(word[j]) + i) % self._embedding_dim
                embedding[idx] = (embedding[idx] + word_value) / 2

        norm = math.sqrt(sum(x * x for x in embedding))
        if norm > 0:
            embedding = [x / norm for x in embedding]

        return embedding

    def index_document(
        self,
        doc_id: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Document:
        """Index a document for search."""
        with self._lock:
            embedding = self._generate_embedding(content)

            document = Document(
                id=doc_id,
                content=content,
                metadata=metadata or {},
                embedding=embedding,
            )

            self._documents[doc_id] = document
            self._embeddings[doc_id] = embedding

            words = set(content.lower().split())
            for word in words:
                if word not in self._keyword_index:
                    self._keyword_index[word] = []
                self._keyword_index[word].append(doc_id)

            self._stats["documents_indexed"] += 1

            if self._db_path != ":memory:":
                self._persist_document(document)

            return document

    def _persist_document(self, document: Document) -> None:
        """Persist document to database."""
        conn = sqlite3.connect(self._db_path)
        cursor = conn.cursor()

        embedding_blob = json.dumps(document.embedding).encode() if document.embedding else None

        cursor.execute(
            """
            INSERT OR REPLACE INTO documents (id, content, metadata, embedding, created_at)
            VALUES (?, ?, ?, ?, ?)
        """,
            (
                document.id,
                document.content,
                json.dumps(document.metadata),
                embedding_blob,
                document.created_at,
            ),
        )

        conn.commit()
        conn.close()

    def index_batch(
        self, documents: List[Tuple[str, str, Optional[Dict[str, Any]]]]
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

            document = self._documents[doc_id]

            words = set(document.content.lower().split())
            for word in words:
                if word in self._keyword_index:
                    if doc_id in self._keyword_index[word]:
                        self._keyword_index[word].remove(doc_id)
                    if not self._keyword_index[word]:
                        del self._keyword_index[word]

            del self._documents[doc_id]
            del self._embeddings[doc_id]

            if self._db_path != ":memory:":
                conn = sqlite3.connect(self._db_path)
                cursor = conn.cursor()
                cursor.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
                conn.commit()
                conn.close()

            return True

    def _cosine_similarity(self, a: List[float], b: List[float]) -> float:
        """Calculate cosine similarity between two vectors."""
        dot_product = sum(x * y for x, y in zip(a, b))
        norm_a = math.sqrt(sum(x * x for x in a))
        norm_b = math.sqrt(sum(x * x for x in b))

        if norm_a == 0 or norm_b == 0:
            return 0.0

        return dot_product / (norm_a * norm_b)

    def vector_search(
        self,
        query: str,
        limit: int = 10,
        threshold: float = 0.0,
    ) -> List[SearchResult]:
        """Search using vector similarity."""
        with self._lock:
            self._stats["searches_executed"] += 1
            self._stats["vector_searches"] += 1

            query_embedding = self._generate_embedding(query)

            similarities: List[Tuple[str, float]] = []
            for doc_id, embedding in self._embeddings.items():
                sim = self._cosine_similarity(query_embedding, embedding)
                if sim >= threshold:
                    similarities.append((doc_id, sim))

            similarities.sort(key=lambda x: -x[1])

            results: List[SearchResult] = []
            for doc_id, score in similarities[:limit]:
                if doc_id in self._documents:
                    results.append(
                        SearchResult(
                            document=self._documents[doc_id],
                            score=score,
                            match_type="vector",
                        )
                    )

            return results

    def keyword_search(
        self,
        query: str,
        limit: int = 10,
    ) -> List[SearchResult]:
        """Search using keyword matching."""
        with self._lock:
            self._stats["searches_executed"] += 1
            self._stats["keyword_searches"] += 1

            query_words = set(query.lower().split())

            doc_scores: Dict[str, int] = defaultdict(int)
            for word in query_words:
                if word in self._keyword_index:
                    for doc_id in self._keyword_index[word]:
                        doc_scores[doc_id] += 1

            max_score = max(doc_scores.values()) if doc_scores else 1

            results: List[SearchResult] = []
            for doc_id, count in sorted(doc_scores.items(), key=lambda x: -x[1])[:limit]:
                if doc_id in self._documents:
                    results.append(
                        SearchResult(
                            document=self._documents[doc_id],
                            score=count / max_score,
                            match_type="keyword",
                            highlights=self._get_highlights(self._documents[doc_id], query_words),
                        )
                    )

            return results

    def _get_highlights(self, document: Document, query_words: Set[str]) -> List[str]:
        """Get highlighted snippets from document."""
        words = document.content.split()
        highlights = []

        for i, word in enumerate(words):
            if word.lower().strip(".,!?") in query_words:
                start = max(0, i - 3)
                end = min(len(words), i + 4)
                highlight = " ".join(words[start:end])
                highlights.append(highlight)

        return highlights[:5]

    def hybrid_search(
        self,
        query: str,
        limit: int = 10,
        vector_weight: float = 0.7,
        keyword_weight: float = 0.3,
    ) -> List[SearchResult]:
        """Search using both vector and keyword methods."""
        with self._lock:
            self._stats["searches_executed"] += 1
            self._stats["hybrid_searches"] += 1

            vector_results = self.vector_search(query, limit=limit * 2)
            keyword_results = self.keyword_search(query, limit=limit * 2)

            combined_scores: Dict[str, Tuple[Document, float, float]] = {}

            for result in vector_results:
                combined_scores[result.document.id] = (
                    result.document,
                    result.score,
                    0.0,
                )

            for result in keyword_results:
                if result.document.id in combined_scores:
                    doc, vec_score, _ = combined_scores[result.document.id]
                    combined_scores[result.document.id] = (doc, vec_score, result.score)
                else:
                    combined_scores[result.document.id] = (
                        result.document,
                        0.0,
                        result.score,
                    )

            final_results: List[SearchResult] = []
            for doc_id, (doc, vec_score, kw_score) in combined_scores.items():
                combined = vec_score * vector_weight + kw_score * keyword_weight
                final_results.append(
                    SearchResult(
                        document=doc,
                        score=combined,
                        match_type="hybrid",
                    )
                )

            final_results.sort(key=lambda x: -x.score)
            return final_results[:limit]

    def get_document(self, doc_id: str) -> Optional[Document]:
        """Get a document by ID."""
        return self._documents.get(doc_id)

    def get_similar_documents(
        self,
        doc_id: str,
        limit: int = 10,
    ) -> List[SearchResult]:
        """Find documents similar to a given document."""
        if doc_id not in self._embeddings:
            return []

        with self._lock:
            embedding = self._embeddings[doc_id]

            similarities: List[Tuple[str, float]] = []
            for other_id, other_embedding in self._embeddings.items():
                if other_id != doc_id:
                    sim = self._cosine_similarity(embedding, other_embedding)
                    similarities.append((other_id, sim))

            similarities.sort(key=lambda x: -x[1])

            results: List[SearchResult] = []
            for other_id, score in similarities[:limit]:
                if other_id in self._documents:
                    results.append(
                        SearchResult(
                            document=self._documents[other_id],
                            score=score,
                            match_type="similar",
                        )
                    )

            return results

    def get_stats(self) -> Dict[str, Any]:
        """Get search engine statistics."""
        with self._lock:
            return {
                **self._stats,
                "total_documents": len(self._documents),
                "unique_keywords": len(self._keyword_index),
                "embedding_dim": self._embedding_dim,
                "embedding_model": self._embedding_model.value,
            }

    def clear(self) -> None:
        """Clear all indexed documents."""
        with self._lock:
            self._documents.clear()
            self._embeddings.clear()
            self._keyword_index.clear()

            if self._db_path != ":memory:":
                conn = sqlite3.connect(self._db_path)
                cursor = conn.cursor()
                cursor.execute("DELETE FROM documents")
                conn.commit()
                conn.close()

    def rebuild_index(self) -> None:
        """Rebuild the search index."""
        with self._lock:
            self._keyword_index.clear()

            for doc_id, document in self._documents.items():
                words = set(document.content.lower().split())
                for word in words:
                    if word not in self._keyword_index:
                        self._keyword_index[word] = []
                    self._keyword_index[word].append(doc_id)
