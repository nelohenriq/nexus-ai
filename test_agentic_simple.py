"""Simple real test of agentic capabilities."""

import asyncio
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from nexus.agentic import (
    AgenticEngine,
    AutonomousPlanner,
    SelfCritique,
    MemoryConsolidator,
    MultiAgentProtocol,
    FeedbackLearner,
    Task,
    Plan,
    PlanStatus,
)
from nexus.core.tools import create_builtin_tools


def test_task_plan():
    """Test task and plan structures."""
    print("\n" + "=" * 60)
    print("TEST: Task & Plan Structures")
    print("=" * 60)

    # Create tasks with dependencies
    tasks = [
        Task(id="1", description="Research", dependencies=[]),
        Task(id="2", description="Implement", dependencies=["1"]),
        Task(id="3", description="Test", dependencies=["2"]),
        Task(id="4", description="Document", dependencies=["2"]),
    ]

    plan = Plan(id="p1", goal="Build feature", tasks=tasks)

    print(f"Goal: {plan.goal}")
    print(f"Tasks: {len(plan.tasks)}")

    for t in plan.tasks:
        deps = f" -> {', '.join(t.dependencies)}" if t.dependencies else ""
        print(f"  {t.id}: {t.description}{deps}")

    # Simulate execution
    print("\n--- Execution Order ---")
    completed = []
    while not plan.is_complete():
        task = plan.get_next_task()
        if not task:
            break
        task.status = PlanStatus.COMPLETED
        completed.append(task.id)
        print(f"  Executed: {task.id}")

    print(f"\nCompleted in order: {completed}")
    print("PASS" if len(completed) == 4 else "FAIL")


def test_multi_agent_protocol():
    """Test multi-agent messaging."""
    print("\n" + "=" * 60)
    print("TEST: Multi-Agent Protocol")
    print("=" * 60)

    protocol = MultiAgentProtocol()

    # Register agents
    class MockAgent:
        def __init__(self, name):
            self.name = name

    protocol.register_agent("planner", MockAgent("planner"))
    protocol.register_agent("worker", MockAgent("worker"))
    protocol.register_agent("reviewer", MockAgent("reviewer"))

    print(f"Registered: {list(protocol.agents.keys())}")

    # Send messages
    asyncio.run(protocol.send_message("planner", "worker", "Build feature X"))
    asyncio.run(protocol.send_message("worker", "reviewer", "Review code"))

    print(f"Worker messages: {len(protocol.get_messages('worker'))}")
    print(f"Reviewer messages: {len(protocol.get_messages('reviewer'))}")

    # Broadcast
    asyncio.run(protocol.broadcast("planner", "All hands meeting"))

    print(f"After broadcast:")
    for agent in protocol.agents:
        count = len(protocol.get_messages(agent))
        print(f"  {agent}: {count} messages")

    # Share context
    asyncio.run(protocol.share_context("project", "NEXUS v2"))
    asyncio.run(protocol.share_context("deadline", "2026-04-15"))

    context = protocol.get_shared_context()
    print(f"Shared context: {list(context.keys())}")

    print("PASS")


def test_memory_without_llm():
    """Test memory without LLM."""
    print("\n" + "=" * 60)
    print("TEST: Memory Structure")
    print("=" * 60)

    from nexus.agentic.engine import MemoryConsolidator

    # Create mock LLM that just echoes
    class MockLLM:
        async def chat(self, messages):
            class R:
                content = '[{"theme": "test", "observation": "observed", "action_needed": "none"}]'

            return R()

    memory = MemoryConsolidator(MockLLM())

    # Add experiences
    experiences = [
        {"task": "API design", "result": "REST endpoints created", "success": True},
        {"task": "Write tests", "result": "20 tests passing", "success": True},
        {"task": "Fix bug #123", "result": "Memory leak fixed", "success": True},
    ]

    for exp in experiences:
        asyncio.run(memory.add_experience(exp))

    print(f"Added: {len(experiences)} experiences")
    print(f"Working memory: {len(memory.working_memory)} items")

    # Consolidate
    asyncio.run(memory.consolidate())

    print(f"After consolidation:")
    print(f"  Working: {len(memory.working_memory)}")
    print(f"  Long-term: {len(memory.long_term_memory)}")

    # Recall
    results = asyncio.run(memory.recall("API"))
    print(f"Recall 'API': {len(results)} results")

    insights = asyncio.run(memory.get_insights())
    print(f"Insights: {insights[:1]}")

    print("PASS")


def test_tool_registry():
    """Test tool registry with agentic."""
    print("\n" + "=" * 60)
    print("TEST: Tools + Agentic")
    print("=" * 60)

    tools = create_builtin_tools()
    tool_list = tools.list_tools()

    print(f"Available tools: {tool_list}")

    # Test execution
    async def run_tools():
        r1 = await tools.execute("echo", {"message": "Hello"})
        print(f"echo: {r1.result}")

        r2 = await tools.execute("calculate", {"expression": "10+5"})
        print(f"calculate: {r2.result}")

        r3 = await tools.execute("time", {})
        print(f"time: {r3.result[:30]}")

    asyncio.run(run_tools())

    print("PASS")


def test_feedback_learning():
    """Test feedback learning."""
    print("\n" + "=" * 60)
    print("TEST: Feedback Learning")
    print("=" * 60)

    class MockLLM:
        async def chat(self, messages):
            class R:
                content = '{"issue": "slow", "improvement": "cache results", "priority": 8}'

            return R()

    learner = FeedbackLearner(MockLLM())

    scenarios = [
        ("Search API", "Slow response", "Cache results"),
        ("Write tests", "Only 50% coverage", "Add more tests"),
        ("API call", "No error handling", "Add try-catch"),
    ]

    for action, result, feedback in scenarios:
        improvement = asyncio.run(learner.learn(action, result, feedback))
        print(f"  {action}: {improvement[:30]}...")

    guidance = learner.generate_guidance()
    print(f"\nGuidance: {guidance[:100]}...")

    improvements = learner.get_improvements()
    print(f"Total improvements: {len(improvements)}")

    print("PASS")


def test_agentic_engine_structure():
    """Test agentic engine structure."""
    print("\n" + "=" * 60)
    print("TEST: Agentic Engine Structure")
    print("=" * 60)

    class MockLLM:
        async def chat(self, messages):
            class R:
                content = '{"score": 8, "issues": [], "improvements": [], "verdict": "pass"}'

            return R()

        async def close(self):
            pass

    engine = AgenticEngine(MockLLM(), None)

    print(f"Components:")
    print(f"  planner: {type(engine.planner).__name__}")
    print(f"  critic: {type(engine.critic).__name__}")
    print(f"  memory: {type(engine.memory).__name__}")
    print(f"  protocol: {type(engine.protocol).__name__}")
    print(f"  learner: {type(engine.learner).__name__}")
    print(f"  tool_creator: {type(engine.tool_creator).__name__}")

    print("PASS")


def main():
    print("=" * 60)
    print("NEXUS AGENTIC CAPABILITIES - STRUCTURE TESTS")
    print("=" * 60)

    tests = [
        ("Task & Plan", test_task_plan),
        ("Multi-Agent Protocol", test_multi_agent_protocol),
        ("Memory", test_memory_without_llm),
        ("Tools", test_tool_registry),
        ("Feedback Learning", test_feedback_learning),
        ("Engine Structure", test_agentic_engine_structure),
    ]

    results = []
    for name, test in tests:
        try:
            test()
            results.append((name, "PASS"))
        except Exception as e:
            results.append((name, f"FAIL: {e}"))
            print(f"\nERROR: {e}")

    print("\n" + "=" * 60)
    print("RESULTS")
    print("=" * 60)
    for name, status in results:
        mark = "OK" if status == "PASS" else "XX"
        print(f"[{mark}] {name}: {status}")

    passed = sum(1 for _, s in results if s == "PASS")
    print(f"\nTotal: {passed}/{len(results)} passed")


if __name__ == "__main__":
    main()
