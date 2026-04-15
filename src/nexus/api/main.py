"""REST API for NEXUS Framework."""

import uuid
from typing import Dict, Any, Optional, List
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, BackgroundTasks, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import uvicorn

from nexus.core.agent import Agent, AgentConfig, AgentState
from nexus.core.tools import create_builtin_tools, ToolPermission
from nexus.adapters.llm import create_llm_adapter
from nexus.api.websocket import manager
from nexus.behavior.caveman import CavemanLevel

AGENTS: Dict[str, Agent] = {}

# Global default settings for agents
_default_agent_settings = {
    "max_reflection_loops": 0,
    "reflection_score_threshold": 8.0,
    "reflection_time_budget_ms": 0.0,
    "caveman_level": CavemanLevel.LITE.value,
}


class ChatRequest(BaseModel):
    """Chat request model."""

    message: str = Field(..., description="User message")
    system_prompt: Optional[str] = Field(None, description="System prompt override")
    max_iterations: Optional[int] = Field(10, description="Max iterations")
    tools: Optional[bool] = Field(True, description="Enable tools")


class ChatResponse(BaseModel):
    """Chat response model."""

    agent_id: str
    response: str
    iterations: int
    tokens: int


class AgentStatus(BaseModel):
    """Agent status model."""

    agent_id: str
    name: str
    state: str
    iterations: int
    messages: int
    tokens: int


class CreateAgentRequest(BaseModel):
    """Create agent request."""

    name: str = Field(..., description="Agent name")
    model: str = Field("openai/gpt-4", description="Model to use")
    system_prompt: str = Field("You are a helpful AI assistant.", description="System prompt")
    api_key: Optional[str] = Field(None, description="API key (optional)")
    base_url: Optional[str] = Field(None, description="Base URL for OpenAI-compatible API")
    max_tokens: int = Field(4096, description="Max tokens")
    temperature: float = Field(0.7, description="Temperature")
    # ReflectionLoop settings
    max_reflection_loops: Optional[int] = Field(
        None, description="Max reflection loops (0=disabled)"
    )
    reflection_score_threshold: Optional[float] = Field(
        None, description="Score threshold for convergence"
    )
    reflection_time_budget_ms: Optional[float] = Field(
        None, description="Time budget in ms (0=no limit)"
    )
    # CavemanFilter settings
    caveman_level: Optional[str] = Field(
        None, description="Caveman compression level (off/lite/full/ultra)"
    )


class AgentSettingsDefaults(BaseModel):
    """Global default settings for new agents."""

    max_reflection_loops: int = Field(0, description="Max reflection loops (0=disabled)")
    reflection_score_threshold: float = Field(8.0, description="Score threshold for convergence")
    reflection_time_budget_ms: float = Field(0.0, description="Time budget in ms (0=no limit)")
    caveman_level: str = Field(
        "lite", description="Caveman compression level (off/lite/full/ultra)"
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager."""
    tool_registry = create_builtin_tools()
    app.state.tool_registry = tool_registry
    yield
    AGENTS.clear()


app = FastAPI(
    title="NEXUS API",
    version="2.0.0",
    description="NEXUS - Unified Agentic AI Framework API",
    lifespan=lifespan,
)


@app.websocket("/ws/dashboard")
async def websocket_dashboard(websocket: WebSocket):
    await manager.connect(websocket, "dashboard")
    try:
        while True:
            data = await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket, "dashboard")


@app.websocket("/ws/agents/{agent_id}/stream")
async def websocket_agent_stream(websocket: WebSocket, agent_id: str):
    await manager.connect(websocket, f"agent_{agent_id}")
    try:
        while True:
            data = await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket, f"agent_{agent_id}")


@app.get("/settings/agent-defaults", response_model=AgentSettingsDefaults)
async def get_agent_defaults():
    """Get global default settings for new agents."""
    return AgentSettingsDefaults(
        max_reflection_loops=_default_agent_settings["max_reflection_loops"],
        reflection_score_threshold=_default_agent_settings["reflection_score_threshold"],
        reflection_time_budget_ms=_default_agent_settings["reflection_time_budget_ms"],
        caveman_level=_default_agent_settings["caveman_level"],
    )


@app.put("/settings/agent-defaults", response_model=AgentSettingsDefaults)
async def update_agent_defaults(settings: AgentSettingsDefaults):
    """Update global default settings for new agents."""
    _default_agent_settings["max_reflection_loops"] = settings.max_reflection_loops
    _default_agent_settings["reflection_score_threshold"] = settings.reflection_score_threshold
    _default_agent_settings["reflection_time_budget_ms"] = settings.reflection_time_budget_ms
    _default_agent_settings["caveman_level"] = settings.caveman_level
    return settings


@app.post("/agents", response_model=AgentStatus)
async def create_agent(request: CreateAgentRequest):
    """Create a new agent."""
    try:
        llm_port = create_llm_adapter(
            provider="openai",
            model=request.model,
            api_key=request.api_key,
            base_url=request.base_url,
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to create LLM adapter: {e}")

    # Build config, using request values or global defaults
    config = AgentConfig(
        system_prompt=request.system_prompt,
        max_tokens=request.max_tokens,
        temperature=request.temperature,
        max_reflection_loops=(
            request.max_reflection_loops
            if request.max_reflection_loops is not None
            else _default_agent_settings["max_reflection_loops"]
        ),
        reflection_score_threshold=(
            request.reflection_score_threshold
            if request.reflection_score_threshold is not None
            else _default_agent_settings["reflection_score_threshold"]
        ),
        reflection_time_budget_ms=(
            request.reflection_time_budget_ms
            if request.reflection_time_budget_ms is not None
            else _default_agent_settings["reflection_time_budget_ms"]
        ),
        caveman_level=CavemanLevel(
            request.caveman_level
            if request.caveman_level is not None
            else _default_agent_settings["caveman_level"]
        ),
    )

    agent = Agent(
        llm_port=llm_port,
        name=request.name,
        config=config,
        tool_registry=app.state.tool_registry,
    )

    agent_id = str(uuid.uuid4())
    AGENTS[agent_id] = agent

    status = agent.get_status()
    return AgentStatus(
        agent_id=agent_id,
        name=status["name"],
        state=status["state"],
        iterations=status["iteration"],
        messages=status["messages"],
        tokens=status["total_tokens"],
    )


@app.get("/agents", response_model=List[AgentStatus])
async def list_agents():
    """List all agents."""
    result = []
    for agent_id, agent in AGENTS.items():
        status = agent.get_status()
        result.append(
            AgentStatus(
                agent_id=agent_id,
                name=status["name"],
                state=status["state"],
                iterations=status["iteration"],
                messages=status["messages"],
                tokens=status["total_tokens"],
            )
        )
    return result


@app.get("/agents/{agent_id}", response_model=AgentStatus)
async def get_agent(agent_id: str):
    """Get agent status."""
    if agent_id not in AGENTS:
        raise HTTPException(status_code=404, detail="Agent not found")

    agent = AGENTS[agent_id]
    status = agent.get_status()
    return AgentStatus(
        agent_id=agent_id,
        name=status["name"],
        state=status["state"],
        iterations=status["iteration"],
        messages=status["messages"],
        tokens=status["total_tokens"],
    )


@app.post("/agents/{agent_id}/chat", response_model=ChatResponse)
async def chat(agent_id: str, request: ChatRequest):
    """Send a message to an agent."""
    if agent_id not in AGENTS:
        raise HTTPException(status_code=404, detail="Agent not found")

    agent = AGENTS[agent_id]

    if request.max_iterations:
        agent.config.max_iterations = request.max_iterations

    if request.system_prompt:
        agent.config.system_prompt = request.system_prompt

    if request.tools and agent.tool_registry:
        agent.config.tools = agent.tool_registry.get_tools_json()

    response = await agent.loop.run(request.message)

    return ChatResponse(
        agent_id=agent_id,
        response=response.content,
        iterations=agent.loop._context.iteration,
        tokens=agent.loop._context.total_tokens,
    )


@app.delete("/agents/{agent_id}")
async def delete_agent(agent_id: str):
    """Delete an agent."""
    if agent_id not in AGENTS:
        raise HTTPException(status_code=404, detail="Agent not found")

    del AGENTS[agent_id]
    return {"message": "Agent deleted"}


@app.post("/agents/{agent_id}/reset")
async def reset_agent(agent_id: str):
    """Reset an agent's conversation."""
    if agent_id not in AGENTS:
        raise HTTPException(status_code=404, detail="Agent not found")

    agent = AGENTS[agent_id]
    agent.loop._context.messages.clear()
    agent.loop._context.tool_results.clear()
    agent.loop._context.iteration = 0
    agent.loop._state = AgentState.IDLE

    return {"message": "Agent reset"}


@app.get("/health")
async def health():
    """Health check."""
    return {"status": "ok", "agents": len(AGENTS)}


STATIC_DIR = Path(__file__).parent / "static"

if STATIC_DIR.exists():
    app.mount("/assets", StaticFiles(directory=STATIC_DIR / "assets"), name="assets")


@app.get("/{path:path}")
async def serve_spa(path: str):
    """Serve React SPA for all unmatched routes."""
    if STATIC_DIR.exists():
        index_file = STATIC_DIR / "index.html"
        if index_file.exists():
            return FileResponse(index_file)
    return {"error": "Frontend not built. Run 'nexus web build'"}


def run_server(host: str = "0.0.0.0", port: int = 8000):
    """Run the API server."""
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    run_server()
