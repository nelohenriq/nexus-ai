"""Unit tests for Three-File Memory."""

import pytest
import json
import os
import tempfile
import shutil

from nexus.memory.three_file import (
    ThreeFileMemory,
    MemoryEntry,
    MemoryFormat,
)


class TestMemoryEntry:
    """Tests for MemoryEntry dataclass."""

    def test_defaults(self):
        """Test default values."""
        entry = MemoryEntry(id="e_1", content="test", entry_type="note")

        assert entry.id == "e_1"
        assert entry.content == "test"
        assert entry.entry_type == "note"
        assert entry.relevance == 1.0
        assert entry.tags == []
        assert entry.metadata == {}

    def test_to_dict(self):
        """Test to_dict method."""
        entry = MemoryEntry(
            id="e_1",
            content="test content",
            entry_type="fact",
            relevance=0.9,
            tags=["python", "code"],
        )
        data = entry.to_dict()

        assert data["id"] == "e_1"
        assert data["content"] == "test content"
        assert data["entry_type"] == "fact"
        assert data["relevance"] == 0.9
        assert data["tags"] == ["python", "code"]

    def test_from_dict(self):
        """Test from_dict method."""
        data = {
            "id": "e_1",
            "content": "test",
            "entry_type": "note",
            "relevance": 0.8,
            "tags": ["tag1"],
            "metadata": {"key": "value"},
        }
        entry = MemoryEntry.from_dict(data)

        assert entry.id == "e_1"
        assert entry.content == "test"
        assert entry.entry_type == "note"
        assert entry.relevance == 0.8
        assert entry.tags == ["tag1"]


class TestMemoryFormat:
    """Tests for MemoryFormat enum."""

    def test_format_values(self):
        """Test format values."""
        assert MemoryFormat.CORE_MD.value == "core.md"
        assert MemoryFormat.WORKING_JSON.value == "working.json"
        assert MemoryFormat.COMPACT_TOON.value == "compact.toon"


class TestThreeFileMemory:
    """Tests for ThreeFileMemory."""

    @pytest.fixture
    def temp_dir(self):
        """Create temporary directory for tests."""
        temp = tempfile.mkdtemp()
        yield temp
        shutil.rmtree(temp, ignore_errors=True)

    def test_init(self):
        """Test initialization."""
        mem = ThreeFileMemory(base_path="./test_memory")

        assert mem.base_path == "./test_memory"
        assert mem.auto_sync is True
        assert len(mem._entries) == 0

    def test_paths(self):
        """Test path properties."""
        mem = ThreeFileMemory(base_path="./memory")

        assert mem.core_path.name == "core.md"
        assert mem.working_path.name == "working.json"
        assert mem.compact_path.name == "compact.toon"

    def test_initialize(self, temp_dir):
        """Test initialization of directory."""
        mem = ThreeFileMemory(base_path=temp_dir)
        mem.initialize()

        assert os.path.exists(temp_dir)

    def test_add(self, temp_dir):
        """Test adding an entry."""
        mem = ThreeFileMemory(base_path=temp_dir, auto_sync=False)
        mem.initialize()

        entry = mem.add("test content", entry_type="note")

        assert entry.id.startswith("entry_")
        assert entry.content == "test content"
        assert entry.entry_type == "note"
        assert len(mem._entries) == 1

    def test_add_with_tags(self, temp_dir):
        """Test adding entry with tags."""
        mem = ThreeFileMemory(base_path=temp_dir, auto_sync=False)
        mem.initialize()

        entry = mem.add("test", tags=["python", "code"])

        assert entry.tags == ["python", "code"]

    def test_add_with_metadata(self, temp_dir):
        """Test adding entry with metadata."""
        mem = ThreeFileMemory(base_path=temp_dir, auto_sync=False)
        mem.initialize()

        entry = mem.add("test", metadata={"source": "test", "priority": 1})

        assert entry.metadata["source"] == "test"
        assert entry.metadata["priority"] == 1

    def test_get(self, temp_dir):
        """Test getting an entry."""
        mem = ThreeFileMemory(base_path=temp_dir, auto_sync=False)
        mem.initialize()

        entry = mem.add("test content")
        retrieved = mem.get(entry.id)

        assert retrieved is not None
        assert retrieved.content == "test content"

    def test_get_nonexistent(self, temp_dir):
        """Test getting nonexistent entry."""
        mem = ThreeFileMemory(base_path=temp_dir)
        mem.initialize()

        assert mem.get("nonexistent") is None

    def test_update(self, temp_dir):
        """Test updating an entry."""
        mem = ThreeFileMemory(base_path=temp_dir, auto_sync=False)
        mem.initialize()

        entry = mem.add("original content")
        updated = mem.update(entry.id, content="updated content")

        assert updated is not None
        assert updated.content == "updated content"

    def test_update_nonexistent(self, temp_dir):
        """Test updating nonexistent entry."""
        mem = ThreeFileMemory(base_path=temp_dir)
        mem.initialize()

        assert mem.update("nonexistent", content="test") is None

    def test_delete(self, temp_dir):
        """Test deleting an entry."""
        mem = ThreeFileMemory(base_path=temp_dir, auto_sync=False)
        mem.initialize()

        entry = mem.add("test content")
        result = mem.delete(entry.id)

        assert result is True
        assert len(mem._entries) == 0

    def test_delete_nonexistent(self, temp_dir):
        """Test deleting nonexistent entry."""
        mem = ThreeFileMemory(base_path=temp_dir)
        mem.initialize()

        assert mem.delete("nonexistent") is False

    def test_search(self, temp_dir):
        """Test searching entries."""
        mem = ThreeFileMemory(base_path=temp_dir, auto_sync=False)
        mem.initialize()

        mem.add("python programming", entry_type="note")
        mem.add("javascript coding", entry_type="note")
        mem.add("python best practices", entry_type="note")

        results = mem.search("python")
        assert len(results) == 2

    def test_search_by_type(self, temp_dir):
        """Test getting entries by type."""
        mem = ThreeFileMemory(base_path=temp_dir, auto_sync=False)
        mem.initialize()

        mem.add("note 1", entry_type="note")
        mem.add("fact 1", entry_type="fact")
        mem.add("note 2", entry_type="note")

        notes = mem.get_by_type("note")
        assert len(notes) == 2

    def test_search_by_tag(self, temp_dir):
        """Test getting entries by tag."""
        mem = ThreeFileMemory(base_path=temp_dir, auto_sync=False)
        mem.initialize()

        mem.add("entry 1", tags=["python", "code"])
        mem.add("entry 2", tags=["javascript", "code"])
        mem.add("entry 3", tags=["python", "test"])

        python_entries = mem.get_by_tag("python")
        assert len(python_entries) == 2

    def test_sync_core_md(self, temp_dir):
        """Test syncing core.md file."""
        mem = ThreeFileMemory(base_path=temp_dir, auto_sync=False)
        mem.initialize()

        mem.add("test content", entry_type="note")
        mem.sync()

        assert mem.core_path.exists()
        content = mem.core_path.read_text(encoding="utf-8")
        assert "# NEXUS Memory" in content
        assert "test content" in content

    def test_sync_working_json(self, temp_dir):
        """Test syncing working.json file."""
        mem = ThreeFileMemory(base_path=temp_dir, auto_sync=False)
        mem.initialize()

        entry = mem.add("test content")
        mem.sync()

        assert mem.working_path.exists()
        data = json.loads(mem.working_path.read_text(encoding="utf-8"))
        assert "entries" in data
        assert entry.id in data["entries"]

    def test_sync_compact_toon(self, temp_dir):
        """Test syncing compact.toon file."""
        mem = ThreeFileMemory(base_path=temp_dir, auto_sync=False)
        mem.initialize()

        mem.add("test content")
        mem.sync()

        assert mem.compact_path.exists()
        data = json.loads(mem.compact_path.read_text(encoding="utf-8"))
        assert "e" in data  # compact entries key

    def test_load_working_json(self, temp_dir):
        """Test loading from working.json."""
        mem1 = ThreeFileMemory(base_path=temp_dir, auto_sync=False)
        mem1.initialize()

        entry = mem1.add("test content")
        mem1.sync()

        # Create new instance and load
        mem2 = ThreeFileMemory(base_path=temp_dir)
        mem2.load()

        assert len(mem2._entries) == 1
        assert mem2.get(entry.id) is not None

    def test_load_core_md(self, temp_dir):
        """Test loading from core.md."""
        mem1 = ThreeFileMemory(base_path=temp_dir, auto_sync=False)
        mem1.initialize()

        mem1.add("test content", entry_type="note")
        mem1.sync()

        # Remove working.json to force loading from core.md
        mem1.working_path.unlink()

        mem2 = ThreeFileMemory(base_path=temp_dir)
        mem2.load()

        assert len(mem2._entries) >= 1

    def test_get_stats(self, temp_dir):
        """Test getting statistics."""
        mem = ThreeFileMemory(base_path=temp_dir, auto_sync=False)
        mem.initialize()

        mem.add("note 1", entry_type="note")
        mem.add("fact 1", entry_type="fact")

        stats = mem.get_stats()
        assert stats["total_entries"] == 2
        assert "note" in stats["entry_types"]
        assert "fact" in stats["entry_types"]

    def test_clear(self, temp_dir):
        """Test clearing memory."""
        mem = ThreeFileMemory(base_path=temp_dir, auto_sync=False)
        mem.initialize()

        mem.add("test 1")
        mem.add("test 2")
        mem.clear()

        assert len(mem._entries) == 0

    def test_export_all(self, temp_dir):
        """Test exporting all formats."""
        mem = ThreeFileMemory(base_path=temp_dir, auto_sync=False)
        mem.initialize()

        mem.add("test content")
        exports = mem.export_all()

        assert "core_md" in exports
        assert "working_json" in exports
        assert "compact_toon" in exports

        assert "# NEXUS Memory" in exports["core_md"]
        assert json.loads(exports["working_json"])["entries"]
        assert json.loads(exports["compact_toon"])["e"]

    def test_auto_sync(self, temp_dir):
        """Test auto-sync functionality."""
        mem = ThreeFileMemory(base_path=temp_dir, auto_sync=True)
        mem.initialize()

        mem.add("test content")

        # Files should be synced automatically
        assert mem.core_path.exists()
        assert mem.working_path.exists()
        assert mem.compact_path.exists()

    def test_multiple_entries(self, temp_dir):
        """Test multiple entries."""
        mem = ThreeFileMemory(base_path=temp_dir, auto_sync=False)
        mem.initialize()

        for i in range(10):
            mem.add(f"content {i}", entry_type="note")

        assert len(mem._entries) == 10

        mem.sync()

        # Load into new instance
        mem2 = ThreeFileMemory(base_path=temp_dir)
        mem2.load()

        assert len(mem2._entries) == 10

    def test_entry_types_grouped(self, temp_dir):
        """Test that entries are grouped by type in core.md."""
        mem = ThreeFileMemory(base_path=temp_dir, auto_sync=False)
        mem.initialize()

        mem.add("note 1", entry_type="note")
        mem.add("fact 1", entry_type="fact")
        mem.add("note 2", entry_type="note")
        mem.sync()

        content = mem.core_path.read_text(encoding="utf-8")

        # Check section headers
        assert "## Note" in content
        assert "## Fact" in content
