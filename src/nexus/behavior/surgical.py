"""Surgical Changes - Minimal diff detection and targeted modifications.

This module provides:
- Minimal diff detection
- Targeted modifications
- Change impact analysis
- Rollback support
"""

import time
import threading
import logging
import difflib
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from enum import Enum
from collections import defaultdict

logger = logging.getLogger(__name__)


class ChangeType(Enum):
    """Type of change."""

    ADD = "add"
    DELETE = "delete"
    MODIFY = "modify"
    MOVE = "move"
    RENAME = "rename"


class ImpactLevel(Enum):
    """Impact level of a change."""

    NONE = 0
    LOW = 1
    MEDIUM = 2
    HIGH = 3
    CRITICAL = 4


@dataclass(slots=True)
class DiffHunk:
    """A hunk of diff."""

    old_start: int
    old_lines: int
    new_start: int
    new_lines: int
    old_content: List[str] = field(default_factory=list)
    new_content: List[str] = field(default_factory=list)
    change_type: ChangeType = ChangeType.MODIFY

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "old_start": self.old_start,
            "old_lines": self.old_lines,
            "new_start": self.new_start,
            "new_lines": self.new_lines,
            "change_type": self.change_type.value,
        }

    @property
    def lines_changed(self) -> int:
        """Get number of lines changed."""
        return max(self.old_lines, self.new_lines)


@dataclass(slots=True)
class ChangeImpact:
    """Impact analysis of a change."""

    level: ImpactLevel = ImpactLevel.NONE
    affected_files: List[str] = field(default_factory=list)
    affected_functions: List[str] = field(default_factory=list)
    affected_classes: List[str] = field(default_factory=list)
    breaking_changes: bool = False
    api_changes: bool = False
    test_coverage_impact: float = 0.0
    risk_score: float = 0.0
    details: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "level": self.level.value,
            "affected_files": self.affected_files,
            "affected_functions": self.affected_functions,
            "affected_classes": self.affected_classes,
            "breaking_changes": self.breaking_changes,
            "api_changes": self.api_changes,
            "test_coverage_impact": self.test_coverage_impact,
            "risk_score": self.risk_score,
            "details": self.details,
        }


@dataclass
class DiffDetector:
    """Detector for minimal diffs between content.

    Features:
    - Minimal diff detection
    - Line-by-line comparison
    - Unified diff generation
    """

    context_lines: int = 3

    _lock: threading.RLock = field(default_factory=threading.RLock)
    _stats: Dict[str, int] = field(
        default_factory=lambda: {
            "diffs_computed": 0,
            "total_hunks": 0,
            "total_lines_changed": 0,
        }
    )

    def compute_diff(
        self,
        old_content: str,
        new_content: str,
    ) -> List[DiffHunk]:
        """Compute diff between two strings.

        Args:
            old_content: Original content
            new_content: New content

        Returns:
            List of diff hunks
        """
        old_lines = old_content.splitlines(keepends=True)
        new_lines = new_content.splitlines(keepends=True)

        hunks = []
        matcher = difflib.SequenceMatcher(None, old_lines, new_lines)

        with self._lock:
            self._stats["diffs_computed"] += 1

        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == "equal":
                continue

            # Determine change type
            if tag == "replace":
                change_type = ChangeType.MODIFY
            elif tag == "delete":
                change_type = ChangeType.DELETE
            elif tag == "insert":
                change_type = ChangeType.ADD
            else:
                change_type = ChangeType.MODIFY

            hunk = DiffHunk(
                old_start=i1 + 1,  # 1-indexed
                old_lines=i2 - i1,
                new_start=j1 + 1,
                new_lines=j2 - j1,
                old_content=old_lines[i1:i2],
                new_content=new_lines[j1:j2],
                change_type=change_type,
            )
            hunks.append(hunk)

            with self._lock:
                self._stats["total_hunks"] += 1
                self._stats["total_lines_changed"] += hunk.lines_changed

        return hunks

    def compute_file_diff(
        self,
        old_path: str,
        new_path: str,
    ) -> List[DiffHunk]:
        """Compute diff between two files.

        Args:
            old_path: Path to original file
            new_path: Path to new file

        Returns:
            List of diff hunks
        """
        try:
            with open(old_path, "r") as f:
                old_content = f.read()
            with open(new_path, "r") as f:
                new_content = f.read()
        except Exception as e:
            logger.error(f"Failed to read files: {e}")
            return []

        return self.compute_diff(old_content, new_content)

    def generate_unified_diff(
        self,
        old_content: str,
        new_content: str,
        old_name: str = "a/file",
        new_name: str = "b/file",
    ) -> str:
        """Generate unified diff string.

        Args:
            old_content: Original content
            new_content: New content
            old_name: Original file name
            new_name: New file name

        Returns:
            Unified diff string
        """
        old_lines = old_content.splitlines(keepends=True)
        new_lines = new_content.splitlines(keepends=True)

        diff = difflib.unified_diff(
            old_lines,
            new_lines,
            fromfile=old_name,
            tofile=new_name,
            lineterm="",
        )

        return "".join(diff)

    def get_stats(self) -> Dict[str, Any]:
        """Get detector statistics.

        Returns:
            Statistics dictionary
        """
        with self._lock:
            return dict(self._stats)


@dataclass(slots=True)
class RollbackPoint:
    """A point to rollback to."""

    id: str
    content: str
    description: str = ""
    created_at: float = field(default_factory=time.time)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "description": self.description,
            "created_at": self.created_at,
            "metadata": self.metadata,
        }


@dataclass
class RollbackManager:
    """Manager for rollback operations.

    Features:
    - Create rollback points
    - Restore from rollback points
    - Track rollback history
    """

    max_points: int = 100

    _lock: threading.RLock = field(default_factory=threading.RLock)
    _points: Dict[str, List[RollbackPoint]] = field(default_factory=lambda: defaultdict(list))
    _point_counter: int = 0
    _rollback_history: List[Dict[str, Any]] = field(default_factory=list)

    def create_point(
        self,
        file_id: str,
        content: str,
        description: str = "",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> RollbackPoint:
        """Create a rollback point.

        Args:
            file_id: File identifier
            content: Content to save
            description: Point description
            metadata: Optional metadata

        Returns:
            Created rollback point
        """
        with self._lock:
            self._point_counter += 1
            point_id = f"point_{self._point_counter}"

            point = RollbackPoint(
                id=point_id,
                content=content,
                description=description,
                metadata=metadata or {},
            )

            points = self._points[file_id]

            # Limit number of points per file
            if len(points) >= self.max_points:
                points.pop(0)

            points.append(point)

            logger.debug(f"Created rollback point {point_id} for {file_id}")
            return point

    def rollback(
        self,
        file_id: str,
        point_id: Optional[str] = None,
    ) -> Optional[str]:
        """Rollback to a previous point.

        Args:
            file_id: File identifier
            point_id: Optional specific point (defaults to last)

        Returns:
            Restored content or None
        """
        with self._lock:
            points = self._points.get(file_id, [])
            if not points:
                return None

            # Find the point
            if point_id:
                point = next((p for p in points if p.id == point_id), None)
                if not point:
                    return None
            else:
                point = points[-1]

            # Record rollback
            self._rollback_history.append(
                {
                    "file_id": file_id,
                    "point_id": point.id,
                    "timestamp": time.time(),
                }
            )

            return point.content

    def get_points(self, file_id: str) -> List[RollbackPoint]:
        """Get all rollback points for a file.

        Args:
            file_id: File identifier

        Returns:
            List of rollback points
        """
        with self._lock:
            return list(self._points.get(file_id, []))

    def delete_point(self, file_id: str, point_id: str) -> bool:
        """Delete a rollback point.

        Args:
            file_id: File identifier
            point_id: Point identifier

        Returns:
            True if point was deleted
        """
        with self._lock:
            points = self._points.get(file_id, [])
            for i, point in enumerate(points):
                if point.id == point_id:
                    points.pop(i)
                    return True
            return False

    def clear_points(self, file_id: str) -> int:
        """Clear all rollback points for a file.

        Args:
            file_id: File identifier

        Returns:
            Number of points cleared
        """
        with self._lock:
            if file_id in self._points:
                count = len(self._points[file_id])
                del self._points[file_id]
                return count
            return 0

    def get_rollback_history(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get rollback history.

        Args:
            limit: Maximum number of entries

        Returns:
            List of history entries
        """
        with self._lock:
            return self._rollback_history[-limit:]

    def get_stats(self) -> Dict[str, Any]:
        """Get manager statistics.

        Returns:
            Statistics dictionary
        """
        with self._lock:
            total_points = sum(len(points) for points in self._points.values())
            return {
                "total_points": total_points,
                "files_tracked": len(self._points),
                "total_rollbacks": len(self._rollback_history),
            }


@dataclass
class SurgicalChange:
    """Represents a surgical (minimal) change.

    Features:
    - Minimal diff detection
    - Targeted modifications
    - Change impact analysis
    - Rollback support
    """

    file_id: str
    change_type: ChangeType = ChangeType.MODIFY
    hunks: List[DiffHunk] = field(default_factory=list)
    impact: ChangeImpact = field(default_factory=ChangeImpact)
    rollback_point_id: Optional[str] = None
    created_at: float = field(default_factory=time.time)
    metadata: Dict[str, Any] = field(default_factory=dict)

    _lock: threading.RLock = field(default_factory=threading.RLock, repr=False)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "file_id": self.file_id,
            "change_type": self.change_type.value,
            "hunks": [h.to_dict() for h in self.hunks],
            "impact": self.impact.to_dict(),
            "rollback_point_id": self.rollback_point_id,
            "created_at": self.created_at,
            "metadata": self.metadata,
        }

    @classmethod
    def create(
        cls,
        file_id: str,
        old_content: str,
        new_content: str,
        detector: Optional[DiffDetector] = None,
    ) -> "SurgicalChange":
        """Create a surgical change from content diff.

        Args:
            file_id: File identifier
            old_content: Original content
            new_content: New content
            detector: Optional diff detector

        Returns:
            Created surgical change
        """
        detector = detector or DiffDetector()
        hunks = detector.compute_diff(old_content, new_content)

        # Determine overall change type
        if not hunks:
            change_type = ChangeType.MODIFY
        elif all(h.change_type == ChangeType.ADD for h in hunks):
            change_type = ChangeType.ADD
        elif all(h.change_type == ChangeType.DELETE for h in hunks):
            change_type = ChangeType.DELETE
        else:
            change_type = ChangeType.MODIFY

        return cls(
            file_id=file_id,
            change_type=change_type,
            hunks=hunks,
        )

    def analyze_impact(
        self,
        file_content: str,
        analyze_imports: bool = True,
        analyze_functions: bool = True,
    ) -> ChangeImpact:
        """Analyze the impact of this change.

        Args:
            file_content: Current file content
            analyze_imports: Whether to analyze imports
            analyze_functions: Whether to analyze functions

        Returns:
            Change impact analysis
        """
        impact = ChangeImpact()

        # Calculate risk based on lines changed
        total_lines = sum(h.lines_changed for h in self.hunks)

        if total_lines == 0:
            impact.level = ImpactLevel.NONE
            impact.risk_score = 0.0
        elif total_lines <= 5:
            impact.level = ImpactLevel.LOW
            impact.risk_score = 0.2
        elif total_lines <= 20:
            impact.level = ImpactLevel.MEDIUM
            impact.risk_score = 0.5
        elif total_lines <= 100:
            impact.level = ImpactLevel.HIGH
            impact.risk_score = 0.7
        else:
            impact.level = ImpactLevel.CRITICAL
            impact.risk_score = 0.9

        # Analyze imports if requested
        if analyze_imports:
            import_lines = [
                line
                for line in file_content.split("\n")
                if line.strip().startswith(("import ", "from "))
            ]
            for hunk in self.hunks:
                for line in hunk.old_content:
                    if any(imp in line for imp in ["import ", "from "]):
                        impact.api_changes = True
                        if impact.level.value < ImpactLevel.HIGH.value:
                            impact.level = ImpactLevel.HIGH

        # Check for breaking changes
        breaking_keywords = ["def ", "class ", "async def ", "function "]
        for hunk in self.hunks:
            for line in hunk.old_content:
                if any(kw in line for kw in breaking_keywords):
                    impact.breaking_changes = True
                    impact.level = ImpactLevel.CRITICAL
                    break

        impact.details = f"Total lines changed: {total_lines}"
        self.impact = impact

        return impact

    def is_safe(self) -> bool:
        """Check if change is safe to apply.

        Returns:
            True if change is safe
        """
        return self.impact.level in [ImpactLevel.NONE, ImpactLevel.LOW]

    def requires_review(self) -> bool:
        """Check if change requires review.

        Returns:
            True if review required
        """
        return self.impact.level.value >= ImpactLevel.MEDIUM.value

    def get_lines_changed(self) -> int:
        """Get total lines changed.

        Returns:
            Number of lines changed
        """
        return sum(h.lines_changed for h in self.hunks)

    def get_summary(self) -> str:
        """Get change summary.

        Returns:
            Summary string
        """
        lines = self.get_lines_changed()
        hunks = len(self.hunks)
        return f"{self.change_type.value}: {hunks} hunks, {lines} lines ({self.impact.level.value})"
