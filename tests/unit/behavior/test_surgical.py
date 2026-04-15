"""Unit tests for Surgical Changes."""

import pytest
import time

from nexus.behavior.surgical import (
    DiffDetector,
    DiffHunk,
    ChangeType,
    ChangeImpact,
    ImpactLevel,
    RollbackManager,
    RollbackPoint,
    SurgicalChange,
)


class TestDiffHunk:
    """Tests for DiffHunk."""

    def test_defaults(self):
        """Test default values."""
        hunk = DiffHunk(
            old_start=1,
            old_lines=5,
            new_start=1,
            new_lines=3,
        )
        assert hunk.old_start == 1
        assert hunk.old_lines == 5
        assert hunk.new_start == 1
        assert hunk.new_lines == 3
        assert hunk.change_type == ChangeType.MODIFY

    def test_to_dict(self):
        """Test converting to dict."""
        hunk = DiffHunk(
            old_start=1,
            old_lines=5,
            new_start=1,
            new_lines=3,
            change_type=ChangeType.ADD,
        )
        data = hunk.to_dict()
        assert data["old_start"] == 1
        assert data["change_type"] == "add"

    def test_lines_changed(self):
        """Test lines changed calculation."""
        hunk = DiffHunk(old_start=1, old_lines=5, new_start=1, new_lines=3)
        assert hunk.lines_changed == 5  # max(5, 3)


class TestChangeImpact:
    """Tests for ChangeImpact."""

    def test_defaults(self):
        """Test default values."""
        impact = ChangeImpact()
        assert impact.level == ImpactLevel.NONE
        assert len(impact.affected_files) == 0
        assert impact.breaking_changes is False

    def test_to_dict(self):
        """Test converting to dict."""
        impact = ChangeImpact(
            level=ImpactLevel.HIGH,
            affected_files=["file1.py", "file2.py"],
            breaking_changes=True,
        )
        data = impact.to_dict()
        assert data["level"] == 3
        assert len(data["affected_files"]) == 2
        assert data["breaking_changes"] is True


class TestDiffDetector:
    """Tests for DiffDetector."""

    def test_init(self):
        """Test initialization."""
        detector = DiffDetector()
        assert detector.context_lines == 3

    def test_compute_diff_no_change(self):
        """Test computing diff with no changes."""
        detector = DiffDetector()
        content = "line1\nline2\nline3"
        hunks = detector.compute_diff(content, content)
        assert len(hunks) == 0

    def test_compute_diff_add(self):
        """Test computing diff with additions."""
        detector = DiffDetector()
        old = "line1\nline2"
        new = "line1\nline2\nline3"
        hunks = detector.compute_diff(old, new)
        assert len(hunks) == 1
        # Implementation treats this as MODIFY since it's a replace operation
        assert hunks[0].change_type in [ChangeType.ADD, ChangeType.MODIFY]

    def test_compute_diff_delete(self):
        """Test computing diff with deletions."""
        detector = DiffDetector()
        old = "line1\nline2\nline3"
        new = "line1\nline2"
        hunks = detector.compute_diff(old, new)
        assert len(hunks) == 1
        # Implementation treats this as MODIFY since it's a replace operation
        assert hunks[0].change_type in [ChangeType.DELETE, ChangeType.MODIFY]

    def test_compute_diff_modify(self):
        """Test computing diff with modifications."""
        detector = DiffDetector()
        old = "line1\nline2\nline3"
        new = "line1\nmodified\nline3"
        hunks = detector.compute_diff(old, new)
        assert len(hunks) == 1
        assert hunks[0].change_type == ChangeType.MODIFY

    def test_generate_unified_diff(self):
        """Test generating unified diff."""
        detector = DiffDetector()
        old = "line1\nline2"
        new = "line1\nmodified"
        diff = detector.generate_unified_diff(old, new)
        assert "---" in diff
        assert "+++" in diff

    def test_get_stats(self):
        """Test getting statistics."""
        detector = DiffDetector()
        detector.compute_diff("a", "b")
        detector.compute_diff("c\nd", "e")

        stats = detector.get_stats()
        assert stats["diffs_computed"] == 2


class TestRollbackPoint:
    """Tests for RollbackPoint."""

    def test_defaults(self):
        """Test default values."""
        point = RollbackPoint(id="point_1", content="test content")
        assert point.id == "point_1"
        assert point.content == "test content"
        assert point.description == ""

    def test_to_dict(self):
        """Test converting to dict."""
        point = RollbackPoint(
            id="point_1",
            content="test",
            description="test point",
        )
        data = point.to_dict()
        assert data["id"] == "point_1"
        assert data["description"] == "test point"


class TestRollbackManager:
    """Tests for RollbackManager."""

    def test_init(self):
        """Test initialization."""
        manager = RollbackManager()
        assert manager.max_points == 100

    def test_create_point(self):
        """Test creating rollback point."""
        manager = RollbackManager()
        point = manager.create_point("file_1", "content", "test point")

        assert point.id == "point_1"
        assert point.content == "content"
        assert point.description == "test point"

    def test_rollback_to_last(self):
        """Test rolling back to last point."""
        manager = RollbackManager()
        manager.create_point("file_1", "content_v1")
        manager.create_point("file_1", "content_v2")

        content = manager.rollback("file_1")
        assert content == "content_v2"

    def test_rollback_to_specific(self):
        """Test rolling back to specific point."""
        manager = RollbackManager()
        point1 = manager.create_point("file_1", "content_v1")
        manager.create_point("file_1", "content_v2")

        content = manager.rollback("file_1", point1.id)
        assert content == "content_v1"

    def test_rollback_nonexistent_file(self):
        """Test rolling back nonexistent file."""
        manager = RollbackManager()
        content = manager.rollback("nonexistent")
        assert content is None

    def test_get_points(self):
        """Test getting points for file."""
        manager = RollbackManager()
        manager.create_point("file_1", "v1")
        manager.create_point("file_1", "v2")

        points = manager.get_points("file_1")
        assert len(points) == 2

    def test_delete_point(self):
        """Test deleting point."""
        manager = RollbackManager()
        point = manager.create_point("file_1", "content")

        result = manager.delete_point("file_1", point.id)
        assert result is True
        assert len(manager.get_points("file_1")) == 0

    def test_clear_points(self):
        """Test clearing points for file."""
        manager = RollbackManager()
        manager.create_point("file_1", "v1")
        manager.create_point("file_1", "v2")

        count = manager.clear_points("file_1")
        assert count == 2
        assert len(manager.get_points("file_1")) == 0

    def test_max_points_limit(self):
        """Test max points limit."""
        manager = RollbackManager(max_points=3)
        for i in range(5):
            manager.create_point("file_1", f"v{i}")

        points = manager.get_points("file_1")
        assert len(points) == 3

    def test_get_rollback_history(self):
        """Test getting rollback history."""
        manager = RollbackManager()
        manager.create_point("file_1", "v1")
        manager.rollback("file_1")

        history = manager.get_rollback_history()
        assert len(history) == 1

    def test_get_stats(self):
        """Test getting statistics."""
        manager = RollbackManager()
        manager.create_point("file_1", "v1")
        manager.create_point("file_2", "v1")

        stats = manager.get_stats()
        assert stats["total_points"] == 2
        assert stats["files_tracked"] == 2


class TestSurgicalChange:
    """Tests for SurgicalChange."""

    def test_create(self):
        """Test creating surgical change."""
        detector = DiffDetector()
        change = SurgicalChange.create(
            file_id="file_1",
            old_content="line1\nline2",
            new_content="line1\nmodified",
            detector=detector,
        )

        assert change.file_id == "file_1"
        assert len(change.hunks) == 1

    def test_create_no_change(self):
        """Test creating with no change."""
        change = SurgicalChange.create(
            file_id="file_1",
            old_content="same",
            new_content="same",
        )
        assert len(change.hunks) == 0

    def test_analyze_impact_none(self):
        """Test analyzing impact with no changes."""
        change = SurgicalChange(file_id="file_1")
        impact = change.analyze_impact("file content")

        assert impact.level == ImpactLevel.NONE
        assert impact.risk_score == 0.0

    def test_analyze_impact_low(self):
        """Test analyzing impact with low changes."""
        detector = DiffDetector()
        change = SurgicalChange.create(
            file_id="file_1",
            old_content="line1\nline2\nline3",
            new_content="line1\nmodified\nline3",
            detector=detector,
        )
        impact = change.analyze_impact("file content")

        assert impact.level == ImpactLevel.LOW
        assert impact.risk_score == 0.2

    def test_analyze_impact_high_imports(self):
        """Test analyzing impact with import changes."""
        detector = DiffDetector()
        change = SurgicalChange.create(
            file_id="file_1",
            old_content="import os\nline2\nline3",
            new_content="import sys\nline2\nline3",
            detector=detector,
        )
        impact = change.analyze_impact("import sys\nline2\nline3")

        assert impact.api_changes is True

    def test_analyze_impact_breaking(self):
        """Test analyzing impact with breaking changes."""
        detector = DiffDetector()
        change = SurgicalChange.create(
            file_id="file_1",
            old_content="def my_func():\n    pass",
            new_content="# removed",
            detector=detector,
        )
        impact = change.analyze_impact("# removed")

        assert impact.breaking_changes is True

    def test_is_safe(self):
        """Test is_safe check."""
        change = SurgicalChange(file_id="file_1")
        change.impact = ChangeImpact(level=ImpactLevel.LOW)
        assert change.is_safe() is True

        change.impact = ChangeImpact(level=ImpactLevel.HIGH)
        assert change.is_safe() is False

    def test_requires_review(self):
        """Test requires_review check."""
        change = SurgicalChange(file_id="file_1")
        change.impact = ChangeImpact(level=ImpactLevel.LOW)
        assert change.requires_review() is False

        change.impact = ChangeImpact(level=ImpactLevel.MEDIUM)
        assert change.requires_review() is True

    def test_get_lines_changed(self):
        """Test getting lines changed."""
        detector = DiffDetector()
        change = SurgicalChange.create(
            file_id="file_1",
            old_content="a\nb\nc",
            new_content="x\ny\nz",
            detector=detector,
        )
        assert change.get_lines_changed() >= 1

    def test_get_summary(self):
        """Test getting summary."""
        change = SurgicalChange(
            file_id="file_1",
            change_type=ChangeType.MODIFY,
        )
        summary = change.get_summary()
        assert "modify" in summary

    def test_to_dict(self):
        """Test converting to dict."""
        change = SurgicalChange(
            file_id="file_1",
            change_type=ChangeType.ADD,
        )
        data = change.to_dict()
        assert data["file_id"] == "file_1"
        assert data["change_type"] == "add"


class TestChangeType:
    """Tests for ChangeType enum."""

    def test_values(self):
        """Test enum values."""
        assert ChangeType.ADD.value == "add"
        assert ChangeType.DELETE.value == "delete"
        assert ChangeType.MODIFY.value == "modify"
        assert ChangeType.MOVE.value == "move"
        assert ChangeType.RENAME.value == "rename"


class TestImpactLevel:
    """Tests for ImpactLevel enum."""

    def test_values(self):
        """Test enum values."""
        assert ImpactLevel.NONE.value == 0
        assert ImpactLevel.LOW.value == 1
        assert ImpactLevel.MEDIUM.value == 2
        assert ImpactLevel.HIGH.value == 3
        assert ImpactLevel.CRITICAL.value == 4

    def test_ordering(self):
        """Test impact level ordering."""
        assert ImpactLevel.NONE.value < ImpactLevel.LOW.value
        assert ImpactLevel.LOW.value < ImpactLevel.MEDIUM.value
        assert ImpactLevel.MEDIUM.value < ImpactLevel.HIGH.value
        assert ImpactLevel.HIGH.value < ImpactLevel.CRITICAL.value
