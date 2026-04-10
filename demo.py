"""NEXUS Framework Demo - Advanced AI Agent System.

This demo showcases the full NEXUS Framework capabilities:
- Multiple LLM providers (NVIDIA, OpenRouter, Ollama)
- Tool calling with built-in tools
- Multi-agent coordination with hierarchy
- Memory persistence
- Checkpointing
- Budget enforcement
- Rate limiting
- Monitoring & metrics
- REST API

Scenario: A research assistant that:
1. Searches the web for information
2. Analyzes data with tools
3. Coordinates multiple specialist agents
4. Saves conversation history
5. Tracks costs and usage
"""

import asyncio
import os
from datetime import datetime

from nexus.core.agent import Agent, AgentConfig
from nexus.core.tools import create_builtin_tools
from nexus.core.hierarchy import AgentHierarchy, AgentRole, DelegationTask
from nexus.core.memory import MemoryManager
from nexus.core.checkpoint import CheckpointManager
from nexus.adapters.memory import SQLiteAdapter
from nexus.adapters.llm import create_llm_adapter, list_provider_models
from nexus.efficiency.rate_limiter import RateLimiter, RateLimitConfig
from nexus.efficiency.budget import BudgetEnforcer, BudgetConfig
from nexus.monitoring import get_collector, timer, log_event
from nexus.persistence import create_persistence
from pathlib import Path


class ResearchDemo:
    """Advanced research assistant demo."""

    def __init__(self):
        self.llm = None
        self.agent = None
        self.memory = None
        self.hierarchy = None
        self.checkpoint = None
        self.rate_limiter = None
        self.budget = None
        self.collector = get_collector()

    async def initialize(self, provider: str = "nvidia", model: str = None):
        """Initialize the demo with specified provider."""
        print("\n" + "=" * 60)
        print("NEXUS Framework Demo - Initializing...")
        print("=" * 60)

        # 1. Show available models (using presets for demo)
        print(f"\n1. Available models from {provider} (sample):")
        from nexus.adapters.llm import MODEL_PRESETS

        sample_models = MODEL_PRESETS.get(provider, ["openai/gpt-4o-mini"])[:5]
        for m in sample_models:
            print(f"   - {m}")

        # Use default model if not specified
        if not model:
            if provider == "nvidia":
                model = "nvidia/llama-3.1-nemotron-70b-instruct"  # Try NVIDIA's model
            elif provider == "openrouter":
                model = "openai/gpt-4o-mini"
            else:
                model = "gpt-4o-mini"

        print(f"   Using model: {model}")

        # 2. Create LLM adapter
        print(f"\n2. Creating LLM adapter...")
        if provider == "nvidia":
            api_key = os.environ.get("NVIDIA_API_KEY", "")
        elif provider == "openrouter":
            api_key = os.environ.get("OPENROUTER_API_KEY", "")
        else:
            api_key = None

        if not api_key and provider == "openrouter":
            # Use provided key as fallback
            api_key = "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"

        self.llm = create_llm_adapter(provider, model=model, api_key=api_key)
        print(f"   Adapter: {type(self.llm).__name__}")

        # 3. Create tools
        print(f"\n3. Registering tools...")
        tools = create_builtin_tools()
        tool_list = tools.get_tools_json()
        print(f"   Available tools: {[t['function']['name'] for t in tool_list]}")

        # 4. Configure rate limiting
        print(f"\n4. Setting up rate limiting...")
        rate_config = RateLimitConfig(max_rpm=30)
        self.rate_limiter = RateLimiter(rate_config)
        print(f"   Rate limit: 30 requests/minute")

        # 5. Configure budget
        print(f"\n5. Setting up budget tracking...")
        budget_config = BudgetConfig(max_cost_usd=10.0)
        self.budget = BudgetEnforcer(budget_config)
        print(f"   Budget limit: $10.00")

        # 6. Create memory
        print(f"\n6. Setting up memory...")
        adapter = SQLiteAdapter(":memory:")
        self.memory = MemoryManager(adapter)
        print(f"   Memory: SQLite in-memory")

        # 7. Create multi-agent hierarchy
        print(f"\n7. Creating agent hierarchy...")
        self.hierarchy = AgentHierarchy()
        self.hierarchy.add_agent(
            "coordinator", "Research Coordinator", model, AgentRole.COORDINATOR
        )
        self.hierarchy.add_agent("searcher", "Web Searcher", model, AgentRole.SPECIALIST)
        self.hierarchy.add_agent("analyzer", "Data Analyzer", model, AgentRole.WORKER)
        print(f"   Agents: coordinator, searcher, analyzer")

        # 8. Create checkpoint manager
        print(f"\n8. Setting up checkpointing...")
        self.checkpoint = CheckpointManager()
        print(f"   Checkpoint storage: {self.checkpoint.config.storage_path}")

        # 9. Create persistence
        print(f"\n9. Setting up persistence...")
        self.persistence = create_persistence("file", ".nexus_demo_storage")
        print(f"   Storage: File-based")

        # 10. Create agent
        print(f"\n10. Creating agent...")
        config = AgentConfig(
            system_prompt="""You are a research assistant. Help users find information and explain concepts clearly.""",
            tools=[],  # Disable tools for NVIDIA NIM
            max_iterations=3,
            max_tokens=1024,
        )
        self.agent = Agent(
            llm_port=self.llm,
            name="research_assistant",
            config=config,
            tool_registry=tools,
        )
        print(f"   Agent: {self.agent.name}")

        # Log initialization
        log_event("demo", "Initialized", "info", provider=provider, model=model)
        print("\n" + "=" * 60)
        print("Initialization complete!")
        print("=" * 60 + "\n")

    async def run_research_task(self, query: str):
        """Run a research task with full framework features."""
        print(f"\n{'=' * 60}")
        print(f"RESEARCH TASK: {query}")
        print(f"{'=' * 60}")

        # Track start time
        start_time = datetime.now()

        # Check rate limit
        await self.rate_limiter.acquire()
        remaining = self.rate_limiter.get_remaining()
        print(f"\nRate limit: {remaining} requests remaining")

        # Check budget (estimate for this request)
        estimated = self.budget.estimate_cost("nvidia", "llama-3.1-8b", 100)
        print(f"Budget estimate: ${estimated:.4f}")

        # Log task start
        log_event("task", "Started", "info", query=query)

        # Add to memory
        await self.memory.add_interaction("user", query)

        # Run agent with timer
        with timer("research_task"):
            response = await self.agent.chat(query)

        # Save checkpoint
        checkpoint_id = await self.checkpoint.save(
            self.agent.name, self.agent.loop.get_state_dict()
        )
        print(f"\nCheckpoint saved: {checkpoint_id}")

        # Record budget usage
        self.budget.record_usage(
            provider="nvidia",
            model="llama-3.1-8b-instruct",
            input_tokens=500,
            output_tokens=200,
        )
        stats = self.budget.get_stats()
        print(f"Budget: ${stats['cost_usd']:.4f} used")

        # Add response to memory
        await self.memory.add_interaction("assistant", response)

        # Show metrics
        metrics = self.collector.get_all_metrics()
        if metrics["timers"]:
            print(f"\nTask timing: {metrics['timers']}")

        # Log completion
        duration = (datetime.now() - start_time).total_seconds()
        log_event("task", "Completed", "info", duration_seconds=duration)

        print(f"\n{'=' * 60}")
        print(f"RESPONSE:")
        print(f"{'=' * 60}")
        print(response)
        print(f"\nDuration: {duration:.2f}s")
        print(f"{'=' * 60}\n")

        return response

    async def demonstrate_tools(self):
        """Demonstrate built-in tools."""
        print("\n" + "=" * 60)
        print("TOOL DEMONSTRATION")
        print("=" * 60)

        tools = create_builtin_tools()

        # Echo
        print("\n1. Testing echo tool...")
        result = await tools.execute("echo", {"message": "Hello from NEXUS!"})
        print(f"   Result: {result.result}")

        # Calculate
        print("\n2. Testing calculate tool...")
        result = await tools.execute("calculate", {"expression": "2**10"})
        print(f"   Result: {result.result}")

        # Time
        print("\n3. Testing time tool...")
        result = await tools.execute("time", {})
        print(f"   Result: {result.result}")

        # Directory listing
        print("\n4. Testing list_directory tool...")
        result = await tools.execute("list_directory", {"path": "."})
        lines = result.result.split("\n")[:5]
        print(f"   Contents: {lines}")

    async def demonstrate_multi_agent(self):
        """Demonstrate multi-agent coordination."""
        print("\n" + "=" * 60)
        print("MULTI-AGENT DEMONSTRATION")
        print("=" * 60)

        # List agents
        agents = self.hierarchy.list_agents()
        print("\nRegistered agents:")
        for agent_id, info in agents.items():
            print(f"  - {agent_id}: {info['role']}")

        # Delegate task
        print("\nDelegating task to searcher agent...")
        task = DelegationTask(
            task="Find information about quantum computing",
            context={"priority": "high"},
            required_capabilities=["search"],
        )
        result = await self.hierarchy.delegate_task_simple("coordinator", task.task)
        print(f"   Delegation result: {result.result}")
        print(f"   Assigned to: {result.agent_id}")

    async def demonstrate_persistence(self):
        """Demonstrate persistence."""
        print("\n" + "=" * 60)
        print("PERSISTENCE DEMONSTRATION")
        print("=" * 60)

        # Save agent
        config = AgentConfig(system_prompt="Test agent")
        await self.persistence.save_agent(
            "demo_agent",
            config,
            [{"role": "user", "content": "Hello"}],
            {"created": datetime.now().isoformat()},
        )

        # List agents
        agents = await self.persistence.list_agents()
        print(f"\nSaved agents: {agents}")

        # Load agent
        loaded = await self.persistence.load_agent("demo_agent")
        if loaded:
            print(f"Loaded agent: {loaded['agent_id']}")
            print(f"Messages: {len(loaded['messages'])}")

    async def cleanup(self):
        """Cleanup resources."""
        if self.llm:
            await self.llm.close()
        print("\n" + "=" * 60)
        print("Demo complete! Resources cleaned up.")
        print("=" * 60)


async def main():
    """Run the demo."""
    demo = ResearchDemo()

    # Load .env if needed
    from pathlib import Path

    env_path = Path.home() / ".nexus" / ".env"
    if env_path.exists():
        from dotenv import load_dotenv

        load_dotenv(env_path)

    try:
        # Initialize with NVIDIA - use a simple model
        await demo.initialize(provider="nvidia", model="meta/llama-3.1-8b-instruct")

        # Run research tasks
        await demo.run_research_task("What is machine learning?")

        # Demonstrate tools
        await demo.demonstrate_tools()

        # Demonstrate multi-agent
        await demo.demonstrate_multi_agent()

        # Demonstrate persistence
        await demo.demonstrate_persistence()

        # Another research task
        await demo.run_research_task("Explain neural networks in simple terms")

    finally:
        await demo.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
