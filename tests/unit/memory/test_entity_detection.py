"""Unit tests for Entity Detection."""

import pytest

from nexus.memory.entity_detection import (
    EntityDetector,
    DetectedEntity,
    EntityType,
)


class TestEntityType:
    """Tests for EntityType enum."""

    def test_entity_types(self):
        """Test entity type values."""
        assert EntityType.PERSON.value == "person"
        assert EntityType.ORGANIZATION.value == "organization"
        assert EntityType.LOCATION.value == "location"
        assert EntityType.URL.value == "url"
        assert EntityType.EMAIL.value == "email"


class TestDetectedEntity:
    """Tests for DetectedEntity dataclass."""

    def test_defaults(self):
        """Test default values."""
        entity = DetectedEntity(
            id="e_1",
            text="John Doe",
            entity_type=EntityType.PERSON,
            start_pos=0,
            end_pos=8,
        )

        assert entity.id == "e_1"
        assert entity.text == "John Doe"
        assert entity.entity_type == EntityType.PERSON
        assert entity.confidence == 1.0
        assert entity.context == ""

    def test_to_dict(self):
        """Test to_dict method."""
        entity = DetectedEntity(
            id="e_1",
            text="John Doe",
            entity_type=EntityType.PERSON,
            start_pos=0,
            end_pos=8,
        )
        data = entity.to_dict()

        assert data["id"] == "e_1"
        assert data["text"] == "John Doe"
        assert data["entity_type"] == "person"


class TestEntityDetector:
    """Tests for EntityDetector."""

    def test_init(self):
        """Test initialization."""
        detector = EntityDetector()

        assert detector.min_confidence == 0.5
        assert detector.context_window == 50
        assert len(detector._patterns) > 0

    def test_detect_person(self):
        """Test detecting person names."""
        detector = EntityDetector()
        text = "John Smith went to the store."

        entities = detector.detect(text)
        person_entities = [e for e in entities if e.entity_type == EntityType.PERSON]

        assert len(person_entities) >= 1
        assert person_entities[0].text == "John Smith"

    def test_detect_email(self):
        """Test detecting emails."""
        detector = EntityDetector()
        text = "Contact us at support@example.com for help."

        entities = detector.detect(text)
        email_entities = [e for e in entities if e.entity_type == EntityType.EMAIL]

        assert len(email_entities) >= 1
        assert "example.com" in email_entities[0].text

    def test_detect_url(self):
        """Test detecting URLs."""
        detector = EntityDetector()
        text = "Visit https://example.com/page for more info."

        entities = detector.detect(text)
        url_entities = [e for e in entities if e.entity_type == EntityType.URL]

        assert len(url_entities) >= 1
        assert "example.com" in url_entities[0].text

    def test_detect_phone(self):
        """Test detecting phone numbers."""
        detector = EntityDetector()
        text = "Call us at +1-555-123-4567 today."

        entities = detector.detect(text)
        phone_entities = [e for e in entities if e.entity_type == EntityType.PHONE]

        assert len(phone_entities) >= 1

    def test_detect_date(self):
        """Test detecting dates."""
        detector = EntityDetector()
        text = "The meeting is on January 15, 2024."

        entities = detector.detect(text)
        date_entities = [e for e in entities if e.entity_type == EntityType.DATE]

        assert len(date_entities) >= 1
        assert "January" in date_entities[0].text

    def test_detect_money(self):
        """Test detecting money amounts."""
        detector = EntityDetector()
        text = "The price is $1,234.56."

        entities = detector.detect(text)
        money_entities = [e for e in entities if e.entity_type == EntityType.MONEY]

        assert len(money_entities) >= 1
        assert "$1,234.56" in money_entities[0].text

    def test_detect_percentage(self):
        """Test detecting percentages."""
        detector = EntityDetector()
        text = "Sales increased by 25%."

        entities = detector.detect(text)
        pct_entities = [e for e in entities if e.entity_type == EntityType.PERCENTAGE]

        assert len(pct_entities) >= 1
        assert pct_entities[0].text == "25%"

    def test_detect_technology(self):
        """Test detecting technologies."""
        detector = EntityDetector()
        text = "We use Python and Docker for development."

        entities = detector.detect(text)
        tech_entities = [e for e in entities if e.entity_type == EntityType.TECHNOLOGY]

        assert len(tech_entities) >= 2

    def test_detect_by_type(self):
        """Test filtering by type."""
        detector = EntityDetector()
        text = "John Smith at john@example.com"

        entities = detector.detect(text, types=[EntityType.EMAIL])
        assert len(entities) >= 1
        assert all(e.entity_type == EntityType.EMAIL for e in entities)

    def test_min_confidence(self):
        """Test minimum confidence filtering."""
        detector = EntityDetector(min_confidence=0.8)
        text = "Testing confidence levels"

        entities = detector.detect(text, min_confidence=1.0)
        # Should filter to high confidence only
        assert all(e.confidence >= 1.0 for e in entities)

    def test_context_extraction(self):
        """Test context extraction."""
        detector = EntityDetector(context_window=20)
        text = "This is a long text with John Smith in the middle of it."

        entities = detector.detect(text)
        if entities:
            assert len(entities[0].context) > 0
            assert "John Smith" in entities[0].context

    def test_add_pattern(self):
        """Test adding custom pattern."""
        detector = EntityDetector()

        # Add custom pattern for version numbers
        detector.add_pattern(EntityType.CODE, r"\bv\d+\.\d+\.\d+\b")

        text = "We released v1.2.3 yesterday."
        entities = detector.detect(text)
        code_entities = [e for e in entities if e.entity_type == EntityType.CODE]

        assert len(code_entities) >= 1

    def test_add_known_entity(self):
        """Test adding known entity for linking."""
        detector = EntityDetector()
        detector.add_known_entity("Python", "lang_python", aliases=["Python3", "Py"])

        text = "I love Python programming."
        entities = detector.detect(text)

        # Find Python entity
        python_entities = [e for e in entities if "python" in e.text.lower()]
        if python_entities:
            assert python_entities[0].linked_to == "lang_python"

    def test_entity_hooks(self):
        """Test entity hooks."""
        detector = EntityDetector()
        hook_called = []

        def my_hook(entity):
            hook_called.append(entity.id)

        detector.add_entity_hook(my_hook)

        text = "John Smith went home."
        detector.detect(text)

        assert len(hook_called) > 0

    def test_set_linker(self):
        """Test custom linker function."""
        detector = EntityDetector()

        def my_linker(entity):
            return f"linked_{entity.text.lower().replace(' ', '_')}"

        detector.set_linker(my_linker)

        text = "John Smith arrived."
        entities = detector.detect(text)

        person_entities = [e for e in entities if e.entity_type == EntityType.PERSON]
        if person_entities:
            assert person_entities[0].linked_to is not None

    def test_detect_and_extract(self):
        """Test detect and extract method."""
        detector = EntityDetector()
        text = "Contact support@example.com for help."

        annotated, entities = detector.detect_and_extract(text)

        assert len(entities) >= 1
        assert "[email:" in annotated or "@example.com" in annotated

    def test_overlapping_removal(self):
        """Test overlapping entity removal."""
        detector = EntityDetector()
        # Text that could match multiple patterns
        text = "John Smith"

        entities = detector.detect(text)
        # Should not have overlapping entities
        for i, e1 in enumerate(entities):
            for e2 in entities[i + 1 :]:
                # Check no overlap
                assert not (e1.start_pos < e2.end_pos and e2.start_pos < e1.end_pos)

    def test_get_stats(self):
        """Test getting statistics."""
        detector = EntityDetector()
        text = "John Smith at john@example.com"
        detector.detect(text)

        stats = detector.get_stats()
        assert stats["entity_types"] > 0
        assert stats["entities_detected"] > 0

    def test_clear(self):
        """Test clearing detector state."""
        detector = EntityDetector()
        detector.add_known_entity("Test", "test_id")

        detector.clear()

        assert len(detector._known_entities) == 0
        assert len(detector._entity_hooks) == 0
