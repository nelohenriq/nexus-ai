"""Demo showcasing advanced agentic capabilities."""

import asyncio
from nexus.agentic import (
    AgenticEngine,
    AutonomousPlanner,
    SelfCritique,
    MemoryConsolidator,
    MultiAgentProtocol,
    FeedbackLearner,
)
from nexus.adapters.llm import create_llm_adapter
from nexus.adapters.memory import SQLiteAdapter
from nexus.core.memory import MemoryManager
from nexus.core.tools import create_builtin_tools
import os


async def demo_autonomous_planning():
    """Demo autonomous planning."""
    print("\n" + "=" * 60)
    print("AUTONOMOUS PLANNING DEMO")
    print("=" * 60)

    # Use OpenRouter for better compatibility
    llm = create_llm_adapter(
        "openrouter",
        model="openai/gpt-4o-mini",
        api_key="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",
    )
    planner = AutonomousPlanner(llm)

    goal = "Research the latest developments in AI agents and create a summary report"
    print(f"\nGoal: {goal}")

    plan = await planner.create_plan(goal)
    print(f"\nCreated plan with {len(plan.tasks)} tasks:")
    for task in plan.tasks:
        deps = f" (depends on: {', '.join(task.dependencies)})" if task.dependencies else ""
        print(f"  - {task.id}: {task.description}{deps}")

    await llm.close()


async def demo_self_critique():
    """Demo self-critique."""
    print("\n" + "=" * 60)
    print("SELF-CRITERIA DEMO")
    print("=" * 60)

    llm = create_llm_adapter(
        "openrouter",
        model="openai/gpt-4o-mini",
        api_key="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",
    )
    critic = SelfCritique(llm)

    action = "Calculate 2 + 2"
    result = "5"  # Wrong answer!
    context = "Basic math task"

    print(f"\nAction: {action}")
    print(f"Result: {result}")

    evaluation = await critic.evaluate(action, result, context)
    print(f"\nEvaluation:")
    print(f"  Score: {evaluation.get('score')}/10")
    print(f"  Verdict: {evaluation.get('verdict')}")
    print(f"  Issues: {evaluation.get('issues', [])}")
    print(f"  Improvements: {evaluation.get('improvements', [])}")

    await llm.close()


async def demo_memory():
    """Demo memory consolidation."""
    print("\n" + "=" * 60)
    print("MEMORY CONSOLIDATION DEMO")
    print("=" * 60)

    llm = create_llm_adapter(
        "openrouter",
        model="openai/gpt-4o-mini",
        api_key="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",
    )
    memory = MemoryConsolidator(llm)

    # Add experiences
    experiences = [
        {"task": "Calculate", "result": "2+2=4", "success": True},
        {"task": "Search", "result": "Found info", "success": True},
        {"task": "Read file", "result": "Error - file not found", "success": False},
    ]

    for exp in experiences:
        await memory.add_experience(exp)

    print(f"Added {len(experiences)} experiences to working memory")
    print(f"Working memory: {len(memory.working_memory)} items")
    print(f"Long-term memory: {len(memory.long_term_memory)} items")

    # Consolidate
    await memory.consolidate()
    print(f"\nAfter consolidation:")
    print(f"Working memory: {len(memory.working_memory)} items")
    print(f"Long-term memory: {len(memory.long_term_memory)} items")

    # Recall
    results = await memory.recall("file")
    print(f"\nRecall 'file': {len(results)} results")

    insights = await memory.get_insights()
    print(f"Insights: {insights[:2] if insights else 'None'}")

    await llm.close()


async def demo_multi_agent():
    """Demo multi-agent collaboration."""
    print("\n" + "=" * 60)
    print("MULTI-AGENT COLLABORATION DEMO")
    print("=" * 60)

    protocol = MultiAgentProtocol()

    # Mock agents
    class MockAgent:
        def __init__(self, name):
            self.name = name

        async def chat(self, msg):
            return type("R", (), {"content": f"{self.name} response to: {msg[:50]}"})()

    agents = [
        ("planner", MockAgent("Planner")),
        ("researcher", MockAgent("Researcher")),
        ("writer", MockAgent("Writer")),
    ]

    for agent_id, agent in agents:
        protocol.register_agent(agent_id, agent)

    # Send message
    await protocol.send_message("planner", "researcher", "Find info about AI")
    print("Sent message: planner -> researcher")

    # Broadcast
    await protocol.broadcast("planner", "New task received")
    print("Broadcast: planner -> all")

    # Share context
    await protocol.share_context("goal", "Create AI report")
    context = protocol.get_shared_context()
    print(f"Shared context: {context}")


async def demo_feedback_learning():
    """Demo feedback learning."""
    print("\n" + "=" * 60)
    print("FEEDBACK LEARNING DEMO")
    print("=" * 60)

    llm = create_llm_adapter(
        "openrouter",
        model="openai/gpt-4o-mini",
        api_key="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",
    )
    learner = FeedbackLearner(llm)

    # Simulate feedback
    action = "Search for AI news"
    result = "Found some articles about GPT-5"
    feedback = "Results are too old, focus on 2026 news"

    improvement = await learner.learn(action, result, feedback)
    print(f"\nAction: {action}")
    print(f"Result: {result}")
    print(f"Feedback: {feedback}")
    print(f"Improvement: {improvement}")

    # Get guidance
    guidance = learner.generate_guidance()
    print(f"\nGenerated guidance: {guidance}")

    await llm.close()


async def demo_full_agentic():
    """Demo full agentic engine."""
    print("\n" + "=" * 60)
    print("FULL AGENTIC ENGINE DEMO")
    print("=" * 60)

    llm = create_llm_adapter(
        "openrouter",
        model="openai/gpt-4o-mini",
        api_key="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",
    )
    tools = create_builtin_tools()

    engine = AgenticEngine(llm, tools)

    # Register mock agents for collaboration demo
    class MockAgent:
        def __init__(self, name):
            self.name = name

        async def chat(self, msg):
            await asyncio.sleep(0.1)
            return type("R", (), {"content": f"{self.name} handled: {msg[:30]}"})()

    engine.protocol.register_agent("alpha", MockAgent("Alpha"))
    engine.protocol.register_agent("beta", MockAgent("Beta"))

    # Run autonomous task
    goal = "Create a Python script that calculates compound interest"
    print(f"\nRunning autonomous goal: {goal}")

    # Just show the planning part (full run would take too long)
    plan = await engine.planner.create_plan(goal)
    print(f"Created plan with {len(plan.tasks)} tasks")
    for t in plan.tasks:
        print(f"  - {t.id}: {t.description}")

    # Multi-agent collaboration
    result = await engine.collaborate(
        [("alpha", MockAgent("Alpha")), ("beta", MockAgent("Beta"))], "Write code"
    )
    print(f"\nCollaboration result:\n{result}")

    await llm.close()


async def main():
    print("=" * 60)
    print("NEXUS ADVANCED AGENTIC CAPABILITIES DEMO")
    print("=" * 60)

    try:
        await demo_autonomous_planning()
    except Exception as e:
        print(f"Demo 1 error: {e}")

    try:
        await demo_self_critique()
    except Exception as e:
        print(f"Demo 2 error: {e}")

    try:
        await demo_memory()
    except Exception as e:
        print(f"Demo 3 error: {e}")

    try:
        await demo_multi_agent()
    except Exception as e:
        print(f"Demo 4 error: {e}")

    try:
        await demo_feedback_learning()
    except Exception as e:
        print(f"Demo 5 error: {e}")

    try:
        await demo_full_agentic()
    except Exception as e:
        print(f"Demo 6 error: {e}")

    print("\n" + "=" * 60)
    print("ALL DEMOS COMPLETE")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
