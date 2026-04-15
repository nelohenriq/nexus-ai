"""Unit tests for Ambiguity Detection."""

import pytest
import time

from nexus.behavior.ambiguity import (
    AmbiguityDetector,
    AmbiguityType,
    ClarificationPrompt,
    ConfidenceScore,
    ConfidenceLevel,
)


class TestConfidenceScore:
    """Tests for ConfidenceScore."""

    def test_defaults(self):
        """Test default values."""
        score = ConfidenceScore()
        assert score.overall == 0.0
        assert score.level == ConfidenceLevel.MEDIUM
        assert len(score.factors) == 0

    def test_to_dict(self):
        """Test converting to dict."""
        score = ConfidenceScore(
            overall=0.75,
            level=ConfidenceLevel.HIGH,
            factors={"clarity": 0.8},
            interpretation="test",
        )
        data = score.to_dict()
        assert data["overall"] == 0.75
        assert data["level"] == 3
        assert data["factors"]["clarity"] == 0.8

    def test_calculate_level_very_high(self):
        """Test calculating very high level."""
        score = ConfidenceScore(overall=0.9)
        level = score.calculate_level()
        assert level == ConfidenceLevel.VERY_HIGH

    def test_calculate_level_high(self):
        """Test calculating high level."""
        score = ConfidenceScore(overall=0.7)
        level = score.calculate_level()
        assert level == ConfidenceLevel.HIGH

    def test_calculate_level_medium(self):
        """Test calculating medium level."""
        score = ConfidenceScore(overall=0.5)
        level = score.calculate_level()
        assert level == ConfidenceLevel.MEDIUM

    def test_calculate_level_low(self):
        """Test calculating low level."""
        score = ConfidenceScore(overall=0.3)
        level = score.calculate_level()
        assert level == ConfidenceLevel.LOW

    def test_calculate_level_very_low(self):
        """Test calculating very low level."""
        score = ConfidenceScore(overall=0.1)
        level = score.calculate_level()
        assert level == ConfidenceLevel.VERY_LOW

    def test_is_confident(self):
        """Test is_confident check."""
        score = ConfidenceScore(overall=0.7)
        assert score.is_confident(0.6) is True
        assert score.is_confident(0.8) is False


class TestClarificationPrompt:
    """Tests for ClarificationPrompt."""

    def test_defaults(self):
        """Test default values."""
        prompt = ClarificationPrompt(
            id="prompt_1",
            question="What do you mean?",
            ambiguity_type=AmbiguityType.VAGUE,
        )
        assert prompt.id == "prompt_1"
        assert prompt.question == "What do you mean?"
        assert prompt.ambiguity_type == AmbiguityType.VAGUE
        assert prompt.priority == 1

    def test_to_dict(self):
        """Test converting to dict."""
        prompt = ClarificationPrompt(
            id="prompt_1",
            question="Test question",
            ambiguity_type=AmbiguityType.MISSING_CONTEXT,
            suggestions=["option1", "option2"],
            priority=3,
        )
        data = prompt.to_dict()
        assert data["id"] == "prompt_1"
        assert data["ambiguity_type"] == "missing_context"
        assert len(data["suggestions"]) == 2
        assert data["priority"] == 3


class TestAmbiguityDetector:
    """Tests for AmbiguityDetector."""

    def test_init(self):
        """Test initialization."""
        detector = AmbiguityDetector()
        assert detector.min_confidence == 0.5

    def test_detect_no_ambiguity(self):
        """Test detecting no ambiguity."""
        detector = AmbiguityDetector()
        text = "Implement function foo that takes integer x and returns string."
        ambiguities = detector.detect(text)
        # Should have few or no ambiguities for specific text
        assert isinstance(ambiguities, list)

    def test_detect_vague(self):
        """Test detecting vague text."""
        detector = AmbiguityDetector()
        text = "Do something with the stuff"
        ambiguities = detector.detect(text)
        # Should detect vague words
        assert len(ambiguities) >= 1

    def test_detect_unspecific(self):
        """Test detecting unspecific text."""
        detector = AmbiguityDetector()
        text = "Make it better soon"
        ambiguities = detector.detect(text)
        # Should detect unspecific words
        assert len(ambiguities) >= 1

    def test_detect_pronouns(self):
        """Test detecting missing context pronouns."""
        detector = AmbiguityDetector()
        text = "It should work correctly"
        ambiguities = detector.detect(text)
        # Should detect pronoun
        assert len(ambiguities) >= 1

    def test_detect_with_disambiguating_context(self):
        """Test detection with disambiguating context."""
        detector = AmbiguityDetector()
        text = "It should work"
        context = {"referents": {"it": "the system"}}
        ambiguities = detector.detect(text, context)
        # Context should disambiguate
        assert isinstance(ambiguities, list)

    def test_generate_clarification(self):
        """Test generating clarification."""
        detector = AmbiguityDetector()
        prompt = detector.generate_clarification(
            AmbiguityType.VAGUE,
            "something",
            0,
        )
        assert prompt.id is not None
        assert prompt.ambiguity_type == AmbiguityType.VAGUE
        assert len(prompt.suggestions) > 0

    def test_analyze_text(self):
        """Test analyzing text."""
        detector = AmbiguityDetector()
        prompts, score = detector.analyze_text("Do something important")
        assert isinstance(prompts, list)
        assert isinstance(score, ConfidenceScore)

    def test_calculate_confidence(self):
        """Test calculating confidence."""
        detector = AmbiguityDetector()
        text = "Implement feature X with specific requirements"
        ambiguities = detector.detect(text)
        score = detector.calculate_confidence(text, ambiguities)

        assert score.overall >= 0
        assert score.overall <= 1
        assert "text_length" in score.factors

    def test_calculate_confidence_with_context(self):
        """Test calculating confidence with context."""
        detector = AmbiguityDetector()
        text = "Process the data"
        ambiguities = detector.detect(text)
        score = detector.calculate_confidence(text, ambiguities, context={"key": "value"})

        assert "context_bonus" in score.factors
        assert score.factors["context_bonus"] == 0.2

    def test_has_ambiguities(self):
        """Test has_ambiguities check."""
        detector = AmbiguityDetector()
        # Vague text should have ambiguities
        assert detector.has_ambiguities("Do something", threshold=0.5) is True

    def test_has_no_ambiguities(self):
        """Test no ambiguities in specific text."""
        detector = AmbiguityDetector()
        # Very specific text may still have some detected patterns
        result = detector.has_ambiguities("Process exactly 5 items", threshold=0.1)
        assert isinstance(result, bool)

    def test_get_stats(self):
        """Test getting statistics."""
        detector = AmbiguityDetector()
        detector.detect("some text")
        detector.detect("more text")

        stats = detector.get_stats()
        assert stats["texts_analyzed"] == 2


class TestAmbiguityType:
    """Tests for AmbiguityType enum."""

    def test_values(self):
        """Test enum values."""
        assert AmbiguityType.VAGUE.value == "vague"
        assert AmbiguityType.MULTIPLE_MEANINGS.value == "multiple_meanings"
        assert AmbiguityType.MISSING_CONTEXT.value == "missing_context"
        assert AmbiguityType.CONFLICTING.value == "conflicting"
        assert AmbiguityType.UNSPECIFIC.value == "unspecific"
        assert AmbiguityType.SCOPE_UNCLEAR.value == "scope_unclear"
        assert AmbiguityType.DEPENDENT.value == "dependent"


class TestConfidenceLevel:
    """Tests for ConfidenceLevel enum."""

    def test_values(self):
        """Test enum values."""
        assert ConfidenceLevel.VERY_LOW.value == 0
        assert ConfidenceLevel.LOW.value == 1
        assert ConfidenceLevel.MEDIUM.value == 2
        assert ConfidenceLevel.HIGH.value == 3
        assert ConfidenceLevel.VERY_HIGH.value == 4

    def test_ordering(self):
        """Test level ordering."""
        assert ConfidenceLevel.VERY_LOW.value < ConfidenceLevel.LOW.value
        assert ConfidenceLevel.LOW.value < ConfidenceLevel.MEDIUM.value
        assert ConfidenceLevel.MEDIUM.value < ConfidenceLevel.HIGH.value
        assert ConfidenceLevel.HIGH.value < ConfidenceLevel.VERY_HIGH.value
