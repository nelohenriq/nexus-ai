"""Temporal Knowledge Graph - Knowledge graph with validity windows.

Extends the base KnowledgeGraph with temporal reasoning capabilities:
- Validity windows for facts (start_time, end_time)
- Temporal queries (at_time, during_range)
- Automatic expiration of outdated facts
- Version history for facts
"""

import time
import threading
import logging
from typing import Dict, List, Optional, Any, Set, Tuple
from dataclasses import dataclass, field
from enum import Enum
from collections import defaultdict

logger = logging.getLogger(__name__)


class FactStatus(Enum):
    """Status of a temporal fact."""

    ACTIVE = "active"  # Currently valid
    EXPIRED = "expired"  # No longer valid
    PENDING = "pending"  # Not yet valid
    SUPERSEDED = "superseded"  # Replaced by newer version


@dataclass(slots=True)
class ValidityWindow:
    """Time window during which a fact is valid."""

    start_time: float  # Unix timestamp, 0 = beginning of time
    end_time: float  # Unix timestamp, float('inf') = no end
    confidence: float = 1.0

    def is_active_at(self, timestamp: float) -> bool:
        """Check if window is active at given timestamp."""
        return self.start_time <= timestamp < self.end_time

    def overlaps(self, other: "ValidityWindow") -> bool:
        """Check if this window overlaps with another."""
        return self.start_time < other.end_time and other.start_time < self.end_time

    def contains(self, other: "ValidityWindow") -> bool:
        """Check if this window fully contains another."""
        return self.start_time <= other.start_time and self.end_time >= other.end_time

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "start_time": self.start_time,
            "end_time": self.end_time,
            "confidence": self.confidence,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ValidityWindow":
        """Create from dictionary."""
        return cls(
            start_time=data["start_time"],
            end_time=data["end_time"],
            confidence=data.get("confidence", 1.0),
        )

    @classmethod
    def forever(cls) -> "ValidityWindow":
        """Create a window that is always valid."""
        return cls(start_time=0, end_time=float("inf"))

    @classmethod
    def now_until(cls, end_time: float) -> "ValidityWindow":
        """Create a window from now until a specific time."""
        return cls(start_time=time.time(), end_time=end_time)


@dataclass(slots=True)
class TemporalTriple:
    """A knowledge graph triple with temporal validity."""

    id: str
    subject: str
    predicate: str
    object: str
    validity: ValidityWindow
    source: str = "unknown"
    metadata: Dict[str, Any] = field(default_factory=dict)
    version: int = 1
    previous_version_id: Optional[str] = None
    superseded_by_id: Optional[str] = None
    created_at: float = field(default_factory=time.time)

    @property
    def status(self) -> FactStatus:
        """Get current status of the fact."""
        now = time.time()
        if self.superseded_by_id:
            return FactStatus.SUPERSEDED
        if not self.validity.is_active_at(now):
            if self.validity.end_time <= now:
                return FactStatus.EXPIRED
            if self.validity.start_time > now:
                return FactStatus.PENDING
        return FactStatus.ACTIVE

    def is_active_at(self, timestamp: float) -> bool:
        """Check if fact is active at given timestamp."""
        return self.validity.is_active_at(timestamp) and not self.superseded_by_id

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "subject": self.subject,
            "predicate": self.predicate,
            "object": self.object,
            "validity": self.validity.to_dict(),
            "source": self.source,
            "metadata": self.metadata,
            "version": self.version,
            "previous_version_id": self.previous_version_id,
            "superseded_by_id": self.superseded_by_id,
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "TemporalTriple":
        """Create from dictionary."""
        return cls(
            id=data["id"],
            subject=data["subject"],
            predicate=data["predicate"],
            object=data["object"],
            validity=ValidityWindow.from_dict(data["validity"]),
            source=data.get("source", "unknown"),
            metadata=data.get("metadata", {}),
            version=data.get("version", 1),
            previous_version_id=data.get("previous_version_id"),
            superseded_by_id=data.get("superseded_by_id"),
            created_at=data.get("created_at", time.time()),
        )


@dataclass
class TemporalKG:
    """Temporal Knowledge Graph with validity windows.

    Extends the base knowledge graph with temporal reasoning:
    - Facts have validity windows
    - Automatic expiration handling
    - Version tracking for facts
    - Temporal queries
    """

    _lock: threading.RLock = field(default_factory=threading.RLock)
    _triples: Dict[str, TemporalTriple] = field(default_factory=dict)
    _outgoing: Dict[str, List[str]] = field(default_factory=lambda: defaultdict(list))
    _incoming: Dict[str, List[str]] = field(default_factory=lambda: defaultdict(list))
    _predicate_index: Dict[str, List[str]] = field(default_factory=lambda: defaultdict(list))
    _triple_counter: int = 0
    _version_index: Dict[str, List[str]] = field(default_factory=lambda: defaultdict(list))

    def add_triple(
        self,
        subject: str,
        predicate: str,
        object: str,
        validity: Optional[ValidityWindow] = None,
        source: str = "unknown",
        metadata: Optional[Dict[str, Any]] = None,
        supersede_id: Optional[str] = None,
    ) -> TemporalTriple:
        """Add a temporal triple to the graph."""
        with self._lock:
            self._triple_counter += 1
            triple_id = f"ttriple_{self._triple_counter}"

            if validity is None:
                validity = ValidityWindow.forever()

            # Handle superseding
            previous_version_id = None
            if supersede_id and supersede_id in self._triples:
                old_triple = self._triples[supersede_id]
                old_triple.superseded_by_id = triple_id
                previous_version_id = supersede_id

            triple = TemporalTriple(
                id=triple_id,
                subject=subject,
                predicate=predicate,
                object=object,
                validity=validity,
                source=source,
                metadata=metadata or {},
                previous_version_id=previous_version_id,
            )

            self._triples[triple_id] = triple
            self._outgoing[subject].append(triple_id)
            self._incoming[object].append(triple_id)
            self._predicate_index[predicate].append(triple_id)

            # Track versions
            version_key = f"{subject}_{predicate}_{object}"
            self._version_index[version_key].append(triple_id)

            logger.debug(f"Added temporal triple: {subject} {predicate} {object}")
            return triple

    def get(self, triple_id: str) -> Optional[TemporalTriple]:
        """Get a triple by ID."""
        return self._triples.get(triple_id)

    def query_at_time(
        self,
        timestamp: float,
        subject: Optional[str] = None,
        predicate: Optional[str] = None,
        object: Optional[str] = None,
        include_expired: bool = False,
    ) -> List[TemporalTriple]:
        """Query triples active at a specific time."""
        with self._lock:
            candidates = self._get_candidates(subject, predicate, object)
            results = []

            for triple_id in candidates:
                triple = self._triples.get(triple_id)
                if not triple:
                    continue

                if not include_expired and not triple.is_active_at(timestamp):
                    continue

                results.append(triple)

            return results

    def query_during_range(
        self,
        start_time: float,
        end_time: float,
        subject: Optional[str] = None,
        predicate: Optional[str] = None,
        object: Optional[str] = None,
    ) -> List[TemporalTriple]:
        """Query triples active during a time range."""
        with self._lock:
            candidates = self._get_candidates(subject, predicate, object)
            results = []
            query_window = ValidityWindow(start_time=start_time, end_time=end_time)

            for triple_id in candidates:
                triple = self._triples.get(triple_id)
                if not triple:
                    continue

                if triple.validity.overlaps(query_window) and not triple.superseded_by_id:
                    results.append(triple)

            return results

    def query_active(
        self,
        subject: Optional[str] = None,
        predicate: Optional[str] = None,
        object: Optional[str] = None,
    ) -> List[TemporalTriple]:
        """Query currently active triples."""
        return self.query_at_time(time.time(), subject, predicate, object)

    def get_version_history(
        self, subject: str, predicate: str, object: str
    ) -> List[TemporalTriple]:
        """Get all versions of a triple."""
        with self._lock:
            version_key = f"{subject}_{predicate}_{object}"
            triple_ids = self._version_index.get(version_key, [])
            return [self._triples[tid] for tid in triple_ids if tid in self._triples]

    def get_latest_version(
        self, subject: str, predicate: str, object: str
    ) -> Optional[TemporalTriple]:
        """Get the latest version of a triple."""
        versions = self.get_version_history(subject, predicate, object)
        if not versions:
            return None
        return max(versions, key=lambda t: t.version)

    def expire_old_facts(self, max_age: Optional[float] = None) -> List[TemporalTriple]:
        """Mark facts as expired based on age or validity."""
        with self._lock:
            now = time.time()
            expired = []

            for triple in list(self._triples.values()):
                if triple.superseded_by_id:
                    continue

                if max_age is not None:
                    # Expire based on creation time
                    if now - triple.created_at > max_age:
                        triple.validity.end_time = now
                        expired.append(triple)
                elif triple.validity.end_time <= now and triple.validity.end_time != float("inf"):
                    # Already expired by validity window
                    expired.append(triple)

            if expired:
                logger.debug(f"Expired {len(expired)} facts")

            return expired

    def update_validity(
        self,
        triple_id: str,
        new_end_time: Optional[float] = None,
        new_start_time: Optional[float] = None,
    ) -> Optional[TemporalTriple]:
        """Update the validity window of a triple."""
        with self._lock:
            triple = self._triples.get(triple_id)
            if not triple:
                return None

            if new_start_time is not None:
                triple.validity.start_time = new_start_time
            if new_end_time is not None:
                triple.validity.end_time = new_end_time

            return triple

    def _get_candidates(
        self,
        subject: Optional[str],
        predicate: Optional[str],
        object: Optional[str],
    ) -> List[str]:
        """Get candidate triple IDs for a query."""
        if subject:
            candidates = set(self._outgoing.get(subject, []))
            if predicate:
                candidates &= set(
                    tid
                    for tid in candidates
                    if self._triples.get(tid) and self._triples[tid].predicate == predicate
                )
            if object:
                candidates &= set(
                    tid
                    for tid in candidates
                    if self._triples.get(tid) and self._triples[tid].object == object
                )
        elif object:
            candidates = set(self._incoming.get(object, []))
            if predicate:
                candidates &= set(
                    tid
                    for tid in candidates
                    if self._triples.get(tid) and self._triples[tid].predicate == predicate
                )
        elif predicate:
            candidates = set(self._predicate_index.get(predicate, []))
        else:
            candidates = set(self._triples.keys())

        return list(candidates)

    def get_stats(self) -> Dict[str, Any]:
        """Get graph statistics."""
        with self._lock:
            now = time.time()
            active_count = sum(1 for t in self._triples.values() if t.is_active_at(now))
            expired_count = sum(1 for t in self._triples.values() if t.status == FactStatus.EXPIRED)
            pending_count = sum(1 for t in self._triples.values() if t.status == FactStatus.PENDING)
            superseded_count = sum(
                1 for t in self._triples.values() if t.status == FactStatus.SUPERSEDED
            )

            return {
                "total_triples": len(self._triples),
                "active": active_count,
                "expired": expired_count,
                "pending": pending_count,
                "superseded": superseded_count,
                "unique_subjects": len(self._outgoing),
                "unique_objects": len(self._incoming),
                "unique_predicates": len(self._predicate_index),
            }

    def clear(self) -> None:
        """Clear all triples."""
        with self._lock:
            self._triples.clear()
            self._outgoing.clear()
            self._incoming.clear()
            self._predicate_index.clear()
            self._version_index.clear()
            logger.info("Cleared temporal knowledge graph")

    def to_dict(self) -> Dict[str, Any]:
        """Export to dictionary."""
        with self._lock:
            return {
                "triples": {k: v.to_dict() for k, v in self._triples.items()},
                "stats": self.get_stats(),
            }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "TemporalKG":
        """Create from dictionary."""
        kg = cls()
        for triple_data in data.get("triples", {}).values():
            triple = TemporalTriple.from_dict(triple_data)
            kg._triples[triple.id] = triple
            kg._outgoing[triple.subject].append(triple.id)
            kg._incoming[triple.object].append(triple.id)
            kg._predicate_index[triple.predicate].append(triple.id)

            version_key = f"{triple.subject}_{triple.predicate}_{triple.object}"
            kg._version_index[version_key].append(triple.id)

            # Update counter to avoid ID collisions
            if triple.id.startswith("ttriple_"):
                try:
                    num = int(triple.id.split("_")[1])
                    kg._triple_counter = max(kg._triple_counter, num)
                except (ValueError, IndexError):
                    pass

        return kg
