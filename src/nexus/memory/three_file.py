"""Three-File Memory - Human-readable, structured, and compressed formats.

Implements a three-file memory system:
- core.md: Human-readable Markdown format, git-trackable
- working.json: Structured JSON data for programmatic access
- compact.toon: TOON compressed format for efficiency

All three files are automatically synchronized.
"""

import json
import time
import threading
import logging
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime

logger = logging.getLogger(__name__)


class MemoryFormat(Enum):
    """Memory file formats."""

    CORE_MD = "core.md"  # Human-readable Markdown
    WORKING_JSON = "working.json"  # Structured JSON
    COMPACT_TOON = "compact.toon"  # TOON compressed format


@dataclass(slots=True)
class MemoryEntry:
    """A single memory entry."""

    id: str
    content: str
    entry_type: str  # fact, conversation, note, etc.
    relevance: float = 1.0
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    metadata: Dict[str, Any] = field(default_factory=dict)
    tags: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "content": self.content,
            "entry_type": self.entry_type,
            "relevance": self.relevance,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "metadata": self.metadata,
            "tags": self.tags,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MemoryEntry":
        """Create from dictionary."""
        return cls(
            id=data["id"],
            content=data["content"],
            entry_type=data["entry_type"],
            relevance=data.get("relevance", 1.0),
            created_at=data.get("created_at", time.time()),
            updated_at=data.get("updated_at", time.time()),
            metadata=data.get("metadata", {}),
            tags=data.get("tags", []),
        )


@dataclass
class ThreeFileMemory:
    """Three-file memory system with automatic synchronization.

    Maintains three synchronized files:
    - core.md: Human-readable, git-friendly Markdown
    - working.json: Structured, programmatic access
    - compact.toon: Compressed, efficient format
    """

    base_path: str = "./memory"
    auto_sync: bool = True
    sync_interval: float = 30.0  # Seconds

    _lock: threading.RLock = field(default_factory=threading.RLock)
    _entries: Dict[str, MemoryEntry] = field(default_factory=dict)
    _entry_counter: int = 0
    _dirty: bool = False
    _last_sync: float = 0.0

    @property
    def core_path(self) -> Path:
        """Path to core.md file."""
        return Path(self.base_path) / "core.md"

    @property
    def working_path(self) -> Path:
        """Path to working.json file."""
        return Path(self.base_path) / "working.json"

    @property
    def compact_path(self) -> Path:
        """Path to compact.toon file."""
        return Path(self.base_path) / "compact.toon"

    def initialize(self) -> None:
        """Initialize the memory directory and files."""
        Path(self.base_path).mkdir(parents=True, exist_ok=True)

        # Load existing files if present
        self.load()

        logger.info(f"Initialized three-file memory at {self.base_path}")

    def add(
        self,
        content: str,
        entry_type: str = "note",
        relevance: float = 1.0,
        tags: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> MemoryEntry:
        """Add a new memory entry."""
        with self._lock:
            self._entry_counter += 1
            entry_id = f"entry_{self._entry_counter}"

            entry = MemoryEntry(
                id=entry_id,
                content=content,
                entry_type=entry_type,
                relevance=relevance,
                tags=tags or [],
                metadata=metadata or {},
            )

            self._entries[entry_id] = entry
            self._dirty = True

            if self.auto_sync:
                self.sync()

            logger.debug(f"Added entry {entry_id}")
            return entry

    def get(self, entry_id: str) -> Optional[MemoryEntry]:
        """Get an entry by ID."""
        return self._entries.get(entry_id)

    def update(
        self, entry_id: str, content: Optional[str] = None, **kwargs: Any
    ) -> Optional[MemoryEntry]:
        """Update an existing entry."""
        with self._lock:
            entry = self._entries.get(entry_id)
            if not entry:
                return None

            if content is not None:
                entry.content = content
            entry.updated_at = time.time()

            for key, value in kwargs.items():
                if hasattr(entry, key):
                    setattr(entry, key, value)

            self._dirty = True

            if self.auto_sync:
                self.sync()

            return entry

    def delete(self, entry_id: str) -> bool:
        """Delete an entry."""
        with self._lock:
            if entry_id in self._entries:
                del self._entries[entry_id]
                self._dirty = True

                if self.auto_sync:
                    self.sync()

                return True
            return False

    def search(self, query: str, limit: int = 10) -> List[MemoryEntry]:
        """Search entries by content."""
        with self._lock:
            query_lower = query.lower()
            results = [
                entry for entry in self._entries.values() if query_lower in entry.content.lower()
            ]
            return sorted(results, key=lambda e: -e.relevance)[:limit]

    def get_by_type(self, entry_type: str) -> List[MemoryEntry]:
        """Get all entries of a specific type."""
        with self._lock:
            return [e for e in self._entries.values() if e.entry_type == entry_type]

    def get_by_tag(self, tag: str) -> List[MemoryEntry]:
        """Get all entries with a specific tag."""
        with self._lock:
            return [e for e in self._entries.values() if tag in e.tags]

    def sync(self) -> None:
        """Synchronize all three files."""
        with self._lock:
            if not self._dirty:
                return

            self._write_core_md()
            self._write_working_json()
            self._write_compact_toon()

            self._dirty = False
            self._last_sync = time.time()
            logger.debug("Synchronized memory files")

    def load(self) -> None:
        """Load memory from files."""
        with self._lock:
            # Prefer working.json for loading (most complete)
            if self.working_path.exists():
                self._load_working_json()
            elif self.core_path.exists():
                self._load_core_md()

            logger.info(f"Loaded {len(self._entries)} entries from memory")

    def _write_core_md(self) -> None:
        """Write human-readable Markdown file."""
        lines = [
            "# NEXUS Memory",
            "",
            f"**Last Updated:** {datetime.now().isoformat()}",
            f"**Entries:** {len(self._entries)}",
            "",
            "---",
            "",
        ]

        # Group by type
        by_type: Dict[str, List[MemoryEntry]] = {}
        for entry in self._entries.values():
            if entry.entry_type not in by_type:
                by_type[entry.entry_type] = []
            by_type[entry.entry_type].append(entry)

        for entry_type, entries in sorted(by_type.items()):
            lines.append(f"## {entry_type.title()}")
            lines.append("")

            for entry in sorted(entries, key=lambda e: -e.relevance):
                lines.append(f"### {entry.id}")
                lines.append("")
                lines.append(entry.content)
                lines.append("")

                if entry.tags:
                    lines.append(f"**Tags:** {', '.join(entry.tags)}")
                    lines.append("")

                lines.append(f"*Created: {datetime.fromtimestamp(entry.created_at).isoformat()}*")
                lines.append("")
                lines.append("---")
                lines.append("")

        self.core_path.write_text("\n".join(lines), encoding="utf-8")

    def _write_working_json(self) -> None:
        """Write structured JSON file."""
        data = {
            "version": "1.0",
            "last_updated": time.time(),
            "entries": {eid: e.to_dict() for eid, e in self._entries.items()},
        }

        self.working_path.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")

    def _write_compact_toon(self) -> None:
        """Write TOON compressed format.

        TOON (Token-Optimized Object Notation) is a simple compression:
        - Removes redundant whitespace
        - Uses compact key mappings
        - Combines similar entries
        """
        # Compact key mappings
        key_map = {
            "id": "i",
            "content": "c",
            "entry_type": "t",
            "relevance": "r",
            "created_at": "ca",
            "updated_at": "ua",
            "metadata": "m",
            "tags": "tg",
        }

        # Build compact data
        compact_entries = []
        for entry in self._entries.values():
            compact = {
                "i": entry.id,
                "c": entry.content,
                "t": entry.entry_type,
                "r": entry.relevance,
                "ca": entry.created_at,
                "ua": entry.updated_at,
            }
            if entry.tags:
                compact["tg"] = entry.tags
            if entry.metadata:
                compact["m"] = entry.metadata
            compact_entries.append(compact)

        data = {
            "v": "1.0",  # version
            "lu": time.time(),  # last updated
            "e": compact_entries,  # entries
        }

        # Write without whitespace (compact)
        self.compact_path.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")

    def _load_working_json(self) -> None:
        """Load from working.json."""
        try:
            data = json.loads(self.working_path.read_text(encoding="utf-8"))
            self._entries.clear()

            for entry_id, entry_data in data.get("entries", {}).items():
                self._entries[entry_id] = MemoryEntry.from_dict(entry_data)

            # Update counter
            for entry_id in self._entries:
                if entry_id.startswith("entry_"):
                    try:
                        num = int(entry_id.split("_")[1])
                        self._entry_counter = max(self._entry_counter, num)
                    except (ValueError, IndexError):
                        pass

        except Exception as e:
            logger.error(f"Error loading working.json: {e}")

    def _load_core_md(self) -> None:
        """Load from core.md (basic parsing)."""
        try:
            content = self.core_path.read_text(encoding="utf-8")
            self._entries.clear()

            # Simple Markdown parsing
            sections = content.split("---")

            for section in sections[1:]:  # Skip header
                lines = section.strip().split("\n")
                if not lines:
                    continue

                # Parse entry
                entry_id = None
                entry_content = []
                entry_type = "note"
                tags = []

                for line in lines:
                    if line.startswith("### "):
                        entry_id = line[4:].strip()
                    elif line.startswith("## "):
                        entry_type = line[3:].strip().lower()
                    elif line.startswith("**Tags:**"):
                        tags_str = line[9:].strip()
                        tags = [t.strip() for t in tags_str.split(",")]
                    elif not line.startswith("*") and not line.startswith("#"):
                        entry_content.append(line)

                if entry_id and entry_content:
                    self._entry_counter += 1
                    entry = MemoryEntry(
                        id=entry_id,
                        content="\n".join(entry_content).strip(),
                        entry_type=entry_type,
                        tags=tags,
                    )
                    self._entries[entry_id] = entry

        except Exception as e:
            logger.error(f"Error loading core.md: {e}")

    def get_stats(self) -> Dict[str, Any]:
        """Get memory statistics."""
        with self._lock:
            types = {}
            for entry in self._entries.values():
                types[entry.entry_type] = types.get(entry.entry_type, 0) + 1

            return {
                "total_entries": len(self._entries),
                "entry_types": types,
                "dirty": self._dirty,
                "last_sync": self._last_sync,
                "base_path": self.base_path,
            }

    def clear(self) -> None:
        """Clear all entries."""
        with self._lock:
            self._entries.clear()
            self._entry_counter = 0
            self._dirty = True

            if self.auto_sync:
                self.sync()

            logger.info("Cleared memory")

    def export_all(self) -> Dict[str, str]:
        """Export all three formats as strings."""
        with self._lock:
            self._write_core_md()
            self._write_working_json()
            self._write_compact_toon()

            return {
                "core_md": self.core_path.read_text(encoding="utf-8"),
                "working_json": self.working_path.read_text(encoding="utf-8"),
                "compact_toon": self.compact_path.read_text(encoding="utf-8"),
            }
