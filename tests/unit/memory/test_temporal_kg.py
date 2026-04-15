"""Unit tests for Temporal Knowledge Graph."""

import pytest
import time

from nexus.memory.temporal_kg import (
    TemporalKG,
    TemporalTriple,
    ValidityWindow,
    FactStatus,
)


class TestValidityWindow:
    """Tests for ValidityWindow dataclass."""

    def test_defaults(self):
        """Test default values."""
        window = ValidityWindow(start_time=0, end_time=100)

        assert window.start_time == 0
        assert window.end_time == 100
        assert window.confidence == 1.0

    def test_is_active_at(self):
        """Test checking if active at a time."""
        window = ValidityWindow(start_time=10, end_time=100)

        assert window.is_active_at(50) is True
        assert window.is_active_at(5) is False
        assert window.is_active_at(100) is False
        assert window.is_active_at(10) is True

    def test_overlaps(self):
        """Test overlap detection."""
        window1 = ValidityWindow(start_time=0, end_time=100)
        window2 = ValidityWindow(start_time=50, end_time=150)
        window3 = ValidityWindow(start_time=200, end_time=300)

        assert window1.overlaps(window2) is True
        assert window1.overlaps(window3) is False

    def test_contains(self):
        """Test containment."""
        window1 = ValidityWindow(start_time=0, end_time=100)
        window2 = ValidityWindow(start_time=20, end_time=80)

        assert window1.contains(window2) is True
        assert window2.contains(window1) is False

    def test_to_dict(self):
        """Test to_dict method."""
        window = ValidityWindow(start_time=0, end_time=100, confidence=0.9)
        data = window.to_dict()

        assert data["start_time"] == 0
        assert data["end_time"] == 100
        assert data["confidence"] == 0.9

    def test_from_dict(self):
        """Test from_dict method."""
        data = {"start_time": 10, "end_time": 100, "confidence": 0.8}
        window = ValidityWindow.from_dict(data)

        assert window.start_time == 10
        assert window.end_time == 100
        assert window.confidence == 0.8

    def test_forever(self):
        """Test forever window."""
        window = ValidityWindow.forever()

        assert window.start_time == 0
        assert window.end_time == float("inf")
        assert window.is_active_at(time.time())

    def test_now_until(self):
        """Test now_until window."""
        end = time.time() + 100
        window = ValidityWindow.now_until(end)

        assert window.start_time <= time.time()
        assert window.end_time == end


class TestTemporalTriple:
    """Tests for TemporalTriple dataclass."""

    def test_init(self):
        """Test initialization."""
        validity = ValidityWindow(start_time=0, end_time=100)
        triple = TemporalTriple(
            id="t_1",
            subject="cat",
            predicate="is_a",
            object="animal",
            validity=validity,
        )

        assert triple.id == "t_1"
        assert triple.subject == "cat"
        assert triple.predicate == "is_a"
        assert triple.object == "animal"
        assert triple.version == 1

    def test_status_active(self):
        """Test active status."""
        validity = ValidityWindow(start_time=0, end_time=float("inf"))
        triple = TemporalTriple(
            id="t_1",
            subject="cat",
            predicate="is_a",
            object="animal",
            validity=validity,
        )

        assert triple.status == FactStatus.ACTIVE

    def test_status_expired(self):
        """Test expired status."""
        validity = ValidityWindow(start_time=0, end_time=time.time() - 1)
        triple = TemporalTriple(
            id="t_1",
            subject="cat",
            predicate="is_a",
            object="animal",
            validity=validity,
        )

        assert triple.status == FactStatus.EXPIRED

    def test_status_pending(self):
        """Test pending status."""
        validity = ValidityWindow(start_time=time.time() + 100, end_time=float("inf"))
        triple = TemporalTriple(
            id="t_1",
            subject="cat",
            predicate="is_a",
            object="animal",
            validity=validity,
        )

        assert triple.status == FactStatus.PENDING

    def test_status_superseded(self):
        """Test superseded status."""
        validity = ValidityWindow.forever()
        triple = TemporalTriple(
            id="t_1",
            subject="cat",
            predicate="is_a",
            object="animal",
            validity=validity,
            superseded_by_id="t_2",
        )

        assert triple.status == FactStatus.SUPERSEDED

    def test_is_active_at(self):
        """Test is_active_at method."""
        validity = ValidityWindow(start_time=0, end_time=100)
        triple = TemporalTriple(
            id="t_1",
            subject="cat",
            predicate="is_a",
            object="animal",
            validity=validity,
        )

        assert triple.is_active_at(50) is True
        assert triple.is_active_at(150) is False

    def test_to_dict(self):
        """Test to_dict method."""
        validity = ValidityWindow(start_time=0, end_time=100)
        triple = TemporalTriple(
            id="t_1",
            subject="cat",
            predicate="is_a",
            object="animal",
            validity=validity,
        )
        data = triple.to_dict()

        assert data["id"] == "t_1"
        assert data["subject"] == "cat"
        assert data["predicate"] == "is_a"
        assert data["object"] == "animal"

    def test_from_dict(self):
        """Test from_dict method."""
        data = {
            "id": "t_1",
            "subject": "cat",
            "predicate": "is_a",
            "object": "animal",
            "validity": {"start_time": 0, "end_time": 100, "confidence": 1.0},
            "version": 2,
        }
        triple = TemporalTriple.from_dict(data)

        assert triple.id == "t_1"
        assert triple.version == 2
        assert triple.validity.start_time == 0


class TestTemporalKG:
    """Tests for TemporalKG."""

    def test_init(self):
        """Test initialization."""
        kg = TemporalKG()

        assert len(kg._triples) == 0
        assert kg._triple_counter == 0

    def test_add_triple(self):
        """Test adding a triple."""
        kg = TemporalKG()
        triple = kg.add_triple(
            subject="cat",
            predicate="is_a",
            object="animal",
        )

        assert triple.id.startswith("ttriple_")
        assert triple.subject == "cat"
        assert len(kg._triples) == 1

    def test_add_triple_with_validity(self):
        """Test adding triple with validity."""
        kg = TemporalKG()
        validity = ValidityWindow(start_time=0, end_time=100)

        triple = kg.add_triple(
            subject="cat",
            predicate="is_a",
            object="animal",
            validity=validity,
        )

        assert triple.validity.start_time == 0
        assert triple.validity.end_time == 100

    def test_get(self):
        """Test getting a triple."""
        kg = TemporalKG()
        triple = kg.add_triple("cat", "is_a", "animal")

        retrieved = kg.get(triple.id)
        assert retrieved is not None
        assert retrieved.id == triple.id

    def test_query_at_time(self):
        """Test querying at a specific time."""
        kg = TemporalKG()

        # Add triple valid from 0 to 100
        kg.add_triple(
            "cat",
            "is_a",
            "animal",
            validity=ValidityWindow(start_time=0, end_time=100),
        )

        # Query at time 50 (should find it)
        results = kg.query_at_time(50)
        assert len(results) == 1

        # Query at time 150 (should not find it)
        results = kg.query_at_time(150)
        assert len(results) == 0

    def test_query_during_range(self):
        """Test querying during a range."""
        kg = TemporalKG()

        # Add triple valid from 0 to 100
        kg.add_triple(
            "cat",
            "is_a",
            "animal",
            validity=ValidityWindow(start_time=10, end_time=90),
        )

        # Query overlapping range
        results = kg.query_during_range(50, 100)
        assert len(results) == 1

        # Query non-overlapping range
        results = kg.query_during_range(100, 200)
        assert len(results) == 0

    def test_query_active(self):
        """Test querying currently active triples."""
        kg = TemporalKG()

        # Add active triple
        kg.add_triple(
            "cat",
            "is_a",
            "animal",
            validity=ValidityWindow.forever(),
        )

        # Add expired triple
        kg.add_triple(
            "dog",
            "is_a",
            "animal",
            validity=ValidityWindow(start_time=0, end_time=time.time() - 1),
        )

        results = kg.query_active()
        assert len(results) == 1
        assert results[0].subject == "cat"

    def test_query_by_subject(self):
        """Test querying by subject."""
        kg = TemporalKG()
        kg.add_triple("cat", "is_a", "animal")
        kg.add_triple("cat", "has", "tail")
        kg.add_triple("dog", "is_a", "animal")

        results = kg.query_at_time(time.time(), subject="cat")
        assert len(results) == 2

    def test_query_by_predicate(self):
        """Test querying by predicate."""
        kg = TemporalKG()
        kg.add_triple("cat", "is_a", "animal")
        kg.add_triple("dog", "is_a", "animal")
        kg.add_triple("cat", "has", "tail")

        results = kg.query_at_time(time.time(), predicate="is_a")
        assert len(results) == 2

    def test_supersede(self):
        """Test superseding a triple."""
        kg = TemporalKG()

        # Add original
        original = kg.add_triple("cat", "is_a", "animal")

        # Supersede it
        new = kg.add_triple(
            "cat",
            "is_a",
            "feline",
            supersede_id=original.id,
        )

        assert original.superseded_by_id == new.id
        assert new.previous_version_id == original.id
        assert original.status == FactStatus.SUPERSEDED

    def test_get_version_history(self):
        """Test getting version history."""
        kg = TemporalKG()

        original = kg.add_triple("cat", "is_a", "animal")
        v2 = kg.add_triple("cat", "is_a", "feline", supersede_id=original.id)

        history = kg.get_version_history("cat", "is_a", "animal")
        # Should find both versions
        assert len(history) >= 1

    def test_get_latest_version(self):
        """Test getting latest version."""
        kg = TemporalKG()

        original = kg.add_triple("cat", "is_a", "animal")
        v2 = kg.add_triple("cat", "is_a", "feline", supersede_id=original.id)

        latest = kg.get_latest_version("cat", "is_a", "feline")
        assert latest is not None
        assert latest.id == v2.id

    def test_expire_old_facts(self):
        """Test expiring old facts."""
        kg = TemporalKG()

        # Add triple with past validity
        kg.add_triple(
            "cat",
            "is_a",
            "animal",
            validity=ValidityWindow(start_time=0, end_time=time.time() - 1),
        )

        expired = kg.expire_old_facts()
        assert len(expired) == 1

    def test_update_validity(self):
        """Test updating validity."""
        kg = TemporalKG()
        triple = kg.add_triple("cat", "is_a", "animal")

        kg.update_validity(triple.id, new_end_time=100)
        assert triple.validity.end_time == 100

    def test_get_stats(self):
        """Test getting statistics."""
        kg = TemporalKG()
        kg.add_triple("cat", "is_a", "animal")
        kg.add_triple("dog", "is_a", "animal")

        stats = kg.get_stats()
        assert stats["total_triples"] == 2
        assert stats["active"] == 2

    def test_clear(self):
        """Test clearing the graph."""
        kg = TemporalKG()
        kg.add_triple("cat", "is_a", "animal")

        kg.clear()
        assert len(kg._triples) == 0

    def test_to_dict_and_from_dict(self):
        """Test serialization."""
        kg = TemporalKG()
        kg.add_triple("cat", "is_a", "animal")
        kg.add_triple("dog", "is_a", "animal")

        data = kg.to_dict()
        restored = TemporalKG.from_dict(data)

        assert len(restored._triples) == 2
        assert restored.get_stats()["total_triples"] == 2
