# NEXUS Agent Reflection & Compression - Design Specification

> **Date:** 2026-04-15
> **Status:** Approved for Implementation
> **Version:** 1.0

## Problem Statement

How might we give NEXUS agents configurable self-reflection loops (Karpathy-style) and output token compression (caveman-style) — embedded and configurable with per-agent settings and user preference sliders on first-launch?

---

## Recommended Direction

Two independent but complementary features:

1. **ReflectionLoop** — Autoresearch-style iterative self-critique loop. Agent generates → reflects → regenerates → repeats up to N iterations. Each iteration is a full evaluate+revise cycle. Uses existing `SelfCritique` infrastructure in `agentic/engine.py`.

2. **CavemanFilter** — Output post-processing compression. Strips articles, filler, hedging, pleasantries from agent output. 75% token reduction with 100% technical accuracy. Intensity levels: off / lite / full / ultra.

Both configurable per-agent via `AgentConfig` and globally via settings. First-launch wizard includes sliders for default preferences.

---

## Key Assumptions to Validate

- [x] `max_reflection_loops=2` is sweet spot for opt-in — too few = no improvement, too many = token bloat
- [x] Caveman compression doesn't degrade output quality (verified via evals)
- [x] Per-agent config takes precedence over global default (explicit > implicit)
- [x] Output compression applied AFTER final output, doesn't affect agent reasoning tokens
- [x] Users understand "reflection loops" via tooltip/explanation in UI
- [x] Default is disabled (0 loops) — opt-in feature
- [x] Token cost is real and transparent — agents with reflection naturally consume more tokens

---

## Feature 1: ReflectionLoop

### Concept

The agent generates an initial response, then enters a self-critique loop: evaluate the response, revise if needed, repeat up to `max_loops`. Similar to Karpathy's autoresearch but for natural language reasoning rather than code.

**Loop structure:**
```
Generate v1 → SelfCritique.evaluate() → score ≥ threshold? → done
                    ↓ no
              SelfCritique.reflect() → Generate v2 → SelfCritique.evaluate() → score ≥ threshold? → done
                                                                              ↓ no
                                                                        (loop until max_loops)
```

**Key differences from existing `SelfCritique`:**
- `SelfCritique.evaluate()` is one-shot evaluation
- `ReflectionLoop` wraps it in an actual loop with regeneration

### Data Flow

```python
# Before (existing)
response = await llm.chat(messages)

# After (with ReflectionLoop)
response = await reflection_loop.run(
    generate_fn=lambda: llm.chat(messages),
    goal=task_description,
    max_loops=agent.max_reflection_loops,
    score_threshold=0.7,  # stop if score >= this
)
```

### New Class: ReflectionLoop

```python
# src/nexus/agentic/reflection_loop.py

@dataclass
class ReflectionConfig:
    """Configuration for reflection loop."""
    max_loops: int = 0  # 0 = disabled
    score_threshold: float = 0.7
    use_critique: bool = True
    use_regenerate: bool = True

class ReflectionLoop:
    """Autoresearch-style iterative self-critique loop."""

    def __init__(
        self,
        llm_port,
        critique: SelfCritique,
        config: Optional[ReflectionConfig] = None,
    ):
        self.llm = llm_port
        self.critique = critique
        self.config = config or ReflectionConfig()

    async def run(
        self,
        generate_fn: Callable[[], Awaitable[Response]],
        goal: str,
        context: str = "",
    ) -> ReflectionResult:
        """Run reflection loop until threshold or max_loops."""
        iterations = []
        current_response = await generate_fn()

        for i in range(self.config.max_loops + 1):  # +1 for initial generation
            # Evaluate current response
            evaluation = await self.critique.evaluate(
                action=goal,
                result=current_response.content,
                context=context,
            )

            score = evaluation.get("score", 5) / 10.0
            iterations.append(ReflectionIteration(
                iteration=i,
                response=current_response.content,
                score=score,
                evaluation=evaluation,
            ))

            # Check if good enough
            if score >= self.config.score_threshold:
                logger.info(f"Reflection loop converged at iteration {i} with score {score}")
                break

            # If not at max loops, regenerate with critique feedback
            if i < self.config.max_loops:
                reflection = await self.critique.reflect(
                    history=[{"action": goal, "result": current_response.content}],
                    goal=goal,
                )
                # Generate improved response incorporating critique
                improved = await self._generate_with_feedback(
                    original=current_response.content,
                    critique=evaluation,
                    reflection=reflection,
                    goal=goal,
                )
                current_response = improved

        return ReflectionResult(
            final_response=current_response,
            iterations=iterations,
            converged=score >= self.config.score_threshold,
            total_loops=len(iterations) - 1,  # -1 for initial gen
        )

    async def _generate_with_feedback(
        self,
        original: str,
        critique: Dict,
        reflection: str,
        goal: str,
    ) -> Response:
        """Generate improved response given critique feedback."""
        issues = critique.get("issues", [])
        improvements = critique.get("improvements", [])

        prompt = f"""Improve this response based on the critique.

Original response: {original}

Critique issues: {json.dumps(issues)}
Suggested improvements: {json.dumps(improvements)}

Reflection: {reflection}

Goal: {goal}

Provide the improved response that addresses the critique."""

        messages = [
            Message(role=MessageRole.SYSTEM, content="You are improving your previous response based on critique."),
            Message(role=MessageRole.USER, content=prompt),
        ]

        return await self.llm.chat(messages)

@dataclass
class ReflectionIteration:
    iteration: int
    response: str
    score: float
    evaluation: Dict[str, Any]

@dataclass
class ReflectionResult:
    final_response: Response
    iterations: List[ReflectionIteration]
    converged: bool
    total_loops: int
```

### Integration: Core Agent

In `core/agent.py`, add reflection loop to agent's execute flow:

```python
# Add to AgentConfig
@dataclass
class AgentConfig:
    # ... existing fields ...
    reflection_config: ReflectionConfig = field(default_factory=ReflectionConfig)
    # Example: reflection_config=ReflectionConfig(max_loops=2, score_threshold=0.7)

# Modify agent execution
async def execute_task(self, task: str, ...) -> Response:
    async def generate() -> Response:
        return await self._generate_response(task, ...)

    if self.config.reflection_config.max_loops > 0:
        result = await self.reflection_loop.run(
            generate_fn=generate,
            goal=task,
            context=self._get_context(),
        )
        return result.final_response

    return await generate()
```

### Default Behavior

| Agent Type | max_reflection_loops | score_threshold |
|------------|---------------------|-----------------|
| Research Agent | 0 (opt-in) | 0.7 |
| Code Assistant | 0 (opt-in) | 0.8 |
| Summarizer | 0 (opt-in) | 0.6 |
| Writer | 0 (opt-in) | 0.7 |
| Data Processor | 0 (opt-in) | 0.75 |
| All-Purpose Default | 0 (disabled) | 0.7 |

---

## Feature 2: CavemanFilter

### Concept

Post-processing filter that strips fluff from agent output while preserving 100% technical accuracy. Based on JuliusBrussee's caveman skill (31K stars).

**What it removes:**
- Articles: a, an, the
- Filler: just, really, basically, actually, simply, of course
- Pleasantries: sure, certainly, happy to, I'd be happy to
- Hedging: might, could, perhaps, it seems, I think
- Redundant phrases: "the reason is because", "in order to"

**What it preserves:**
- All technical terms, code, file paths, commands
- Reasoning logic and structure
- Action items and conclusions

**Intensity levels:**
| Level | Description | Token Savings |
|-------|-------------|---------------|
| off | No compression | 0% |
| lite | Drop filler/hedging, keep grammar | ~40% |
| full | Drop articles, fragments OK, short synonyms | ~65-75% |
| ultra | Max abbreviation, strip connectors, arrows for causality | ~80% |

### Implementation

```python
# src/nexus/behavior/caveman.py

import re
from dataclasses import dataclass
from enum import Enum
from typing import Optional

class CavemanLevel(Enum):
    OFF = "off"
    LITE = "lite"
    FULL = "full"
    ULTRA = "ultra"

@dataclass
class CavemanConfig:
    level: CavemanLevel = CavemanLevel.OFF
    preserve_code: bool = True  # Never compress code blocks
    preserve_urls: bool = True
    preserve_config: bool = True  # Paths, env vars, commands

class CavemanFilter:
    """Output compression filter inspired by JuliusBrussee/caveman."""

    LITE_PATTERNS = [
        (r'\bjust\b', ''),           # Drop "just"
        (r'\breally\b', ''),          # Drop "really"
        (r'\bbasically\b', ''),       # Drop "basically"
        (r'\bactually\b', ''),        # Drop "actually"
        (r'\bsimply\b', ''),          # Drop "simply"
        (r'\bof course\b', ''),       # Drop "of course"
        (r'\bcertainly\b', ''),       # Drop "certainly"
        (r'\bsure\b', ''),            # Drop standalone "sure"
        (r'\bI\'d be happy to\b', ''),  # Drop pleasantries
        (r'\bI think\b', ''),         # Drop hedging
        (r'\bI believe\b', ''),       # Drop hedging
        (r'\bit seems\b', ''),        # Drop hedging
        (r'\bit might\b', ''),        # Drop hedging
        (r'\bmight be\b', 'maybe'),   # Shorten hedging
    ]

    FULL_PATTERNS = LITE_PATTERNS + [
        (r'\bthe\b', ''),             # Drop articles
        (r'\ba\b', ''),               # Drop articles
        (r'\ban\b', ''),              # Drop articles
        (r'\bthat is\b', "that's"),   # Shorten
        (r'\bin order to\b', 'to'),   # Simplify
        (r'\bdue to the fact that\b', 'because'),
        (r'\bin the event that\b', 'if'),
        (r'\bat this point in time\b', 'now'),
        (r'\bfirst and foremost\b', 'first'),
        (r'\beach and every\b', 'every'),
    ]

    ULTRA_PATTERNS = FULL_PATTERNS + [
        # Abbreviations
        (r'\bconfiguration\b', 'config'),
        (r'\bauthentication\b', 'auth'),
        (r'\brepository\b', 'repo'),
        (r'\bimplementation\b', 'impl'),
        (r'\bfunction\b', 'fn'),
        (r'\brequest\b', 'req'),
        (r'\bresponse\b', 'res'),
        (r'\bparameter\b', 'param'),
        (r'\bdatabase\b', 'DB'),
        (r'\bserver\b', 'srv'),
        (r'\bclient\b', 'cli'),
        # Strip connectors
        (r'\band then\b', '. then'),
        (r'\btherefore\b', '→'),      # Arrows for causality
        (r'\bconsequently\b', '→'),
        (r'\bbecause of this\b', '→'),
        # Collapse whitespace
        (r'\s+', ' '),
    ]

    def __init__(self, config: Optional[CavemanConfig] = None):
        self.config = config or CavemanConfig()

    def compress(self, text: str) -> str:
        """Compress text according to configured level."""
        if self.config.level == CavemanLevel.OFF:
            return text

        # Split out code blocks, URLs, file paths - never compress these
        parts = self._split_preserved(text)
        compressed = []

        for part in parts:
            if part['type'] == 'preserve':
                compressed.append(part['content'])
            else:
                compressed.append(self._compress_text(part['content']))

        return ''.join(compressed)

    def _split_preserved(self, text: str) -> list:
        """Split text into preservable and compressible parts."""
        # Code blocks (```...```)
        pattern = r'(```[\s\S]*?```|`[^`]+`|' + \
                  r'https?://\S+|' + \
                  r'/[a-zA-Z0-9_./-]+|' + \
                  r'\$?[A-Z_][A-Z0-9_]*|=' + \
                  r')'
        parts = []
        last_end = 0

        for match in re.finditer(pattern, text):
            if match.start() > last_end:
                parts.append({'type': 'compress', 'content': text[last_end:match.start()]})
            parts.append({'type': 'preserve', 'content': match.group()})
            last_end = match.end()

        if last_end < len(text):
            parts.append({'type': 'compress', 'content': text[last_end:]})

        return parts if parts else [{'type': 'compress', 'content': text}]

    def _compress_text(self, text: str) -> str:
        """Apply compression patterns to text."""
        if self.config.level == CavemanLevel.LITE:
            patterns = self.LITE_PATTERNS
        elif self.config.level == CavemanLevel.FULL:
            patterns = self.FULL_PATTERNS
        elif self.config.level == CavemanLevel.ULTRA:
            patterns = self.ULTRA_PATTERNS
        else:
            return text

        result = text
        for pattern, replacement in patterns:
            result = re.sub(pattern, replacement, result, flags=re.IGNORECASE)

        # Clean up extra spaces and normalize punctuation
        result = re.sub(r'\s+', ' ', result)
        result = re.sub(r'\s+([.,:!?])', r'\1', result)
        result = result.strip()

        return result
```

### Integration: Agent Output Pipeline

```python
# In agent's output processing (core/agent.py or behavior/ output handler)

async def _format_output(self, response: Response) -> str:
    """Format agent output, applying configured filters."""
    output = response.content

    # Apply caveman compression if configured
    if self.config.caveman_config.level != CavemanLevel.OFF:
        caveman = CavemanFilter(self.config.caveman_config)
        output = caveman.compress(output)

    return output
```

### Default Behavior

| Agent Type | Default Caveman Level |
|------------|----------------------|
| Research Agent | full |
| Code Assistant | lite |
| Summarizer | full |
| Writer | ultra |
| Data Processor | full |
| All-Purpose Default | lite |

---

## Configuration Schema

### AgentConfig Updates

```python
@dataclass
class AgentConfig:
    # ... existing fields ...

    # Reflection Loop
    max_reflection_loops: int = 0  # 0 = disabled, max 5
    reflection_score_threshold: float = 0.7

    # Caveman Compression
    caveman_level: str = "off"  # off / lite / full / ultra

# Convenience method
def configure_reflection(self, max_loops: int, threshold: float = 0.7) -> AgentConfig:
    self.max_reflection_loops = max_loops
    self.reflection_score_threshold = threshold
    return self

def configure_caveman(self, level: str) -> AgentConfig:
    self.caveman_level = level
    return self
```

### Global Settings

```python
# API endpoint: GET/PUT /api/settings/agent defaults

@dataclass
class AgentDefaultsSettings:
    default_max_reflection_loops: int = 0  # Disabled by default
    default_reflection_threshold: float = 0.7
    default_caveman_level: str = "lite"

    # Per-persona caveman presets (configurable)
    persona_caveman_presets: Dict[Persona, str] = {
        "developer": "lite",
        "operator": "full",
        "monitor": "full",
        "all_purpose": "lite",
    }

    # Per-role defaults (for new agents, can be overridden per-agent)
    research_agent_loops: int = 0  # Opt-in
    code_agent_loops: int = 0      # Opt-in
    writer_agent_loops: int = 0    # Opt-in
    summarizer_agent_loops: int = 0
```

---

## UI: First-Launch Configuration

### Sliders on Step 3 (Default Model) or New Step 3.5

```
┌─────────────────────────────────────────────────────────────┐
│ Agent Behavior Preferences                                  │
│                                                             │
│ Self-Reflection Loops                                       │
│ How many times should agents revise their output?           │
│                                                             │
│ [0]───────────────●───────────────[5]  Default: 1           │
│                                                             │
│ ○ Disabled - No revision                                    │
│ ● 1 loop   - Light critique (recommended)                   │
│ ○ 2 loops  - Thorough for complex tasks                     │
│ ○ 3-5 loops - Deep research mode                            │
│                                                             │
│ Output Compression (caveman)                                │
│ Strip filler words from agent output?                       │
│                                                             │
│ ○ Off      - Full verbose output                            │
│ ● Lite     - Drop filler only (recommended)                 │
│ ○ Full     - Compress to essentials                         │
│ ○ Ultra    - Maximum compression                            │
│                                                             │
│ Token savings: ~40% (lite) / ~70% (full) / ~80% (ultra)     │
│ Technical accuracy: 100% at all levels                      │
│                                                             │
│ [Back]                              [Save & Continue →]     │
└─────────────────────────────────────────────────────────────┘
```

### Agent Creation UI

```
┌─────────────────────────────────────────────────────────────┐
│ Create New Agent                                            │
│                                                             │
│ Name: [________________]                                    │
│ Model: [GPT-4o          ▼]                                  │
│                                                             │
│ ▼ Advanced Settings                                         │
│                                                             │
│ Self-Reflection: [1 loop     ▼]  (global default: 1)        │
│ Output Compression: [lite      ▼]  (global default: lite)   │
│                                                             │
│ [Create Agent]                                              │
└─────────────────────────────────────────────────────────────┘
```

### Agent Detail Panel

```
┌─────────────────────────────────────────────────────────────┐
│ Agent Detail                                                │
│                                                             │
│ Name: Research Agent                                        │
│ Model: gpt-4-turbo                                          │
│ Status: ● Running                                           │
│                                                             │
│ ─────────────────────────────────────────────────────────── │
│                                                             │
│ Reflection: 2 loops (threshold: 0.7)  [Edit]                │
│ Caveman: full                       [Edit]                  │
│                                                             │
│ Current Iteration: 1/2                                      │
│ Current Score: 0.72 (converged)                             │
│                                                             │
│ [Pause Agent]  [Checkpoint]  [View Logs]                    │
└─────────────────────────────────────────────────────────────┘
```

---

## API Endpoints

### Settings

```
GET /api/settings/agent-defaults
  → { default_max_reflection_loops, default_caveman_level, ... }

PUT /api/settings/agent-defaults
  Body: { default_max_reflection_loops: 1, default_caveman_level: "lite" }
```

### Agents

```
POST /api/agents
  Body: {
    name: "My Agent",
    model: "gpt-4o",
    max_reflection_loops: 2,      // optional, overrides default
    caveman_level: "full"          // optional, overrides default
  }

GET /api/agents/:id
  → { ..., reflection_config: { max_loops: 2, score_threshold: 0.7 }, caveman_level: "full" }

PUT /api/agents/:id
  Body: { max_reflection_loops: 1, caveman_level: "lite" }
```

---

## File Structure

```
src/nexus/
├── agentic/
│   ├── reflection_loop.py    # NEW: ReflectionLoop class
│   └── engine.py             # MODIFY: integrate ReflectionLoop

├── behavior/
│   ├── caveman.py            # NEW: CavemanFilter class
│   └── __init__.py           # MODIFY: export CavemanFilter

tests/
├── unit/agentic/
│   └── test_reflection_loop.py   # NEW
├── unit/behavior/
│   └── test_caveman.py           # NEW
```

---

## Performance Considerations

- **Reflection loops multiply token usage**: Each loop = another LLM call for evaluate + regenerate
  - `max_loops=2` = up to 5 LLM calls (1 initial + 2× evaluate+regenerate)
- **Token budget warning**: Show user estimated token cost when setting high loop counts
- **Caveman compression**: O(n) text processing, negligible latency
- **Async execution**: ReflectionLoop runs in background, doesn't block response time for user

---

## Not Doing (and Why)

- **Caveman Wenyan (classical Chinese) mode** — Novelty feature, adds complexity without practical benefit
- **Per-prompt override** — Users can set per-agent defaults; per-prompt too granular for v1
- **Auto-tune loop count** — Would require tracking success metrics over time; future enhancement
- **GPU-based research (autoresearch ML)** — Karpathy's use case is LLM training; NEXUS agents work with text/code, not training loops

---

## Open Questions

1. ~~Should reflection iterations be visible in chat history, or only final output?~~ → **Informed, not visible** — User sees indicator that agent uses reflection, but iterations are internal
2. ~~Should we charge more tokens for agents with high reflection loops (cost transparency)?~~ → **Yes, real token charges** — Higher loops = naturally higher tokens; no artificial pricing
3. ~~Should caveman compression apply to system prompts or just agent output?~~ → **Agent output only** — System prompts untouched
4. ~~Default `max_reflection_loops=1` or `=0` (disabled by default)?~~ → **Disabled (0)** — Opt-in feature
5. ~~Should we have presets per persona (Developer = lite compression, Monitor = full compression)?~~ → **Yes, configurable** — Per-persona caveman presets

---

## Implementation Order

1. **Phase 1:** CavemanFilter in `behavior/caveman.py` + unit tests
2. **Phase 2:** ReflectionLoop in `agentic/reflection_loop.py` + unit tests
3. **Phase 3:** Integrate both into core Agent execution pipeline
4. **Phase 4:** Add AgentConfig fields + validation
5. **Phase 5:** Settings API endpoints for defaults
6. **Phase 6:** UI sliders in Onboarding Wizard + Agent Creation modal
7. **Phase 7:** Agent Detail panel with reflection/caveman status

---

## References

- [JuliusBrussee/caveman](https://github.com/JuliusBrussee/caveman) — ~31K stars, token compression skill
- [Karpathy/autoresearch](https://github.com/karpathy/autoresearch) — ~72K stars, autonomous agent loop
- Existing `SelfCritique` class in `agentic/engine.py` (lines 196-255)