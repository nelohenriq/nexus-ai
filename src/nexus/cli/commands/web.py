"""Web gateway CLI commands."""

import subprocess
import sys
from pathlib import Path

import typer
from rich.console import Console

app = typer.Typer()
console = Console()

WEB_DIR = Path(__file__).parent.parent.parent / "web"


@app.command("dev")
def web_dev():
    """Start development servers (Vite + FastAPI)."""
    console.print("[green]Starting development servers...[/green]")
    console.print("  Frontend: http://localhost:5173")
    console.print("  Backend: http://localhost:8000")

    import uvicorn
    from threading import Thread

    def run_vite():
        subprocess.run(["npm", "run", "dev"], cwd=WEB_DIR, shell=True)

    vite_thread = Thread(target=run_vite, daemon=True)
    vite_thread.start()

    uvicorn.run(
        "nexus.api.main:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
    )


@app.command("build")
def web_build():
    """Build frontend for production."""
    console.print("[yellow]Building frontend...[/yellow]")

    result = subprocess.run(["npm", "run", "build"], cwd=WEB_DIR, shell=True)

    if result.returncode == 0:
        console.print("[green]Build complete![/green]")
        console.print(f"  Output: {WEB_DIR}/../api/static/")
    else:
        console.print("[red]Build failed![/red]")
        raise typer.Exit(1)


@app.command("start")
def web_start(
    host: str = "127.0.0.1",
    port: int = 8000,
):
    """Start production server."""
    import uvicorn

    console.print(f"[green]Starting server on {host}:{port}[/green]")
    uvicorn.run(
        "nexus.api.main:app",
        host=host,
        port=port,
    )
