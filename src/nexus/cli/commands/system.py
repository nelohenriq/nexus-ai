"""CLI system commands."""


def show_status():
    """Show NEXUS system status."""
    from pathlib import Path

    nexus_dir = Path.home() / ".nexus"

    print("[NEXUS Status]")
    print(f"[Version] 2.0.0")

    config_path = nexus_dir / "config" / "nexus.yaml"
    if config_path.exists():
        print(f"[Config] {config_path}")
    else:
        print("[Config] Not initialized (run: nexus init)")

    skills_dir = nexus_dir / "skills"
    if skills_dir.exists():
        skills = list(skills_dir.glob("*/SKILL.md"))
        print(f"[Skills] {len(skills)} loaded")

    checkpoints_dir = nexus_dir / "checkpoints"
    if checkpoints_dir.exists():
        checkpoints = list(checkpoints_dir.glob("*.json"))
        print(f"[Checkpoints] {len(checkpoints)}")
