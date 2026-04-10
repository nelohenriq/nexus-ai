"""Main CLI entry point."""

import typer
from nexus.cli.commands import web

app = typer.Typer(
    name="nexus",
    help="NEXUS - Unified Agentic AI Framework",
    add_completion=False,
)

app.add_typer(web.app, name="web")


@app.command()
def init(
    force: bool = typer.Option(False, "--force", "-f", help="Force reinitialize"),
):
    """Initialize NEXUS project with default configuration."""
    from nexus.cli.setup import run_init

    run_init(force=force)


@app.command()
def run(
    prompt: str = typer.Option(None, "-p", "--prompt", help="Input prompt"),
    provider: str = typer.Option(
        None, "--provider", "-m", help="LLM provider (nvidia, openai, ollama, etc.)"
    ),
    model: str = typer.Option(None, "--model", help="Model name"),
):
    """Run an agent with a prompt."""
    from nexus.cli.commands.agent import run_agent
    from pathlib import Path
    import yaml

    config_path = Path.home() / ".nexus" / "config" / "nexus.yaml"
    default_agent = "assistant"

    if config_path.exists():
        with open(config_path) as f:
            config = yaml.safe_load(f)
            default_agent = config.get("agents", {}).get("default", "assistant")

    # Override config with CLI args if provided
    if provider or model:
        config = {"llm": {}} if not config else config
        config.setdefault("llm", {})
        if provider:
            config["llm"]["provider"] = provider
        if model:
            config["llm"]["model"] = model
        # Write back to temp config for agent to pick up
        import os

        os.environ["NEXUS_CLI_PROVIDER"] = provider or ""
        os.environ["NEXUS_CLI_MODEL"] = model or ""

    run_agent(default_agent, prompt)


@app.command()
def status():
    """Show NEXUS system status."""
    from nexus.cli.commands.system import show_status

    show_status()


@app.command()
def api(
    host: str = typer.Option("0.0.0.0", "--host"),
    port: int = typer.Option(8000, "--port"),
):
    """Start the NEXUS REST API server."""
    try:
        import uvicorn
    except ImportError:
        print("[Error] API deps not installed. Run: pip install nexus-ai[api]")
        return

    from nexus.api.main import app as fastapi_app

    print(f"[Starting NEXUS API on {host}:{port}]")
    uvicorn.run(fastapi_app, host=host, port=port)


@app.command()
def skill(
    action: str = typer.Argument(..., help="Action: list, load"),
    name: str = typer.Option(None, "--name", "-n"),
):
    """Manage skills."""
    from nexus.cli.commands.skill import skill_action

    skill_action(action, name)


@app.command()
def audit(
    limit: int = typer.Option(10, "--limit", "-n"),
):
    """Show audit log events."""
    from nexus.security.audit import AuditLogger

    logger = AuditLogger()
    events = logger.query(limit=limit)

    if not events:
        print("[No audit events found]")
        return

    for event in events:
        ts = event.get("timestamp", "")[:19]
        et = event.get("event_type", "")
        print(f"{ts} | {et}")


if __name__ == "__main__":
    app()
