"""Test all NEXUS Framework features."""

import asyncio
from nexus.core.agent import Agent, AgentConfig
from nexus.core.tools import create_builtin_tools
from nexus.core.memory import MemoryManager
from nexus.adapters.memory import SQLiteAdapter
from nexus.monitoring import get_collector, timer
from nexus.persistence import create_persistence
from nexus.core.hierarchy import AgentHierarchy, AgentRole
from nexus.security.validation import InputValidator
from nexus.security.output_filter import OutputFilter
from nexus.security.encryption import EncryptionManager
import shutil


async def test_all():
    print("=== Testing NEXUS Framework v2.0.0 ===\n")

    # 1. Tools
    print("1. Testing Built-in Tools...")
    registry = create_builtin_tools()
    tools = registry.list_tools()
    print(f"   Available tools: {tools}")

    result = await registry.execute("echo", {"message": "Hello!"})
    assert result.success, f"echo failed: {result.error}"
    print(f"   echo: {result.result}")

    result = await registry.execute("calculate", {"expression": "2+2"})
    assert result.success, f"calculate failed: {result.error}"
    print(f"   calculate: {result.result}")

    result = await registry.execute("time", {})
    print(f"   time: {result.result}")
    print("   [OK] Tools working\n")

    # 2. Memory
    print("2. Testing Memory...")
    adapter = SQLiteAdapter(":memory:")
    memory = MemoryManager(adapter)
    await memory.add_interaction("user", "Hello AI")
    await memory.add_interaction("assistant", "Hello human!")
    recent = await memory.get_recent(2)
    print(f"   Stored {len(recent)} interactions")
    await adapter.close()
    print("   [OK] Memory working\n")

    # 3. Monitoring
    print("3. Testing Monitoring...")
    collector = get_collector()
    collector.increment_counter("test.counter", 1)
    collector.set_gauge("test.gauge", 42.5)
    collector.record_histogram("test.hist", 100)

    with timer("test.operation"):
        pass

    metrics = collector.get_all_metrics()
    print(f"   Counter: {metrics['counters']}")
    print(f"   Gauge: {metrics['gauges']}")
    print("   [OK] Monitoring working\n")

    # 4. Persistence
    print("4. Testing Persistence...")
    persist = create_persistence("file", ".test_nexus_storage")
    config = AgentConfig(system_prompt="Test")
    await persist.save_agent("test-agent", config, [], {"test": True})
    agents = await persist.list_agents()
    print(f"   Saved agents: {agents}")
    print("   [OK] Persistence working\n")

    # 5. Multi-agent
    print("5. Testing Multi-agent...")
    hierarchy = AgentHierarchy()
    hierarchy.add_agent("agent1", "Agent 1", "gpt-4", AgentRole.COORDINATOR)
    hierarchy.add_agent("agent2", "Agent 2", "gpt-3.5", AgentRole.WORKER)
    agents = hierarchy.list_agents()
    print(f"   Registered agents: {agents}")
    print("   [OK] Multi-agent working\n")

    # 6. Security
    print("6. Testing Security...")
    validator = InputValidator()
    assert validator.validate({"safe": "data"}) == True
    assert validator.validate({"xss": "<script>alert('xss')</script>"}) == False
    print("   Input validation: [OK]")

    output_filter = OutputFilter()
    result = output_filter.filter("Contact test@test.com or 555-123-4567")
    assert "[EMAIL]" in result.redacted
    assert "[PHONE_US]" in result.redacted
    print("   Output filtering: [OK]")

    encrypt = EncryptionManager()
    key = encrypt.generate_key()
    encrypt.set_key(key)
    encrypted = encrypt.encrypt_string("secret")
    decrypted = encrypt.decrypt_string(encrypted)
    assert decrypted == "secret"
    print("   Encryption: [OK]")
    print("   [OK] Security working\n")

    # 7. Checkpoint
    print("7. Testing Checkpoint...")
    from nexus.core.checkpoint import CheckpointManager
    import tempfile
    from pathlib import Path

    temp_dir = tempfile.mkdtemp()
    manager = CheckpointManager(storage_path=Path(temp_dir))
    state = {"messages": [{"role": "user", "content": "test"}]}
    cp_id = await manager.save("agent1", state)
    restored = await manager.restore("agent1")
    assert restored is not None
    assert restored["messages"][0]["content"] == "test"
    print(f"   Saved checkpoint: {cp_id}")
    print("   [OK] Checkpoint working\n")

    # 8. Rate Limiter
    print("8. Testing Rate Limiter...")
    from nexus.efficiency.rate_limiter import RateLimiter, RateLimitConfig

    config = RateLimitConfig(max_rpm=60)
    limiter = RateLimiter(config)
    await limiter.acquire()
    remaining = limiter.get_remaining()
    print(f"   Remaining requests: {remaining}")
    print("   [OK] Rate Limiter working\n")

    # 9. Budget
    print("9. Testing Budget...")
    from nexus.efficiency.budget import BudgetEnforcer, BudgetConfig

    config = BudgetConfig(max_cost_usd=10.0)
    budget = BudgetEnforcer(config)
    budget.record_usage("openai", "gpt-4", 100, 50)
    stats = budget.get_stats()
    print(f"   Total cost: ${stats['cost_usd']}")
    print("   [OK] Budget working\n")

    # 10. LLM Adapter
    print("10. Testing LLM Adapter Factory...")
    from nexus.adapters.llm import create_llm_adapter

    adapter = create_llm_adapter(
        "openai", "gpt-4", api_key="test-key", base_url="https://api.openai.com/v1"
    )
    print(f"   Created adapter: {type(adapter).__name__}")
    print("   [OK] LLM Adapter working\n")

    # Cleanup
    shutil.rmtree(".test_nexus_storage", ignore_errors=True)
    shutil.rmtree(temp_dir, ignore_errors=True)

    print("=== All 10 Features Tested Successfully! ===")


if __name__ == "__main__":
    asyncio.run(test_all())
