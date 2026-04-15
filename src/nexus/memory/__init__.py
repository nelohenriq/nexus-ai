"""Memory Revolution Module - L0-L3 Memory Stack, Palace Architecture, and more.

This module implements the Memory Revolution (Sprint 9) of the NEXUS Framework,
providing a sophisticated multi-layer memory system inspired by cognitive science.

Key Components:
- MemoryStack: L0-L3 memory layers with promotion/demotion
- Palace: Spatial memory organization (Wings, Rooms, Halls, Tunnels)
- TemporalKG: Temporal knowledge graph with validity windows
- EntityDetector: Named entity recognition and knowledge capture
- ThreeFileMemory: Human-readable, structured, and compressed memory formats
"""

from nexus.memory.stack import (
    MemoryStack,
    L0Context,
    L1Working,
    L2Session,
    L3LongTerm,
    MemoryLayer,
)
from nexus.memory.palace import (
    Palace,
    Wing,
    Room,
    Hall,
    Tunnel,
)
from nexus.memory.temporal_kg import (
    TemporalKG,
    TemporalTriple,
    ValidityWindow,
)
from nexus.memory.entity_detection import (
    EntityDetector,
    DetectedEntity,
    EntityType,
)
from nexus.memory.three_file import (
    ThreeFileMemory,
    MemoryFormat,
)

__all__ = [
    # Memory Stack
    "MemoryStack",
    "L0Context",
    "L1Working",
    "L2Session",
    "L3LongTerm",
    "MemoryLayer",
    # Palace Architecture
    "Palace",
    "Wing",
    "Room",
    "Hall",
    "Tunnel",
    # Temporal Knowledge Graph
    "TemporalKG",
    "TemporalTriple",
    "ValidityWindow",
    # Entity Detection
    "EntityDetector",
    "DetectedEntity",
    "EntityType",
    # Three-File Memory
    "ThreeFileMemory",
    "MemoryFormat",
]
