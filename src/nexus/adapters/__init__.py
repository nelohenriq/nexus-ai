"""Adapters for NEXUS Framework."""

from nexus.adapters.llm import (
    OpenAIAdapter,
    OllamaAdapter,
    AnthropicAdapter,
    OpenAICompatibleAdapter,
)
from nexus.adapters.multimodal import (
    VisionAdapter,
    ImageProcessor,
    PDFProcessor,
    AudioTranscriber,
)
from nexus.adapters.memory import SQLiteAdapter

__all__ = [
    # LLM Adapters
    "OpenAIAdapter",
    "OllamaAdapter",
    "AnthropicAdapter",
    "OpenAICompatibleAdapter",
    # Multimodal Adapters
    "VisionAdapter",
    "ImageProcessor",
    "PDFProcessor",
    "AudioTranscriber",
    # Memory Adapters
    "SQLiteAdapter",
]
