"""Unit tests for Knowledge Graph."""

import pytest
import time

from nexus.knowledge.graph import (
    KnowledgeGraph,
    Triple,
    Entity,
    GraphPath,
    RelationType,
)


class TestKnowledgeGraph:
    """Tests for KnowledgeGraph."""

    def test_init(self):
        """Test initialization."""
        kg = KnowledgeGraph()
        assert kg._in_memory_triples == {}
        assert kg._entities == {}

    def test_init_with_db(self):
        """Test initialization with database path."""
        kg = KnowledgeGraph(db_path=":memory:")
        assert kg._db_path == ":memory:"

    def test_add_triple(self):
        """Test adding a triple."""
        kg = KnowledgeGraph()
        triple = kg.add_triple(
            subject="cat",
            predicate="is_a",
            object="animal",
        )

        assert triple.subject == "cat"
        assert triple.predicate == "is_a"
        assert triple.object == "animal"
        assert triple.id is not None
        assert len(kg._in_memory_triples) == 1

    def test_add_triple_with_metadata(self):
        """Test adding a triple with metadata."""
        kg = KnowledgeGraph()
        triple = kg.add_triple(
            subject="cat",
            predicate="is_a",
            object="animal",
            confidence=0.9,
            source="wikipedia",
            metadata={"url": "https://wikipedia.org/cat"},
        )

        assert triple.confidence == 0.9
        assert triple.source == "wikipedia"
        assert triple.metadata["url"] is not None

    def test_add_entity(self):
        """Test adding an entity."""
        kg = KnowledgeGraph()
        entity = kg.add_entity(
            name="cat",
            entity_type="animal",
            properties={"legs": 4, "fur": True},
            aliases=["kitty", "feline"],
        )

        assert entity.name == "cat"
        assert entity.entity_type == "animal"
        assert entity.properties["legs"] == 4
        assert "kitty" in entity.aliases

    def test_get_entity(self):
        """Test getting an entity."""
        kg = KnowledgeGraph()
        kg.add_entity("cat")

        entity = kg.get_entity("cat")
        assert entity is not None
        assert entity.name == "cat"

        entity = kg.get_entity("nonexistent")
        assert entity is None

    def test_query_by_subject(self):
        """Test querying by subject."""
        kg = KnowledgeGraph()
        kg.add_triple("cat", "is_a", "animal")
        kg.add_triple("cat", "has_a", "tail")
        kg.add_triple("dog", "is_a", "animal")

        results = kg.query(subject="cat")
        assert len(results) == 2

    def test_query_by_predicate(self):
        """Test querying by predicate."""
        kg = KnowledgeGraph()
        kg.add_triple("cat", "is_a", "animal")
        kg.add_triple("dog", "is_a", "animal")
        kg.add_triple("cat", "has_a", "tail")

        results = kg.query(predicate="is_a")
        assert len(results) == 2

    def test_query_by_object(self):
        """Test querying by object."""
        kg = KnowledgeGraph()
        kg.add_triple("cat", "is_a", "animal")
        kg.add_triple("dog", "is_a", "animal")
        kg.add_triple("bird", "is_a", "creature")

        results = kg.query(object="animal")
        assert len(results) == 2

    def test_query_combined(self):
        """Test querying with multiple constraints."""
        kg = KnowledgeGraph()
        kg.add_triple("cat", "is_a", "animal")
        kg.add_triple("cat", "has_a", "tail")
        kg.add_triple("dog", "is_a", "animal")

        results = kg.query(subject="cat", predicate="is_a")
        assert len(results) == 1
        assert results[0].object == "animal"

    def test_get_relations_out(self):
        """Test getting outgoing relations."""
        kg = KnowledgeGraph()
        kg.add_triple("cat", "is_a", "animal")
        kg.add_triple("cat", "has_a", "tail")

        relations = kg.get_relations("cat", direction="out")
        assert len(relations) == 2

    def test_get_relations_in(self):
        """Test getting incoming relations."""
        kg = KnowledgeGraph()
        kg.add_triple("cat", "is_a", "animal")
        kg.add_triple("dog", "is_a", "animal")

        relations = kg.get_relations("animal", direction="in")
        assert len(relations) == 2

    def test_find_path_direct(self):
        """Test finding direct path."""
        kg = KnowledgeGraph()
        kg.add_triple("cat", "is_a", "animal")

        path = kg.find_path("cat", "animal")
        assert path is not None
        assert path.nodes == ["cat", "animal"]
        assert path.length() == 1

    def test_find_path_multi_hop(self):
        """Test finding multi-hop path."""
        kg = KnowledgeGraph()
        kg.add_triple("cat", "is_a", "animal")
        kg.add_triple("animal", "is_a", "organism")

        path = kg.find_path("cat", "organism")
        assert path is not None
        assert "cat" in path.nodes
        assert "animal" in path.nodes
        assert "organism" in path.nodes

    def test_find_path_no_path(self):
        """Test finding path when none exists."""
        kg = KnowledgeGraph()
        kg.add_triple("cat", "is_a", "animal")

        path = kg.find_path("cat", "nonexistent")
        assert path is None

    def test_find_path_max_depth(self):
        """Test path finding with max depth."""
        kg = KnowledgeGraph()
        kg.add_triple("a", "rel", "b")
        kg.add_triple("b", "rel", "c")
        kg.add_triple("c", "rel", "d")
        kg.add_triple("d", "rel", "e")

        path = kg.find_path("a", "e", max_depth=2)
        assert path is None

    def test_find_all_paths(self):
        """Test finding all paths."""
        kg = KnowledgeGraph()
        kg.add_triple("a", "rel1", "b")
        kg.add_triple("b", "rel2", "c")
        kg.add_triple("a", "rel3", "c")

        paths = kg.find_all_paths("a", "c")
        assert len(paths) >= 1

    def test_get_neighbors(self):
        """Test getting neighbors."""
        kg = KnowledgeGraph()
        kg.add_triple("cat", "is_a", "animal")
        kg.add_triple("animal", "is_a", "organism")
        kg.add_triple("dog", "is_a", "animal")

        neighbors = kg.get_neighbors("animal", depth=1)
        assert "cat" in neighbors or "dog" in neighbors

    def test_infer_direct(self):
        """Test direct inference."""
        kg = KnowledgeGraph()
        kg.add_triple("cat", "is_a", "animal")

        results = kg.infer("cat", "is_a")
        assert len(results) >= 1
        assert any(obj == "animal" for obj, _ in results)

    def test_infer_transitive(self):
        """Test transitive inference."""
        kg = KnowledgeGraph()
        kg.add_triple("cat", "is_a", "feline")
        kg.add_triple("feline", "is_a", "mammal")
        kg.add_triple("mammal", "is_a", "animal")

        results = kg.infer("cat", "is_a")
        objects = [obj for obj, _ in results]
        assert "feline" in objects
        assert "mammal" in objects
        assert "animal" in objects

    def test_delete_triple(self):
        """Test deleting a triple."""
        kg = KnowledgeGraph()
        triple = kg.add_triple("cat", "is_a", "animal")

        result = kg.delete_triple(triple.id)
        assert result is True
        assert len(kg._in_memory_triples) == 0

    def test_delete_nonexistent_triple(self):
        """Test deleting nonexistent triple."""
        kg = KnowledgeGraph()
        result = kg.delete_triple("nonexistent")
        assert result is False

    def test_get_stats(self):
        """Test getting statistics."""
        kg = KnowledgeGraph()
        kg.add_triple("cat", "is_a", "animal")
        kg.add_triple("dog", "is_a", "animal")

        stats = kg.get_stats()
        assert stats["total_triples"] == 2
        assert stats["triples_added"] == 2

    def test_clear(self):
        """Test clearing the graph."""
        kg = KnowledgeGraph()
        kg.add_triple("cat", "is_a", "animal")
        kg.add_entity("cat")

        kg.clear()
        assert len(kg._in_memory_triples) == 0
        assert len(kg._entities) == 0

    def test_export_import_json(self):
        """Test exporting and importing JSON."""
        kg1 = KnowledgeGraph()
        kg1.add_triple("cat", "is_a", "animal")
        kg1.add_entity("cat")

        data = kg1.export_json()

        kg2 = KnowledgeGraph()
        kg2.import_json(data)

        assert len(kg2._in_memory_triples) == 1
        assert len(kg2._entities) == 1


class TestTriple:
    """Tests for Triple dataclass."""

    def test_defaults(self):
        """Test default values."""
        triple = Triple(
            subject="cat",
            predicate="is_a",
            object="animal",
        )

        assert triple.subject == "cat"
        assert triple.confidence == 1.0
        assert triple.source == "unknown"
        assert triple.metadata == {}

    def test_to_dict(self):
        """Test converting to dict."""
        triple = Triple(
            id="triple_1",
            subject="cat",
            predicate="is_a",
            object="animal",
        )

        data = triple.to_dict()
        assert data["id"] == "triple_1"
        assert data["subject"] == "cat"


class TestEntity:
    """Tests for Entity dataclass."""

    def test_defaults(self):
        """Test default values."""
        entity = Entity(name="cat")

        assert entity.name == "cat"
        assert entity.entity_type == "unknown"
        assert entity.properties == {}
        assert entity.aliases == []

    def test_to_dict(self):
        """Test converting to dict."""
        entity = Entity(
            name="cat",
            entity_type="animal",
            properties={"legs": 4},
        )

        data = entity.to_dict()
        assert data["name"] == "cat"
        assert data["entity_type"] == "animal"


class TestGraphPath:
    """Tests for GraphPath dataclass."""

    def test_length(self):
        """Test path length."""
        path = GraphPath(
            nodes=["a", "b", "c"],
            edges=["rel1", "rel2"],
        )

        assert path.length() == 2

    def test_to_dict(self):
        """Test converting to dict."""
        path = GraphPath(
            nodes=["a", "b"],
            edges=["rel1"],
            confidence=0.9,
        )

        data = path.to_dict()
        assert data["length"] == 1
        assert data["confidence"] == 0.9


class TestRelationType:
    """Tests for RelationType enum."""

    def test_values(self):
        """Test enum values."""
        assert RelationType.IS_A.value == "is_a"
        assert RelationType.HAS_A.value == "has_a"
        assert RelationType.PART_OF.value == "part_of"
        assert RelationType.RELATED_TO.value == "related_to"
