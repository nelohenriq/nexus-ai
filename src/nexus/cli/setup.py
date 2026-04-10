"""CLI setup commands."""

import os
from pathlib import Path


def run_init(force: bool = False) -> None:
    """Initialize NEXUS project."""
    nexus_dir = Path.home() / ".nexus"
    config_dir = nexus_dir / "config"
    skills_dir = nexus_dir / "skills"

    if not force and config_dir.exists():
        print("[NEXUS already initialized]")
        print(f"[Config: {config_dir / 'nexus.yaml'}]")
        return

    nexus_dir.mkdir(parents=True, exist_ok=True)
    config_dir.mkdir(parents=True, exist_ok=True)
    skills_dir.mkdir(parents=True, exist_ok=True)

    default_config = """# NEXUS Configuration
# Version 2.0.0

llm:
  provider: ollama
  model: llama3.2

agents:
  default: assistant

checkpoint:
  enabled: true

budget:
  enabled: false
  max_cost_usd: 10.0

memory:
  enabled: false
  path: ~/.nexus/memory.db

efficiency:
  rate_limit:
    enabled: false
    max_rpm: 60
"""

    config_path = config_dir / "nexus.yaml"
    config_path.write_text(default_config)

    print("[NEXUS initialized]")
    print(f"[Config: {config_path}]")
    print(f"[Skills: {skills_dir}]")
    print("\n[Next steps]")
    print("1. Edit config: nano ~/.nexus/config/nexus.yaml")
    print("2. Add skills: mkdir ~/.nexus/skills/<skill>/SKILL.md")
    print("3. Run agent: nexus run --prompt 'Hello'")
