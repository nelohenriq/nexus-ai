"""SKILL.md Parser - Parse skills defined in Markdown format."""

import re
import logging
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, field
from pathlib import Path

logger = logging.getLogger(__name__)


@dataclass
class SkillSpec:
    """Specification for a skill."""

    id: str
    name: str
    description: str
    tags: List[str] = field(default_factory=list)
    instructions: str = ""


class SkillParser:
    """Parser for SKILL.md format."""

    def parse_file(self, file_path: Path):
        """Parse a SKILL.md file."""
        if not file_path.exists():
            return None

        content = file_path.read_text(encoding="utf-8")

        # Simple frontmatter parsing
        lines = content.split("\n")
        name = file_path.parent.name
        description = ""

        for line in lines:
            if line.startswith("# "):
                name = line[2:].strip()
            elif line.startswith("description:") or line.startswith("Description:"):
                description = line.split(":", 1)[1].strip()

        return SkillSpec(
            id=name.lower().replace(" ", "-"),
            name=name,
            description=description,
        )


class SkillLoader:
    """Load and manage skills from files."""

    def __init__(self, parser: SkillParser = None):
        self.parser = parser or SkillParser()
        self._skills: Dict[str, SkillSpec] = {}

    def load_directory(self, dir_path: Path) -> int:
        """Load all SKILL.md files from a directory."""
        if not dir_path.exists():
            return 0

        count = 0
        for skill_file in dir_path.glob("*/SKILL.md"):
            skill = self.parser.parse_file(skill_file)
            if skill:
                self._skills[skill.id] = skill
                count += 1

        return count

    def get_skill(self, skill_id: str) -> Optional[SkillSpec]:
        """Get a skill by ID."""
        return self._skills.get(skill_id)

    def list_skills(self) -> List[str]:
        """List all loaded skill IDs."""
        return list(self._skills.keys())
