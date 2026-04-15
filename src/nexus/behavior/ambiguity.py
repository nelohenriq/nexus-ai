"""Ambiguity Detection - Detect unclear instructions and generate clarifications.

This module provides:
- Unclear instruction detection
- Clarification prompts
- Confidence scoring
- Multi-interpretation handling
"""

import time
import threading
import logging
import re
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from enum import Enum
from collections import defaultdict

logger = logging.getLogger(__name__)


class AmbiguityType(Enum):
    """Type of ambiguity."""

    VAGUE = "vague"  # Too general/unclear
    MULTIPLE_MEANINGS = "multiple_meanings"  # Could mean different things
    MISSING_CONTEXT = "missing_context"  # Needs more information
    CONFLICTING = "conflicting"  # Contains contradictions
    UNSPECIFIC = "unspecific"  # Lacks specific details
    SCOPE_UNCLEAR = "scope_unclear"  # Boundaries unclear
    DEPENDENT = "dependent"  # Depends on unstated assumptions


class ConfidenceLevel(Enum):
    """Confidence level."""

    VERY_LOW = 0
    LOW = 1
    MEDIUM = 2
    HIGH = 3
    VERY_HIGH = 4


@dataclass(slots=True)
class ConfidenceScore:
    """Confidence score for interpretation."""

    overall: float = 0.0  # 0.0 to 1.0
    level: ConfidenceLevel = ConfidenceLevel.MEDIUM
    factors: Dict[str, float] = field(default_factory=dict)
    interpretation: str = ""
    alternatives: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "overall": self.overall,
            "level": self.level.value,
            "factors": self.factors,
            "interpretation": self.interpretation,
            "alternatives": self.alternatives,
        }

    def calculate_level(self) -> ConfidenceLevel:
        """Calculate confidence level from overall score.

        Returns:
            Confidence level
        """
        if self.overall >= 0.8:
            self.level = ConfidenceLevel.VERY_HIGH
        elif self.overall >= 0.6:
            self.level = ConfidenceLevel.HIGH
        elif self.overall >= 0.4:
            self.level = ConfidenceLevel.MEDIUM
        elif self.overall >= 0.2:
            self.level = ConfidenceLevel.LOW
        else:
            self.level = ConfidenceLevel.VERY_LOW

        return self.level

    def is_confident(self, threshold: float = 0.6) -> bool:
        """Check if confidence meets threshold.

        Args:
            threshold: Minimum confidence threshold

        Returns:
            True if confident
        """
        return self.overall >= threshold


@dataclass(slots=True)
class ClarificationPrompt:
    """A prompt asking for clarification."""

    id: str
    question: str
    ambiguity_type: AmbiguityType
    suggestions: List[str] = field(default_factory=list)
    context_needed: List[str] = field(default_factory=list)
    priority: int = 1  # 1-5, higher = more important
    created_at: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "question": self.question,
            "ambiguity_type": self.ambiguity_type.value,
            "suggestions": self.suggestions,
            "context_needed": self.context_needed,
            "priority": self.priority,
            "created_at": self.created_at,
        }


@dataclass
class AmbiguityDetector:
    """Detector for ambiguous instructions.

    Features:
    - Unclear instruction detection
    - Clarification prompt generation
    - Confidence scoring
    - Multi-interpretation handling
    """

    min_confidence: float = 0.5

    _lock: threading.RLock = field(default_factory=threading.RLock)
    _patterns: Dict[AmbiguityType, List[str]] = field(
        default_factory=lambda: {
            AmbiguityType.VAGUE: [
                r"\bsomething\b",
                r"\bsome\b",
                r"\bstuff\b",
                r"\bthing\b",
                r"\banything\b",
                r"\bwhatever\b",
                r"\betc\b",
            ],
            AmbiguityType.MULTIPLE_MEANINGS: [
                r"\bor\b.*\bor\b",  # Multiple "or" suggests alternatives
                r"\bmay\b",
                r"\bmight\b",
                r"\bcould\b",
                r"\bpossibly\b",
            ],
            AmbiguityType.MISSING_CONTEXT: [
                r"\bit\b",
                r"\bthat\b",
                r"\bthis\b",
                r"\bthere\b",
                r"\bthey\b",
                r"\bthem\b",  # Pronouns without clear referents
            ],
            AmbiguityType.UNSPECIFIC: [
                r"\bquickly\b",
                r"\bslowly\b",
                r"\bsoon\b",
                r"\blater\b",
                r"\bbetter\b",
                r"\bworse\b",
                r"\bmore\b",
                r"\bless\b",
                r"\bimprove\b",
                r"\boptimize\b",
                r"\bclean up\b",
            ],
            AmbiguityType.SCOPE_UNCLEAR: [
                r"\ball\b",
                r"\beverything\b",
                r"\bevery\b",
                r"\bmany\b",
                r"\bsome\b",
                r"\bfew\b",
            ],
            AmbiguityType.DEPENDENT: [
                r"\bif\b",
                r"\bwhen\b",
                r"\bunless\b",
                r"\bassuming\b",
            ],
        }
    )
    _question_templates: Dict[AmbiguityType, List[str]] = field(
        default_factory=lambda: {
            AmbiguityType.VAGUE: [
                "Could you be more specific about what you mean by '{match}'?",
                "What specific {match} are you referring to?",
            ],
            AmbiguityType.MULTIPLE_MEANINGS: [
                "I see multiple possible interpretations. Did you mean {option1} or {option2}?",
                "Could you clarify which option you prefer?",
            ],
            AmbiguityType.MISSING_CONTEXT: [
                "What does '{match}' refer to in this context?",
                "Could you provide more context about '{match}'?",
            ],
            AmbiguityType.UNSPECIFIC: [
                "How would you define '{match}' in measurable terms?",
                "What specific criteria should be used for '{match}'?",
            ],
            AmbiguityType.SCOPE_UNCLEAR: [
                "Could you specify the exact scope of '{match}'?",
                "What should be included/excluded from '{match}'?",
            ],
            AmbiguityType.DEPENDENT: [
                "What assumptions should I make about '{match}'?",
                "What conditions must be met for '{match}'?",
            ],
            AmbiguityType.CONFLICTING: [
                "I notice potentially conflicting requirements. Which takes priority?",
            ],
        }
    )
    _prompt_counter: int = 0
    _stats: Dict[str, int] = field(
        default_factory=lambda: {
            "texts_analyzed": 0,
            "ambiguities_detected": 0,
            "clarifications_generated": 0,
        }
    )

    def detect(
        self,
        text: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> List[Tuple[AmbiguityType, str, int]]:
        """Detect ambiguities in text.

        Args:
            text: Text to analyze
            context: Optional context for disambiguation

        Returns:
            List of (ambiguity_type, matched_text, position) tuples
        """
        ambiguities = []
        text_lower = text.lower()

        with self._lock:
            self._stats["texts_analyzed"] += 1

        for ambiguity_type, patterns in self._patterns.items():
            for pattern in patterns:
                try:
                    for match in re.finditer(pattern, text_lower):
                        matched_text = match.group()
                        position = match.start()

                        # Skip if context disambiguates
                        if context and self._is_disambiguated(matched_text, context):
                            continue

                        ambiguities.append((ambiguity_type, matched_text, position))

                        with self._lock:
                            self._stats["ambiguities_detected"] += 1

                except re.error:
                    continue

        # Sort by position
        ambiguities.sort(key=lambda x: x[2])

        return ambiguities

    def _is_disambiguated(
        self,
        text: str,
        context: Dict[str, Any],
    ) -> bool:
        """Check if context disambiguates text.

        Args:
            text: Text to check
            context: Context dictionary

        Returns:
            True if disambiguated
        """
        # Check if context contains definition or clarification
        definitions = context.get("definitions", {})
        if text in definitions:
            return True

        # Check if context provides referents
        referents = context.get("referents", {})
        if text in referents:
            return True

        return False

    def generate_clarification(
        self,
        ambiguity_type: AmbiguityType,
        matched_text: str,
        position: int,
        context: Optional[Dict[str, Any]] = None,
    ) -> ClarificationPrompt:
        """Generate a clarification prompt.

        Args:
            ambiguity_type: Type of ambiguity
            matched_text: Matched text
            position: Position in text
            context: Optional context

        Returns:
            Clarification prompt
        """
        with self._lock:
            self._prompt_counter += 1
            prompt_id = f"clarification_{self._prompt_counter}"
            self._stats["clarifications_generated"] += 1

        # Get question template
        templates = self._question_templates.get(
            ambiguity_type, ["Could you clarify what you mean?"]
        )

        import random

        template = random.choice(templates)

        # Format question
        try:
            question = template.format(match=matched_text)
        except KeyError:
            question = template

        # Generate suggestions based on type
        suggestions = self._generate_suggestions(ambiguity_type, matched_text, context)

        return ClarificationPrompt(
            id=prompt_id,
            question=question,
            ambiguity_type=ambiguity_type,
            suggestions=suggestions,
            priority=self._calculate_priority(ambiguity_type, position),
        )

    def _generate_suggestions(
        self,
        ambiguity_type: AmbiguityType,
        matched_text: str,
        context: Optional[Dict[str, Any]],
    ) -> List[str]:
        """Generate clarification suggestions.

        Args:
            ambiguity_type: Type of ambiguity
            matched_text: Matched text
            context: Optional context

        Returns:
            List of suggestions
        """
        suggestions = []

        if ambiguity_type == AmbiguityType.VAGUE:
            suggestions = [
                f"Provide specific examples of '{matched_text}'",
                f"Define what '{matched_text}' means in this context",
                f"List the key attributes of '{matched_text}'",
            ]

        elif ambiguity_type == AmbiguityType.UNSPECIFIC:
            suggestions = [
                f"Specify measurable criteria for '{matched_text}'",
                f"Define success metrics for '{matched_text}'",
                f"Provide concrete thresholds for '{matched_text}'",
            ]

        elif ambiguity_type == AmbiguityType.SCOPE_UNCLEAR:
            suggestions = [
                f"List items included in '{matched_text}'",
                f"List items excluded from '{matched_text}'",
                f"Define boundaries for '{matched_text}'",
            ]

        elif ambiguity_type == AmbiguityType.MISSING_CONTEXT:
            suggestions = [
                f"Explain the context for '{matched_text}'",
                f"Provide background information",
                f"Specify relevant details",
            ]

        return suggestions[:3]  # Limit to 3 suggestions

    def _calculate_priority(
        self,
        ambiguity_type: AmbiguityType,
        position: int,
    ) -> int:
        """Calculate priority of clarification.

        Args:
            ambiguity_type: Type of ambiguity
            position: Position in text

        Returns:
            Priority (1-5)
        """
        # Base priority by type
        priority_by_type = {
            AmbiguityType.CONFLICTING: 5,
            AmbiguityType.MULTIPLE_MEANINGS: 4,
            AmbiguityType.MISSING_CONTEXT: 3,
            AmbiguityType.VAGUE: 3,
            AmbiguityType.SCOPE_UNCLEAR: 2,
            AmbiguityType.UNSPECIFIC: 2,
            AmbiguityType.DEPENDENT: 2,
        }

        return priority_by_type.get(ambiguity_type, 2)

    def analyze_text(
        self,
        text: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> Tuple[List[ClarificationPrompt], ConfidenceScore]:
        """Analyze text for ambiguities and generate clarifications.

        Args:
            text: Text to analyze
            context: Optional context

        Returns:
            Tuple of (clarification prompts, confidence score)
        """
        ambiguities = self.detect(text, context)
        prompts = []

        for ambiguity_type, matched_text, position in ambiguities:
            prompt = self.generate_clarification(
                ambiguity_type,
                matched_text,
                position,
                context,
            )
            prompts.append(prompt)

        # Calculate confidence score
        score = self.calculate_confidence(text, ambiguities, context)

        return prompts, score

    def calculate_confidence(
        self,
        text: str,
        ambiguities: List[Tuple[AmbiguityType, str, int]],
        context: Optional[Dict[str, Any]] = None,
    ) -> ConfidenceScore:
        """Calculate confidence score for interpretation.

        Args:
            text: Text being interpreted
            ambiguities: Detected ambiguities
            context: Optional context

        Returns:
            Confidence score
        """
        score = ConfidenceScore()

        # Base factors
        text_length = len(text.split())
        ambiguity_count = len(ambiguities)
        context_provided = context is not None

        # Calculate factor scores
        score.factors["text_length"] = min(1.0, text_length / 50)
        score.factors["ambiguity_penalty"] = max(0, 1.0 - ambiguity_count * 0.15)
        score.factors["context_bonus"] = 0.2 if context_provided else 0.0

        # Check for specific words that increase confidence
        specific_indicators = ["specifically", "exactly", "precisely", "for example"]
        has_specifics = any(ind in text.lower() for ind in specific_indicators)
        score.factors["specificity"] = 0.2 if has_specifics else 0.0

        # Calculate overall score
        factor_values = list(score.factors.values())
        if factor_values:
            score.overall = sum(factor_values) / len(factor_values)
        else:
            score.overall = 0.5

        score.calculate_level()

        return score

    def has_ambiguities(
        self,
        text: str,
        threshold: float = 0.5,
    ) -> bool:
        """Check if text has ambiguities below confidence threshold.

        Args:
            text: Text to check
            threshold: Confidence threshold

        Returns:
            True if ambiguities detected
        """
        ambiguities = self.detect(text)
        if not ambiguities:
            return False

        score = self.calculate_confidence(text, ambiguities)
        return score.overall < threshold

    def get_stats(self) -> Dict[str, Any]:
        """Get detector statistics.

        Returns:
            Statistics dictionary
        """
        with self._lock:
            return dict(self._stats)
