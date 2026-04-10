# NEXUS Framework

**Version:** 2.0.0  
**Status:** Development Blueprint

NEXUS is a unified, standalone agentic framework that integrates the best features from four existing frameworks (Hermes, OpenClaw, Agent Zero, and OpenFang) while eliminating their identified weaknesses.

## Features

- **Standalone** - No external backend dependencies required
- **Secure** - Security-first design with 16 fully-implemented layers
- **Performant** - Optimized architecture without sacrificing Python's flexibility
- **Extensible** - Hexagonal architecture with dependency injection container
- **Autonomous** - Built-in scheduling and background agent capabilities with checkpointing
- **User-Friendly** - Zero-glitch provider switching, simple configuration
- **Efficient** - Built-in token optimization, prompt caching, and context compression
- **Multimodal** - Native support for images, PDFs, and audio across all providers

## Quick Start

```bash
# Install
pip install nexus-ai

# Initialize (auto-detects Ollama if available)
nexus init

# Run an agent
nexus run assistant -p "Hello, world!"

# Check status
nexus status
```

## Configuration

NEXUS works out of the box with zero configuration using Ollama. For cloud providers:

```yaml
llm:
  provider: openai  # or: ollama, anthropic, openai-compatible
  model: gpt-4-turbo
  api_key: ${OPENAI_API_KEY}

budget:
  max_cost_usd: 10.0
```

## Architecture

```
┌─────────────────────────────────────────┐
│ Channels Layer (CLI, REST, Telegram)    │
├─────────────────────────────────────────┤
│ Dispatcher Layer (Router, Session)     │
├─────────────────────────────────────────┤
│ Agent Layer (Loop, Tools, Memory)       │
├─────────────────────────────────────────┤
│ Efficiency Layer (Cache, Budget, Rate) │
├─────────────────────────────────────────┤
│ Ports Layer (Protocol Interfaces)       │
├─────────────────────────────────────────┤
│ DI Container (Adapter Management)      │
├─────────────────────────────────────────┤
│ LLM Adapters (OpenAI, Ollama, Claude)   │
├─────────────────────────────────────────┤
│ Security Layer (16 Layers)              │
└─────────────────────────────────────────┘
```

## Documentation

- [Configuration Guide](docs/config.md)
- [Provider Setup](docs/providers.md)
- [Security Guide](docs/security.md)
- [API Reference](docs/api/)

## Development

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Run tests
pytest

# Run with coverage
pytest --cov=nexus
```

## License

MIT License - See LICENSE file for details.