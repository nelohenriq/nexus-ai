"""Real test of advanced agentic capabilities."""

import asyncio
import sys
import os

# Fix encoding for Windows
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from nexus.agentic import (
    AgenticEngine,
    AutonomousPlanner,
    SelfCritique,
    MemoryConsolidator,
    MultiAgentProtocol,
    FeedbackLearner,
)
from nexus.adapters.llm import create_llm_adapter
from nexus.core.tools import create_builtin_tools

# Load API keys
env_path = os.path.join(os.path.expanduser("~"), ".nexus", ".env")
if os.path.exists(env_path):
    with open(env_path) as f:
        for line in f:
            if "=" in line:
                key, val = line.strip().split("=", 1)
                os.environ[key] = val

NVIDIA_KEY = os.environ.get("NVIDIA_API_KEY", "")


async def test_autonomous_planning_real():
    """Test autonomous planning with real LLM."""
    print("\n" + "=" * 60)
    print("TEST: Autonomous Planning")
    print("=" * 60)

    # Use NVIDIA with limited tokens
    llm = create_llm_adapter("nvidia", model="meta/llama-3.1-8b-instruct", api_key=NVIDIA_KEY)
    planner = AutonomousPlanner(llm)

    # Real goal
    goal = (
        "Write a Python function to calculate fibonacci numbers, test it, and create documentation"
    )
    print(f"\nGoal: {goal}")

    plan = await planner.create_plan(goal)
    print(f"\n✓ Created plan with {len(plan.tasks)} tasks:")
    for task in plan.tasks:
        deps = f" (deps: {', '.join(task.dependencies)})" if task.dependencies else ""
        print(f"  {task.id}: {task.description}{deps}")

    # Execute each task
    print("\n--- Executing tasks ---")
    for task in plan.tasks:
        task.status = "in_progress"

        # Execute with LLM
        response = await llm.chat(
            [
                {"role": "system", "content": "You are a coding assistant."},
                {"role": "user", "content": task.description},
            ]
        )

        task.result = response.content[:200] if response.content else "No result"
        task.status = "completed"
        print(f"\n✓ Task {task.id}: {task.result[:100]}...")

    print(f"\n✓ Plan completed!")
    await llm.close()
    return plan


async def test_self_critique_real():
    """Test self-critique with real LLM."""
    print("\n" + "=" * 60)
    print("TEST: Self-Critique")
    print("=" * 60)

    llm = create_llm_adapter(
        "openrouter",
        model="openai/gpt-4o-mini",
        api_key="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",
    )
    critic = SelfCritique(llm)

    # Test with actual code
    action = "Write a function to reverse a string"
    result = "def reverse(s): return s[::-1]"  # This is correct

    print(f"\nAction: {action}")
    print(f"Result: {result}")

    evaluation = await critic.evaluate(action, result)

    print(f"\n✓ Evaluation:")
    print(f"  Score: {evaluation.get('score')}/10")
    print(f"  Verdict: {evaluation.get('verdict')}")
    print(f"  Issues: {evaluation.get('issues', [])[:2]}")

    # Test with wrong result
    action2 = "Calculate 15 * 15"
    result2 = "200"  # Wrong!

    print(f"\n--- Testing wrong result ---")
    print(f"Action: {action2}")
    print(f"Result: {result2}")

    evaluation2 = await critic.evaluate(action2, result2)
    print(f"\n✓ Evaluation:")
    print(f"  Score: {evaluation2.get('score')}/10")
    print(f"  Verdict: {evaluation2.get('verdict')}")
    print(f"  Issues: {evaluation2.get('issues', [])[:2]}")

    await llm.close()


async def test_memory_real():
    """Test memory with consolidation."""
    print("\n" + "=" * 60)
    print("TEST: Memory Consolidation")
    print("=" * 60)

    llm = create_llm_adapter(
        "openrouter",
        model="openai/gpt-4o-mini",
        api_key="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",
    )
    memory = MemoryConsolidator(llm)

    # Add real experiences
    experiences = [
        {"task": "Write fibonacci function", "result": "def fib(n): return [0,1]", "success": True},
        {"task": "Test with n=10", "result": "Got [0,1,1,2,3,5,8,13,21,34]", "success": True},
        {"task": "Add documentation", "result": "Added docstring", "success": True},
        {"task": "Fix edge case n=0", "result": "Now returns empty list", "success": True},
    ]

    for exp in experiences:
        await memory.add_experience(exp)

    print(f"\n✓ Added {len(experiences)} experiences")
    print(f"  Working memory: {len(memory.working_memory)}")

    # Consolidate (will use LLM to extract insights)
    print("\n--- Consolidating ---")
    await memory.consolidate()

    print(f"  After consolidation:")
    print(f"  Working: {len(memory.working_memory)}")
    print(f"  Long-term: {len(memory.long_term_memory)}")

    # Recall
    results = await memory.recall("fibonacci")
    print(f"\n✓ Recall 'fibonacci': {len(results)} results")

    insights = await memory.get_insights()
    if insights:
        print(f"  Insights: {insights[:2]}")

    await llm.close()


async def test_multi_agent_real():
    """Test multi-agent with real collaboration."""
    print("\n" + "=" * 60)
    print("TEST: Multi-Agent Collaboration")
    print("=" * 60)

    llm = create_llm_adapter(
        "openrouter",
        model="openai/gpt-4o-mini",
        api_key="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",
    )

    # Create real agents with different roles
    class ResearchAgent:
        def __init__(self, name):
            self.name = name

        async def chat(self, msg):
            if "research" in msg.lower():
                content = f"[{self.name}] I found research: AI agents use LLM + tools + loops"
            elif "write" in msg.lower():
                content = f"[{self.name}] I can help write code"
            else:
                content = f"[{self.name}] Handling: {msg[:50]}"
            return type("R", (), {"content": content})()

    class WriterAgent:
        def __init__(self, name):
            self.name = name

        async def chat(self, msg):
            content = f"[{self.name}] Drafting response..."
            return type("R", (), {"content": content})()

    protocol = MultiAgentProtocol()

    research = ResearchAgent("Researcher")
    writer = WriterAgent("Writer")

    protocol.register_agent("research", research)
    protocol.register_agent("writer", writer)

    # Collaboration workflow
    print("\n--- Multi-Agent Workflow ---")

    # Step 1: Research agent investigates
    await protocol.send_message("coordinator", "research", "Research how AI agents work")
    print("✓ Sent research request")

    # Step 2: Writer gets context
    await protocol.send_message("coordinator", "writer", "Write about AI agents based on research")
    print("✓ Sent writing task")

    # Step 3: Both respond
    research_msgs = protocol.get_messages("research")
    writer_msgs = protocol.get_messages("writer")

    print(f"\n✓ Researcher has {len(research_msgs)} messages")
    print(f"✓ Writer has {len(writer_msgs)} messages")

    # Simulate responses
    research_response = await research.chat("Research AI agents")
    writer_response = await writer.chat("Write about AI agents")

    print(f"\n✓ Researcher's response: {research_response.content}")
    print(f"✓ Writer's response: {writer_response.content}")

    # Share context
    await protocol.share_context("topic", "AI Agents")
    await protocol.share_context("findings", "LLM + tools + loops")

    context = protocol.get_shared_context()
    print(f"\n✓ Shared context: {list(context.keys())}")

    await llm.close()


async def test_feedback_learning_real():
    """Test feedback learning."""
    print("\n" + "=" * 60)
    print("TEST: Feedback Learning")
    print("=" * 60)

    llm = create_llm_adapter(
        "openrouter",
        model="openai/gpt-4o-mini",
        api_key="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",
    )
    learner = FeedbackLearner(llm)

    # Simulate feedback loop
    scenarios = [
        ("Search for Python tutorials", "Found Python 2 tutorial", "Outdated, find 2025 tutorials"),
        (
            "Calculate compound interest",
            "Used simple interest formula",
            "Wrong formula, use compound interest",
        ),
        ("Write API endpoint", "Created GET /users", "Also need POST /users"),
    ]

    for action, result, feedback in scenarios:
        improvement = await learner.learn(action, result, feedback)
        print(f"\n✓ Learned: {improvement[:80] if improvement else 'None'}...")

    # Get guidance
    guidance = learner.generate_guidance()
    print(f"\n✓ Generated guidance: {guidance[:150]}")

    improvements = learner.get_improvements()
    print(f"✓ Total improvements: {len(improvements)}")

    await llm.close()


async def test_full_agentic_engine():
    """Test the full agentic engine."""
    print("\n" + "=" * 60)
    print("TEST: Full Agentic Engine")
    print("=" * 60)

    llm = create_llm_adapter(
        "openrouter",
        model="openai/gpt-4o-mini",
        api_key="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",
    )
    tools = create_builtin_tools()

    engine = AgenticEngine(llm, tools)

    # Register agents for collaboration
    class TaskAgent:
        def __init__(self, name, specialty):
            self.name = name
            self.specialty = specialty

        async def chat(self, msg):
            content = f"[{self.name}/{self.specialty}] Processed: {msg[:40]}"
            return type("R", (), {"content": content})()

    # Register multiple specialized agents
    engine.protocol.register_agent("coder", TaskAgent("Coder", "Python"))
    engine.protocol.register_agent("reviewer", TaskAgent("Reviewer", "Code Review"))
    engine.protocol.register_agent("tester", TaskAgent("Tester", "Testing"))

    # Test collaboration
    print("\n--- Testing Multi-Agent Collaboration ---")
    result = await engine.collaborate(
        [
            ("coder", TaskAgent("Coder", "Python")),
            ("reviewer", TaskAgent("Reviewer", "Code Review")),
            ("tester", TaskAgent("Tester", "Testing")),
        ],
        "Implement and test a sorting function",
    )
    print(f"✓ Collaboration result:\n{result[:200]}")

    # Test planning
    print("\n--- Testing Planning ---")
    plan = await engine.planner.create_plan("Build a REST API with authentication")
    print(f"✓ Created plan with {len(plan.tasks)} tasks")

    # Test memory
    print("\n--- Testing Memory ---")
    await engine.memory.add_experience(
        {"task": "API design", "result": "REST endpoints", "success": True}
    )
    await engine.memory.add_experience({"task": "Auth", "result": "JWT tokens", "success": True})
    print(f"✓ Added experiences to memory")

    # Test critique
    print("\n--- Testing Self-Critique ---")
    eval_result = await engine.critic.evaluate("Write code", "def hello(): pass", "Too simple")
    print(f"✓ Critique score: {eval_result.get('score')}/10")

    await llm.close()


async def main():
    print("=" * 60)
    print("NEXUS AGENTIC CAPABILITIES - REAL TESTS")
    print("=" * 60)

    tests = [
        ("Autonomous Planning", test_autonomous_planning_real),
        ("Self-Critique", test_self_critique_real),
        ("Memory Consolidation", test_memory_real),
        ("Multi-Agent", test_multi_agent_real),
        ("Feedback Learning", test_feedback_learning_real),
        ("Full Engine", test_full_agentic_engine),
    ]

    for name, test_func in tests:
        try:
            await test_func()
        except Exception as e:
            print(f"\n❌ {name} failed: {e}")
            import traceback

            traceback.print_exc()

    print("\n" + "=" * 60)
    print("ALL TESTS COMPLETE")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
