"""Entity Detection - Named entity recognition and knowledge capture.

Provides entity detection capabilities for capturing knowledge from text:
- Named entity recognition patterns
- Entity linking to knowledge graph
- Knowledge capture hooks
"""

import re
import time
import threading
import logging
from typing import Dict, List, Optional, Any, Set, Callable, Tuple
from dataclasses import dataclass, field
from enum import Enum
from collections import defaultdict

logger = logging.getLogger(__name__)


class EntityType(Enum):
    """Types of detectable entities."""

    PERSON = "person"
    ORGANIZATION = "organization"
    LOCATION = "location"
    DATE = "date"
    TIME = "time"
    URL = "url"
    EMAIL = "email"
    PHONE = "phone"
    MONEY = "money"
    PERCENTAGE = "percentage"
    CODE = "code"
    FILE = "file"
    PROJECT = "project"
    CONCEPT = "concept"
    TECHNOLOGY = "technology"
    UNKNOWN = "unknown"


@dataclass(slots=True)
class DetectedEntity:
    """A detected entity from text."""

    id: str
    text: str
    entity_type: EntityType
    start_pos: int
    end_pos: int
    confidence: float = 1.0
    normalized: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    context: str = ""  # Surrounding text
    linked_to: Optional[str] = None  # Knowledge graph entity ID
    created_at: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "text": self.text,
            "entity_type": self.entity_type.value,
            "start_pos": self.start_pos,
            "end_pos": self.end_pos,
            "confidence": self.confidence,
            "normalized": self.normalized,
            "metadata": self.metadata,
            "context": self.context,
            "linked_to": self.linked_to,
            "created_at": self.created_at,
        }


@dataclass
class EntityDetector:
    """Named entity detection with pattern matching and linking.

    Detects entities in text using regex patterns and rules,
    then optionally links them to a knowledge graph.
    """

    min_confidence: float = 0.5
    context_window: int = 50  # Characters around entity for context

    _lock: threading.RLock = field(default_factory=threading.RLock)
    _entity_counter: int = 0
    _patterns: Dict[EntityType, List[re.Pattern]] = field(default_factory=dict)
    _custom_patterns: Dict[str, re.Pattern] = field(default_factory=dict)
    _entity_hooks: List[Callable[[DetectedEntity], None]] = field(default_factory=list)
    _linker: Optional[Callable[[DetectedEntity], Optional[str]]] = None
    _known_entities: Dict[str, str] = field(default_factory=dict)  # normalized -> entity_id

    def __post_init__(self) -> None:
        """Initialize default patterns."""
        self._init_default_patterns()

    def _init_default_patterns(self) -> None:
        """Initialize default entity patterns."""
        # Person names (capitalized words)
        self._patterns[EntityType.PERSON] = [
            re.compile(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)\b"),
        ]

        # Organizations
        self._patterns[EntityType.ORGANIZATION] = [
            re.compile(
                r"\b([A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+)*\s+(?:Inc|Corp|LLC|Ltd|Company|Corporation|Organization|Foundation|Institute))\b"
            ),
            re.compile(r"\b([A-Z]{2,}[A-Za-z]*)\b"),  # Acronyms
        ]

        # Locations
        self._patterns[EntityType.LOCATION] = [
            re.compile(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*,\s*[A-Z]{2})\b"),  # City, State
            re.compile(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*,\s*[A-Z][a-z]+)\b"),  # City, Country
        ]

        # Dates
        self._patterns[EntityType.DATE] = [
            re.compile(r"\b(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\b"),
            re.compile(r"\b(\d{4}[/-]\d{1,2}[/-]\d{1,2})\b"),
            re.compile(
                r"\b((?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},?\s+\d{4})\b",
                re.IGNORECASE,
            ),
            re.compile(
                r"\b(\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December),?\s+\d{4})\b",
                re.IGNORECASE,
            ),
        ]

        # Times
        self._patterns[EntityType.TIME] = [
            re.compile(r"\b(\d{1,2}:\d{2}(?::\d{2})?(?:\s*[AP]M)?)\b", re.IGNORECASE),
        ]

        # URLs
        self._patterns[EntityType.URL] = [
            re.compile(r"(https?://[^\s<>\"]+)"),
            re.compile(r"(www\.[^\s<>\"]+\.[a-z]{2,})", re.IGNORECASE),
        ]

        # Emails
        self._patterns[EntityType.EMAIL] = [
            re.compile(r"([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})"),
        ]

        # Phone numbers
        self._patterns[EntityType.PHONE] = [
            re.compile(r"(\+?\d{1,3}[-.\s]?\(?\d{2,4}\)?[-.\s]?\d{2,4}[-.\s]?\d{2,4})"),
        ]

        # Money
        self._patterns[EntityType.MONEY] = [
            re.compile(r"(\$[\d,]+(?:\.\d{2})?)"),
            re.compile(
                r"([\d,]+(?:\.\d{2})?\s*(?:USD|EUR|GBP|dollars|euros|pounds))", re.IGNORECASE
            ),
        ]

        # Percentages
        self._patterns[EntityType.PERCENTAGE] = [
            re.compile(r"([\d.]+%)"),
        ]

        # File paths
        self._patterns[EntityType.FILE] = [
            re.compile(r"([a-zA-Z]:\\[^\s<>\"]+)"),
            re.compile(r"(/[a-zA-Z0-9_\-./]+\.[a-zA-Z]{1,4})"),
            re.compile(r"([a-zA-Z0-9_\-]+\.[a-zA-Z]{1,4})"),
        ]

        # Code references
        self._patterns[EntityType.CODE] = [
            re.compile(r"(`[^`]+`)"),
            re.compile(r"(```[a-z]*\n[\s\S]*?```)"),
        ]

        # Technologies (common programming languages and frameworks)
        tech_pattern = r"\b(Python|JavaScript|TypeScript|Java|C\+\+|Rust|Go|Ruby|PHP|Swift|Kotlin|React|Angular|Vue|Django|Flask|FastAPI|Node\.js|Docker|Kubernetes|AWS|Azure|GCP)\b"
        self._patterns[EntityType.TECHNOLOGY] = [
            re.compile(tech_pattern),
        ]

    def add_pattern(self, entity_type: EntityType, pattern: str) -> None:
        """Add a custom pattern for entity type."""
        with self._lock:
            if entity_type not in self._patterns:
                self._patterns[entity_type] = []
            self._patterns[entity_type].append(re.compile(pattern))

    def add_custom_pattern(self, name: str, pattern: str) -> None:
        """Add a named custom pattern."""
        with self._lock:
            self._custom_patterns[name] = re.compile(pattern)

    def add_entity_hook(self, hook: Callable[[DetectedEntity], None]) -> None:
        """Add a hook to be called when entities are detected."""
        with self._lock:
            self._entity_hooks.append(hook)

    def set_linker(self, linker: Callable[[DetectedEntity], Optional[str]]) -> None:
        """Set entity linker function for knowledge graph linking."""
        with self._lock:
            self._linker = linker

    def add_known_entity(
        self, name: str, entity_id: str, aliases: Optional[List[str]] = None
    ) -> None:
        """Add a known entity for linking."""
        with self._lock:
            self._known_entities[name.lower()] = entity_id
            if aliases:
                for alias in aliases:
                    self._known_entities[alias.lower()] = entity_id

    def detect(
        self,
        text: str,
        types: Optional[List[EntityType]] = None,
        min_confidence: Optional[float] = None,
    ) -> List[DetectedEntity]:
        """Detect entities in text."""
        with self._lock:
            entities = []
            min_conf = min_confidence or self.min_confidence
            search_types = types or list(EntityType)

            for entity_type in search_types:
                if entity_type == EntityType.UNKNOWN:
                    continue

                patterns = self._patterns.get(entity_type, [])
                for pattern in patterns:
                    for match in pattern.finditer(text):
                        # Handle patterns with or without capturing groups
                        if len(match.groups()) > 0:
                            matched_text = match.group(1)
                            start = match.start(1)
                            end = match.end(1)
                        else:
                            matched_text = match.group(0)
                            start = match.start()
                            end = match.end()

                        entity = self._create_entity(
                            text=matched_text,
                            entity_type=entity_type,
                            start_pos=start,
                            end_pos=end,
                            full_text=text,
                        )

                        if entity.confidence >= min_conf:
                            # Try linking
                            if self._linker:
                                entity.linked_to = self._linker(entity)
                            elif (
                                entity.normalized
                                and entity.normalized.lower() in self._known_entities
                            ):
                                entity.linked_to = self._known_entities[entity.normalized.lower()]

                            entities.append(entity)

                            # Call hooks
                            for hook in self._entity_hooks:
                                try:
                                    hook(entity)
                                except Exception as e:
                                    logger.warning(f"Entity hook error: {e}")

            # Remove overlapping entities, keeping highest confidence
            entities = self._remove_overlapping(entities)

            return sorted(entities, key=lambda e: e.start_pos)

    def detect_and_extract(
        self,
        text: str,
        types: Optional[List[EntityType]] = None,
    ) -> Tuple[str, List[DetectedEntity]]:
        """Detect entities and return text with entities marked."""
        entities = self.detect(text, types)

        # Build annotated text
        result = []
        last_end = 0
        for entity in entities:
            result.append(text[last_end : entity.start_pos])
            result.append(f"[{entity.entity_type.value}:{entity.text}]")
            last_end = entity.end_pos
        result.append(text[last_end:])

        return "".join(result), entities

    def _create_entity(
        self,
        text: str,
        entity_type: EntityType,
        start_pos: int,
        end_pos: int,
        full_text: str,
    ) -> DetectedEntity:
        """Create a detected entity."""
        with self._lock:
            self._entity_counter += 1
            entity_id = f"entity_{self._entity_counter}"

        # Extract context
        context_start = max(0, start_pos - self.context_window)
        context_end = min(len(full_text), end_pos + self.context_window)
        context = full_text[context_start:context_end]

        # Normalize
        normalized = self._normalize_entity(text, entity_type)

        # Calculate confidence
        confidence = self._calculate_confidence(text, entity_type)

        return DetectedEntity(
            id=entity_id,
            text=text,
            entity_type=entity_type,
            start_pos=start_pos,
            end_pos=end_pos,
            confidence=confidence,
            normalized=normalized,
            context=context,
        )

    def _normalize_entity(self, text: str, entity_type: EntityType) -> str:
        """Normalize entity text."""
        text = text.strip()

        if entity_type == EntityType.DATE:
            # Normalize dates to ISO format
            text = text.replace("/", "-")
        elif entity_type == EntityType.PHONE:
            # Normalize phone numbers
            text = re.sub(r"[^\d+]", "", text)
        elif entity_type == EntityType.EMAIL:
            text = text.lower()
        elif entity_type == EntityType.URL:
            text = text.lower().rstrip("/")

        return text

    def _calculate_confidence(self, text: str, entity_type: EntityType) -> float:
        """Calculate confidence score for detected entity."""
        confidence = 1.0

        # Length heuristics
        if entity_type == EntityType.PERSON and len(text.split()) < 2:
            confidence *= 0.7
        if entity_type == EntityType.ORGANIZATION and len(text) < 3:
            confidence *= 0.5

        # Common false positive patterns
        if entity_type == EntityType.FILE and not "." in text:
            confidence *= 0.3

        return min(1.0, confidence)

    def _remove_overlapping(self, entities: List[DetectedEntity]) -> List[DetectedEntity]:
        """Remove overlapping entities, keeping highest confidence."""
        if not entities:
            return entities

        # Sort by start position
        sorted_entities = sorted(entities, key=lambda e: e.start_pos)
        result = []

        for entity in sorted_entities:
            # Check for overlap with existing results
            overlapping = False
            for existing in result:
                if entity.start_pos < existing.end_pos and entity.end_pos > existing.start_pos:
                    overlapping = True
                    # Keep higher confidence
                    if entity.confidence > existing.confidence:
                        result.remove(existing)
                        result.append(entity)
                    break

            if not overlapping:
                result.append(entity)

        return result

    def get_stats(self) -> Dict[str, Any]:
        """Get detector statistics."""
        with self._lock:
            return {
                "entity_types": len(self._patterns),
                "custom_patterns": len(self._custom_patterns),
                "hooks_registered": len(self._entity_hooks),
                "known_entities": len(self._known_entities),
                "entities_detected": self._entity_counter,
            }

    def clear(self) -> None:
        """Clear detector state."""
        with self._lock:
            self._entity_counter = 0
            self._known_entities.clear()
            self._entity_hooks.clear()
            self._linker = None
            logger.info("Cleared entity detector")
