"""Unit tests for Semantic Search."""

import pytest
import time

from nexus.knowledge.search import (
    SemanticSearch,
    Document,
    SearchResult,
    EmbeddingModel,
)


class TestSemanticSearch:
    """Tests for SemanticSearch."""

    def test_init(self):
        """Test initialization."""
        search = SemanticSearch()
        assert search._documents == {}
        assert search._embeddings == {}

    def test_init_with_params(self):
        """Test initialization with parameters."""
        search = SemanticSearch(
            embedding_dim=512,
            embedding_model=EmbeddingModel.SIMPLE,
        )
        assert search._embedding_dim == 512

    def test_index_document(self):
        """Test indexing a document."""
        search = SemanticSearch()
        doc = search.index_document(
            doc_id="doc1",
            content="Hello world",
            metadata={"source": "test"},
        )

        assert doc.id == "doc1"
        assert doc.content == "Hello world"
        assert doc.embedding is not None
        assert "doc1" in search._documents

    def test_index_batch(self):
        """Test batch indexing."""
        search = SemanticSearch()
        docs = search.index_batch(
            [
                ("doc1", "Hello world", {"source": "test"}),
                ("doc2", "Goodbye world", {"source": "test"}),
            ]
        )

        assert len(docs) == 2
        assert len(search._documents) == 2

    def test_remove_document(self):
        """Test removing a document."""
        search = SemanticSearch()
        search.index_document("doc1", "Hello world")

        result = search.remove_document("doc1")
        assert result is True
        assert "doc1" not in search._documents

    def test_remove_nonexistent(self):
        """Test removing nonexistent document."""
        search = SemanticSearch()
        result = search.remove_document("nonexistent")
        assert result is False

    def test_get_document(self):
        """Test getting a document."""
        search = SemanticSearch()
        search.index_document("doc1", "Hello world")

        doc = search.get_document("doc1")
        assert doc is not None
        assert doc.id == "doc1"

        doc = search.get_document("nonexistent")
        assert doc is None

    def test_vector_search(self):
        """Test vector search."""
        search = SemanticSearch()
        search.index_document("doc1", "Hello world")
        search.index_document("doc2", "Hello there")
        search.index_document("doc3", "Goodbye world")

        results = search.vector_search("Hello", limit=2)
        assert len(results) <= 2
        assert all(isinstance(r, SearchResult) for r in results)

    def test_vector_search_with_threshold(self):
        """Test vector search with threshold."""
        search = SemanticSearch()
        search.index_document("doc1", "Hello world")

        results = search.vector_search("completely different xyz", threshold=0.99)
        assert len(results) == 0

    def test_keyword_search(self):
        """Test keyword search."""
        search = SemanticSearch()
        search.index_document("doc1", "Hello world")
        search.index_document("doc2", "Hello there")
        search.index_document("doc3", "Goodbye world")

        results = search.keyword_search("Hello world", limit=10)
        assert len(results) >= 1

    def test_keyword_search_highlights(self):
        """Test keyword search with highlights."""
        search = SemanticSearch()
        search.index_document("doc1", "Hello world from the test")

        results = search.keyword_search("world", limit=10)
        assert len(results) >= 1
        assert len(results[0].highlights) >= 1

    def test_hybrid_search(self):
        """Test hybrid search."""
        search = SemanticSearch()
        search.index_document("doc1", "Hello world")
        search.index_document("doc2", "Goodbye world")

        results = search.hybrid_search(
            "Hello",
            limit=10,
            vector_weight=0.7,
            keyword_weight=0.3,
        )
        assert len(results) >= 1
        assert all(r.match_type == "hybrid" for r in results)

    def test_get_similar_documents(self):
        """Test finding similar documents."""
        search = SemanticSearch()
        search.index_document("doc1", "Hello world")
        search.index_document("doc2", "Hello there")
        search.index_document("doc3", "Completely different content")

        results = search.get_similar_documents("doc1", limit=2)
        assert len(results) <= 2

    def test_get_similar_nonexistent(self):
        """Test finding similar for nonexistent document."""
        search = SemanticSearch()
        results = search.get_similar_documents("nonexistent")
        assert len(results) == 0

    def test_custom_embedding_function(self):
        """Test custom embedding function."""
        search = SemanticSearch()

        def custom_embed(text):
            return [1.0] * search._embedding_dim

        search.set_embedding_function(custom_embed)
        search.index_document("doc1", "Hello")

        assert search._embeddings["doc1"] == [1.0] * search._embedding_dim

    def test_get_stats(self):
        """Test getting statistics."""
        search = SemanticSearch()
        search.index_document("doc1", "Hello")

        stats = search.get_stats()
        assert stats["total_documents"] == 1
        assert stats["documents_indexed"] == 1

    def test_clear(self):
        """Test clearing the index."""
        search = SemanticSearch()
        search.index_document("doc1", "Hello")

        search.clear()
        assert len(search._documents) == 0
        assert len(search._embeddings) == 0

    def test_rebuild_index(self):
        """Test rebuilding the index."""
        search = SemanticSearch()
        search.index_document("doc1", "Hello world")

        search._keyword_index.clear()
        search.rebuild_index()

        assert "hello" in search._keyword_index
        assert "world" in search._keyword_index


class TestDocument:
    """Tests for Document dataclass."""

    def test_defaults(self):
        """Test default values."""
        doc = Document(id="doc1", content="Hello")

        assert doc.id == "doc1"
        assert doc.content == "Hello"
        assert doc.metadata == {}
        assert doc.embedding is None

    def test_to_dict(self):
        """Test converting to dict."""
        doc = Document(
            id="doc1",
            content="Hello",
            metadata={"source": "test"},
        )

        data = doc.to_dict()
        assert data["id"] == "doc1"
        assert data["content"] == "Hello"
        assert data["metadata"]["source"] == "test"


class TestSearchResult:
    """Tests for SearchResult dataclass."""

    def test_defaults(self):
        """Test default values."""
        doc = Document(id="doc1", content="Hello")
        result = SearchResult(document=doc, score=0.9)

        assert result.document == doc
        assert result.score == 0.9
        assert result.match_type == "vector"
        assert result.highlights == []

    def test_to_dict(self):
        """Test converting to dict."""
        doc = Document(id="doc1", content="Hello")
        result = SearchResult(
            document=doc,
            score=0.9,
            match_type="keyword",
            highlights=["Hello"],
        )

        data = result.to_dict()
        assert data["score"] == 0.9
        assert data["match_type"] == "keyword"


class TestEmbeddingModel:
    """Tests for EmbeddingModel enum."""

    def test_values(self):
        """Test enum values."""
        assert EmbeddingModel.SIMPLE.value == "simple"
        assert EmbeddingModel.OPENAI.value == "openai"
        assert EmbeddingModel.SENTENCE_TRANSFORMER.value == "sentence_transformer"
        assert EmbeddingModel.CUSTOM.value == "custom"
