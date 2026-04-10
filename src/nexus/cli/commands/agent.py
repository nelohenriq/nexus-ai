"""Agent command implementation."""

import asyncio
import sys
import os
from pathlib import Path

os.environ["PYTHONIOENCODING"] = "utf-8"

from nexus.adapters.llm.ollama import OllamaAdapter
from nexus.adapters.llm.openai import OpenAIAdapter
from nexus.adapters.llm.anthropic import AnthropicAdapter
from nexus.adapters.llm.openai_compatible import OpenAICompatibleAdapter
from nexus.core.agent import Agent, AgentConfig
from nexus.core.tools import create_builtin_tools


def _load_env_file() -> dict:
    """Load environment variables from .env file."""
    env_path = Path.home() / ".nexus" / ".env"
    env_vars = {}

    if env_path.exists():
        for line in env_path.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                env_vars[key.strip()] = value.strip()

    return env_vars


def _expand_api_key(api_key: str) -> str:
    """Expand API key, supporting ${VAR} and .env file."""
    if not api_key:
        return api_key

    if api_key.startswith("${") and api_key.endswith("}"):
        env_var = api_key[2:-1]
        api_key = os.environ.get(env_var, "")

        if not api_key:
            env_vars = _load_env_file()
            api_key = env_vars.get(env_var, "")

    return api_key


def run_agent(agent_name: str, prompt: str = None) -> None:
    """Run an agent."""
    if not prompt:
        prompt = input("Enter prompt: ")

    try:
        asyncio.run(_run_agent_async(agent_name, prompt))
    except KeyboardInterrupt:
        print("\n[Interrupted]")
        sys.exit(1)
    except Exception as e:
        print(f"[Error] {e}")
        sys.exit(1)


async def _run_agent_async(agent_name: str, prompt: str) -> None:
    """Run agent asynchronously."""
    import yaml

    print(f"[Running agent: {agent_name}]")
    print(f"[Prompt: {prompt}]")

    config_path = Path.home() / ".nexus" / "config" / "nexus.yaml"
    config = {"llm": {"provider": "ollama", "model": "llama3.2"}}

    if config_path.exists():
        with open(config_path) as f:
            config = yaml.safe_load(f) or config

    # CLI overrides via environment variables
    cli_provider = os.environ.get("NEXUS_CLI_PROVIDER", "")
    cli_model = os.environ.get("NEXUS_CLI_MODEL", "")

    llm_config = config.get("llm", {})
    provider = cli_provider or llm_config.get("provider", "ollama")
    model = cli_model or llm_config.get("model", "llama3.2")
    api_key = _expand_api_key(llm_config.get("api_key"))
    base_url = llm_config.get("base_url")

    # Validate api_key for cloud providers
    if provider in ("openai", "anthropic", "openai-compatible", "nvidia") and not api_key:
        # Try to load from environment
        env_key = f"{provider.upper()}_API_KEY"
        api_key = os.environ.get(env_key, "")
        if not api_key and provider == "nvidia":
            api_key = os.environ.get("NVIDIA_API_KEY", "")
        if not api_key:
            print(f"[Error] {provider} requires an API key")
            print(f"[Hint] Add 'api_key' to config or create ~/.nexus/.env")
            return

    # Default base_url for openai-compatible
    if provider == "openai-compatible" and not base_url:
        base_url = "https://integrate.api.nvidia.com/v1"

    print(f"[Provider: {provider}]")
    print(f"[Model: {model}]")
    if base_url:
        print(f"[Endpoint: {base_url}]")

    llm = _create_llm_adapter(provider, model, api_key, base_url)

    if not await llm.is_available():
        print(f"[Error] {provider} is not available")
        print(f"[Hint] For Ollama, run: ollama serve")
        return

    tool_registry = create_builtin_tools()
    tools = tool_registry.get_tools_json()

    # Disable tools for NVIDIA (may not support function calling)
    # tools = []

    agent_config = AgentConfig(
        system_prompt="You are a helpful AI assistant. Respond to the user's message.",
        tools=[],
    )

    print(f"[Tools available: {len(tools)}]")

    # Optional: Load skills
    skills_dir = Path.home() / ".nexus" / "skills"
    if skills_dir.exists():
        from nexus.core.skill_parser import SkillLoader, SkillParser

        parser = SkillParser()
        loader = SkillLoader(parser)
        loaded = loader.load_directory(skills_dir)
        if loaded:
            print(f"[Skills loaded: {loaded}]")

    # Optional: Checkpoint restore
    checkpoint_id = None
    restored_state = None
    checkpoint_config = config.get("checkpoint", {})
    if checkpoint_config.get("enabled", False):
        from nexus.core.checkpoint import CheckpointManager, CheckpointConfig

        ckpt_config = CheckpointConfig(
            enabled=True,
            storage_path=Path.home() / ".nexus" / "checkpoints",
        )
        checkpoint_manager = CheckpointManager(ckpt_config)
        restored_state = await checkpoint_manager.restore(agent_name)
        if restored_state:
            print(f"[Restored from checkpoint]")

    # Optional: Budget enforcement
    budget_config = config.get("budget", {})
    if budget_config.get("enabled", False):
        from nexus.efficiency.budget import BudgetEnforcer, BudgetConfig

        budget = BudgetEnforcer(
            BudgetConfig(
                max_cost_usd=budget_config.get("max_cost_usd", 10.0),
            )
        )
        print(f"[Budget: ${budget_config.get('max_cost_usd', 10.0)} limit]")

    # Optional: Rate limiting
    rate_limit_config = config.get("efficiency", {}).get("rate_limit", {})
    if rate_limit_config.get("enabled", False):
        from nexus.efficiency.rate_limiter import RateLimiter, RateLimitConfig

        limiter = RateLimiter(
            RateLimitConfig(
                max_rpm=rate_limit_config.get("max_rpm", 60),
            )
        )
        print(f"[Rate limit: {rate_limit_config.get('max_rpm', 60)} RPM]")

    agent = Agent(
        llm_port=llm,
        name=agent_name,
        config=agent_config,
        tool_registry=tool_registry,
    )

    if checkpoint_config.get("enabled", False) and restored_state:
        await agent.loop.load_state_dict(restored_state)

    print("[Thinking...]")

    try:
        response = await agent.chat(prompt)
    except Exception as e:
        print(f"[Error during chat: {e}]")
        response = str(e)

    print(f"\n[Response]")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print(response)

    # Cleanup
    await llm.close()


def _create_llm_adapter(provider: str, model: str, api_key: str = None, base_url: str = None):
    """Create LLM adapter based on provider."""
    if provider == "openai":
        return OpenAIAdapter(
            api_key=api_key,
            base_url=base_url,
            model=model,
        )
    elif provider == "anthropic":
        return AnthropicAdapter(
            api_key=api_key,
            model=model,
        )
    elif provider == "ollama":
        return OllamaAdapter(
            base_url=base_url or "http://localhost:11434",
            model=model,
        )
    elif provider in (
        "openai-compatible",
        "nvidia",
        "moonshot",
        "together",
        "cohere",
        "mistral",
        "google",
    ):
        # Use OpenAICompatibleAdapter for most providers
        return OpenAICompatibleAdapter(
            api_key=api_key or "dummy",
            base_url=base_url or _get_default_base_url(provider),
            model=model,
        )
    else:
        raise ValueError(f"Unknown provider: {provider}")


def _get_default_base_url(provider: str) -> str:
    """Get default base URL for provider."""
    urls = {
        "nvidia": "https://integrate.api.nvidia.com/v1",
        "moonshot": "https://api.moonshot.cn/v1",
        "together": "https://api.together.xyz/v1",
        "cohere": "https://api.cohere.com/v1",
        "mistral": "https://api.mistral.ai/v1",
        "google": "https://generativelanguage.googleapis.com/v1beta",
    }
    return urls.get(provider, "http://localhost:8000/v1")
