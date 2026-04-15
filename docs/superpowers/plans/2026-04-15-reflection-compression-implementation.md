# Implementation Plan: NEXUS ReflectionLoop & CavemanFilter

## Overview

Implement two features per spec `docs/superpowers/specs/2026-04-15-nexus-reflection-compression.md`:

1. **CavemanFilter** — Output token compression (strip fluff, preserve technical accuracy)
2. **ReflectionLoop** — Autoresearch-style iterative self-critique before final output

---

## Architecture Decisions

- **Caveman**: Post-processing filter applied AFTER LLM generates, doesn't affect reasoning tokens
- **ReflectionLoop**: Wraps existing `SelfCritique` in a loop; uses `generate_fn` callback for regeneration
- **Config precedence**: Per-agent config > global default > hardcoded default
- **Default**: Both features disabled by default (opt-in)

---

## Task List

### Phase 1: CavemanFilter Foundation

- [ ] **Task 1:** Create `src/nexus/behavior/caveman.py` with `CavemanLevel` enum, `CavemanConfig` dataclass, `CavemanFilter` class with regex compression at 4 levels (off/lite/full/ultra)
- [ ] **Task 2:** Add unit tests in `tests/unit/behavior/test_caveman.py` — test all 4 levels, verify code/URL preservation, edge cases
- [ ] **Checkpoint**: 28 tests pass

### Phase 2: ReflectionLoop Foundation

- [ ] **Task 3:** Create `src/nexus/agentic/reflection_loop.py` with `ReflectionConfig`, `ReflectionIteration`, `ReflectionResult` dataclasses, and `ReflectionLoop` class
- [ ] **Task 4:** Add unit tests in `tests/unit/agentic/test_reflection_loop.py` — mock LLM, test convergence, test max_loops cutoff, test score_threshold
- [ ] **Checkpoint**: 20 tests pass

### Phase 3: Agent Integration

- [ ] **Task 5:** Modify `src/nexus/core/agent.py` — add `CavemanConfig` and `ReflectionConfig` fields to `AgentConfig`, wire `CavemanFilter` to output, wire `ReflectionLoop` to execution
- [ ] **Task 6:** Modify `src/nexus/agentic/engine.py` — create `ReflectionLoop` instance in `AgenticEngine.__init__`, pass to agent
- [ ] **Checkpoint**: All existing tests still pass (regression check)

### Phase 4: API Endpoints

- [ ] **Task 7:** Add `GET/PUT /api/settings/agent-defaults` endpoint for global reflection/caveman defaults
- [ ] **Task 8:** Extend agent CRUD endpoints with `max_reflection_loops`, `caveman_level` fields
- [ ] **Checkpoint**: API tests pass

### Phase 5: Verification

- [ ] **Task 9:** Run full test suite (`pytest tests/ --ignore=tests/e2e -q`)
- [ ] **Task 10:** Verify manual: create agent with reflection_loops=2, send task, observe improved output
- [ ] **Checkpoint**: 1152+ tests pass

---

## Files to Create

| File | Task |
|------|------|
| `src/nexus/behavior/caveman.py` | Task 1 |
| `tests/unit/behavior/test_caveman.py` | Task 2 |
| `src/nexus/agentic/reflection_loop.py` | Task 3 |
| `tests/unit/agentic/test_reflection_loop.py` | Task 4 |

## Files to Modify

| File | Task |
|------|------|
| `src/nexus/core/agent.py` | Task 5 |
| `src/nexus/agentic/engine.py` | Task 6 |
| `src/nexus/api/main.py` | Task 7, 8 |

---

## Dependency Graph

```
CavemanFilter class (Task 1)
    └── CavemanFilter tests (Task 2)

ReflectionLoop class (Task 3)
    └── ReflectionLoop tests (Task 4)

AgentConfig fields (Task 5)
    ├── CavemanFilter (Task 1)
    └── ReflectionLoop (Task 3)

AgenticEngine integration (Task 6)
    └── AgentConfig (Task 5)

API endpoints (Task 7, 8)
    └── AgentConfig (Task 5)
```

---

## Verification Commands

```bash
# Unit tests
pytest tests/unit/behavior/test_caveman.py -v
pytest tests/unit/agentic/test_reflection_loop.py -v

# Full suite
pytest tests/ --ignore=tests/e2e -q

# Manual verification
cd src/nexus && python -c "from nexus.behavior.caveman import CavemanFilter, CavemanLevel; f = CavemanFilter(); print(f.compress('I would be happy to help you with this task. It is very simple really.'))"
```

---

## Estimated Scope

- **CavemanFilter**: S (1 new file + 1 test file)
- **ReflectionLoop**: M (1 new file + 1 test file + integration)
- **Agent integration**: M (2 files modified)
- **API endpoints**: S (1 file modified)

---

## Risks and Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| Regex patterns strip too much | Medium | Extensive test coverage + preserve patterns for code/URLs |
| ReflectionLoop infinite loop | Low | max_loops cap + score_threshold prevents infinite iteration |
| Token inflation from reflection | Medium | Real token tracking; users see actual cost |

---

## Open Questions (Resolved)

- [x] Default max_reflection_loops = 0 (disabled)
- [x] Reflection iterations: informed, not visible
- [x] Token cost: real
- [x] Caveman: agent output only
- [x] Per-persona presets: configurable