"""Unit tests for Hybrid Search Engine."""

import pytest
import time

from nexus.search.hybrid import (
    HybridSearchEngine,
    SearchResult,
    Document,
    SearchMode,
)


class TestSearchResult:
    """Tests for SearchResult."""

    def test_init(self):
        """Test SearchResult initialization."""
        result = SearchResult(
            id="doc1",
            content="test content",
            score=0.95,
        )

        assert result.id == "doc1"
        assert result.content == "test content"
        assert result.score == 0.95
        assert result.keyword_score == 0.0
        assert result.vector_score == 0.0
        assert result.source == "hybrid"
        assert result.metadata == {}
        assert result.highlights == []

    def test_to_dict(self):
        """Test SearchResult to_dict."""
        result = SearchResult(
            id="doc1",
            content="test content",
            score=0.95,
            keyword_score=0.8,
            vector_score=0.9,
        )

        data = result.to_dict()
        assert data["id"] == "doc1"
        assert data["content"] == "test content"
        assert data["score"] == 0.95
        assert data["keyword_score"] == 0.8
        assert data["vector_score"] == 0.9


class TestDocument:
    """Tests for Document."""

    def test_init(self):
        """Test Document initialization."""
        doc = Document(
            id="doc1",
            content="test content",
        )

        assert doc.id == "doc1"
        assert doc.content == "test content"
        assert doc.metadata == {}
        assert doc.embedding is None

    def test_with_embedding(self):
        """Test Document with embedding."""
        embedding = [0.1, 0.2, 0.3]
        doc = Document(
            id="doc1",
            content="test",
            embedding=embedding,
        )

        assert doc.embedding == embedding

    def test_to_dict(self):
        """Test Document to_dict."""
        doc = Document(
            id="doc1",
            content="test content",
            metadata={"key": "value"},
        )

        data = doc.to_dict()
        assert data["id"] == "doc1"
        assert data["content"] == "test content"
        assert data["metadata"]["key"] == "value"


class TestHybridSearchEngine:
    """Tests for HybridSearchEngine."""

    def test_init(self):
        """Test HybridSearchEngine initialization."""
        engine = HybridSearchEngine()

        assert engine.vector_weight == 0.5
        assert engine.keyword_weight == 0.5
        assert engine.embedding_dim == 384
        assert engine.k_rrf == 60

    def test_init_custom_weights(self):
        """Test HybridSearchEngine with custom weights."""
        engine = HybridSearchEngine(
            vector_weight=0.7,
            keyword_weight=0.3,
        )

        assert engine.vector_weight == 0.7
        assert engine.keyword_weight == 0.3

    def test_index_document(self):
        """Test indexing a document."""
        engine = HybridSearchEngine()
        doc = engine.index_document(
            doc_id="doc1",
            content="The quick brown fox jumps over the lazy dog",
        )

        assert doc.id == "doc1"
        assert "quick" in doc.content
        assert doc.embedding is not None
        assert len(doc.embedding) == engine.embedding_dim

    def test_index_document_with_metadata(self):
        """Test indexing a document with metadata."""
        engine = HybridSearchEngine()
        doc = engine.index_document(
            doc_id="doc1",
            content="test content",
            metadata={"author": "test", "date": "2024-01-01"},
        )

        assert doc.metadata["author"] == "test"
        assert doc.metadata["date"] == "2024-01-01"

    def test_index_batch(self):
        """Test batch indexing."""
        engine = HybridSearchEngine()
        docs = engine.index_batch(
            [
                ("doc1", "content one", None),
                ("doc2", "content two", None),
                ("doc3", "content three", {"key": "value"}),
            ]
        )

        assert len(docs) == 3
        assert docs[0].id == "doc1"
        assert docs[2].metadata["key"] == "value"

    def test_remove_document(self):
        """Test removing a document."""
        engine = HybridSearchEngine()
        engine.index_document("doc1", "test content")

        result = engine.remove_document("doc1")
        assert result is True

        doc = engine.get_document("doc1")
        assert doc is None

    def test_remove_nonexistent(self):
        """Test removing nonexistent document."""
        engine = HybridSearchEngine()
        result = engine.remove_document("nonexistent")
        assert result is False

    def test_keyword_search(self):
        """Test keyword search."""
        engine = HybridSearchEngine()
        engine.index_document("doc1", "Python programming language")
        engine.index_document("doc2", "Java programming language")
        engine.index_document("doc3", "Cooking recipes")

        results = engine.keyword_search("programming", limit=10)

        assert len(results) >= 1
        assert all(r.source == "keyword" for r in results)
        # Documents with "programming" should rank higher
        if len(results) >= 2:
            assert results[0].id in ["doc1", "doc2"]

    def test_vector_search(self):
        """Test vector search."""
        engine = HybridSearchEngine()
        engine.index_document("doc1", "Python is a programming language")
        engine.index_document("doc2", "Java is another programming language")
        engine.index_document("doc3", "Cooking is fun")

        results = engine.vector_search("programming", limit=10)

        assert len(results) >= 1
        assert all(r.source == "vector" for r in results)

    def test_hybrid_search(self):
        """Test hybrid search."""
        engine = HybridSearchEngine()
        engine.index_document("doc1", "Python programming tutorial")
        engine.index_document("doc2", "Java programming guide")
        engine.index_document("doc3", "Cooking recipes")

        results = engine.hybrid_search("programming", limit=10)

        assert len(results) >= 1
        assert all(r.source == "hybrid" for r in results)

    def test_search_modes(self):
        """Test different search modes."""
        engine = HybridSearchEngine()
        engine.index_document("doc1", "Python programming")
        engine.index_document("doc2", "Java programming")

        # Keyword mode
        results = engine.search("programming", mode=SearchMode.KEYWORD)
        assert all(r.source == "keyword" for r in results)

        # Vector mode
        results = engine.search("programming", mode=SearchMode.VECTOR)
        assert all(r.source == "vector" for r in results)

        # Hybrid mode
        results = engine.search("programming", mode=SearchMode.HYBRID)
        assert all(r.source == "hybrid" for r in results)

    def test_get_similar(self):
        """Test finding similar documents."""
        engine = HybridSearchEngine()
        engine.index_document("doc1", "Python programming")
        engine.index_document("doc2", "Python coding")
        engine.index_document("doc3", "Cooking recipes")

        results = engine.get_similar("doc1", limit=5)

        assert len(results) >= 1
        assert all(r.id != "doc1" for r in results)
        assert all(r.source == "similar" for r in results)

    def test_get_stats(self):
        """Test getting statistics."""
        engine = HybridSearchEngine()
        engine.index_document("doc1", "test")
        engine.index_document("doc2", "another test")

        engine.keyword_search("test")
        engine.vector_search("test")

        stats = engine.get_stats()

        assert stats["documents_indexed"] == 2
        assert stats["keyword_searches"] == 1
        assert stats["vector_searches"] == 1
        assert stats["total_documents"] == 2

    def test_clear(self):
        """Test clearing the index."""
        engine = HybridSearchEngine()
        engine.index_document("doc1", "test")
        engine.index_document("doc2", "another test")

        engine.clear()

        stats = engine.get_stats()
        assert stats["total_documents"] == 0

    def test_custom_embedding_function(self):
        """Test custom embedding function."""
        engine = HybridSearchEngine(embedding_dim=3)

        def custom_embed(text):
            return [1.0, 2.0, 3.0]

        engine.set_embedding_function(custom_embed)
        doc = engine.index_document("doc1", "test")

        assert doc.embedding == [1.0, 2.0, 3.0]

    def test_highlights(self):
        """Test highlight generation."""
        engine = HybridSearchEngine()
        engine.index_document("doc1", "The quick brown fox jumps")

        results = engine.keyword_search("quick")

        if results and results[0].highlights:
            assert "quick" in results[0].highlights[0].lower()

    def test_min_score_filter(self):
        """Test minimum score filtering."""
        engine = HybridSearchEngine()
        engine.index_document("doc1", "Python programming")
        engine.index_document("doc2", "Cooking recipes")

        results = engine.keyword_search("Python", min_score=1.0)

        # With high min_score, should filter out low-score results
        assert all(r.score >= 1.0 for r in results)

    def test_thread_safety(self):
        """Test thread safety."""
        import threading

        engine = HybridSearchEngine()
        errors = []

        def index_docs():
            try:
                for i in range(10):
                    engine.index_document(
                        f"thread_doc_{threading.current_thread().name}_{i}", f"content {i}"
                    )
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=index_docs, name=f"t{i}") for i in range(3)]

        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0
        stats = engine.get_stats()
        assert stats["total_documents"] == 30
