"""Palace Memory Architecture - Spatial memory organization.

Inspired by the Method of Loci (Memory Palace technique), this module provides
a hierarchical spatial organization for memory items.

Structure:
- Palace: The main memory structure
- Wing: Major divisions (e.g., "Projects", "Knowledge")
- Room: Specific areas within wings (e.g., "Python Project")
- Hall: Connections between rooms
- Tunnel: Direct shortcuts between distant locations
"""

import time
import threading
import logging
from typing import Dict, List, Optional, Any, Set, Tuple
from dataclasses import dataclass, field
from collections import defaultdict

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class Location:
    """A location in the palace."""

    id: str
    name: str
    path: str  # e.g., "/projects/python/core"
    description: str = ""
    items: List[str] = field(default_factory=list)  # Memory item IDs
    connections: List[str] = field(default_factory=list)  # Connected location IDs
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "name": self.name,
            "path": self.path,
            "description": self.description,
            "items": self.items,
            "connections": self.connections,
            "metadata": self.metadata,
            "created_at": self.created_at,
        }


@dataclass(slots=True)
class Wing:
    """A major division of the palace."""

    id: str
    name: str
    description: str = ""
    rooms: Dict[str, "Room"] = field(default_factory=dict)
    halls: Dict[str, "Hall"] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def add_room(self, room: "Room") -> None:
        """Add a room to this wing."""
        self.rooms[room.id] = room

    def get_room(self, room_id: str) -> Optional["Room"]:
        """Get a room by ID."""
        return self.rooms.get(room_id)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "rooms": {k: v.to_dict() for k, v in self.rooms.items()},
            "halls": {k: v.to_dict() for k, v in self.halls.items()},
            "metadata": self.metadata,
        }


@dataclass(slots=True)
class Room:
    """A specific area within a wing."""

    id: str
    name: str
    wing_id: str
    description: str = ""
    items: List[str] = field(default_factory=list)
    connections: List[str] = field(default_factory=list)
    tunnels: List[str] = field(default_factory=list)  # Direct shortcuts
    metadata: Dict[str, Any] = field(default_factory=dict)

    def add_item(self, item_id: str) -> None:
        """Add a memory item to this room."""
        if item_id not in self.items:
            self.items.append(item_id)

    def remove_item(self, item_id: str) -> bool:
        """Remove a memory item from this room."""
        if item_id in self.items:
            self.items.remove(item_id)
            return True
        return False

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "name": self.name,
            "wing_id": self.wing_id,
            "description": self.description,
            "items": self.items,
            "connections": self.connections,
            "tunnels": self.tunnels,
            "metadata": self.metadata,
        }


@dataclass(slots=True)
class Hall:
    """A connection between two rooms."""

    id: str
    name: str
    from_room: str
    to_room: str
    bidirectional: bool = True
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "name": self.name,
            "from_room": self.from_room,
            "to_room": self.to_room,
            "bidirectional": self.bidirectional,
            "metadata": self.metadata,
        }


@dataclass(slots=True)
class Tunnel:
    """A direct shortcut between distant locations."""

    id: str
    name: str
    from_location: str
    to_location: str
    shortcut_type: str = "direct"  # direct, semantic, temporal
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "name": self.name,
            "from_location": self.from_location,
            "to_location": self.to_location,
            "shortcut_type": self.shortcut_type,
            "metadata": self.metadata,
        }


@dataclass
class Palace:
    """The main memory palace structure.

    Provides spatial organization and navigation for memory items.
    """

    name: str = "Memory Palace"
    description: str = "Default memory palace"

    wings: Dict[str, Wing] = field(default_factory=dict)
    tunnels: Dict[str, Tunnel] = field(default_factory=dict)

    _lock: threading.RLock = field(default_factory=threading.RLock)
    _item_index: Dict[str, str] = field(default_factory=dict)  # item_id -> room_id
    _keyword_index: Dict[str, Set[str]] = field(default_factory=lambda: defaultdict(set))
    _path_index: Dict[str, str] = field(default_factory=dict)  # path -> location_id

    def add_wing(self, wing: Wing) -> None:
        """Add a wing to the palace."""
        with self._lock:
            self.wings[wing.id] = wing
            logger.debug(f"Added wing: {wing.name}")

    def get_wing(self, wing_id: str) -> Optional[Wing]:
        """Get a wing by ID."""
        return self.wings.get(wing_id)

    def add_room(self, wing_id: str, room: Room) -> bool:
        """Add a room to a wing."""
        with self._lock:
            wing = self.wings.get(wing_id)
            if not wing:
                logger.warning(f"Wing not found: {wing_id}")
                return False

            wing.add_room(room)
            path = f"/{wing.name}/{room.name}"
            self._path_index[path] = room.id
            logger.debug(f"Added room: {room.name} to wing: {wing.name}")
            return True

    def get_room(self, room_id: str) -> Optional[Room]:
        """Get a room by ID (searches all wings)."""
        for wing in self.wings.values():
            room = wing.get_room(room_id)
            if room:
                return room
        return None

    def get_room_by_path(self, path: str) -> Optional[Room]:
        """Get a room by path (e.g., '/projects/python')."""
        with self._lock:
            room_id = self._path_index.get(path)
            if room_id:
                return self.get_room(room_id)
            return None

    def add_hall(self, wing_id: str, hall: Hall) -> bool:
        """Add a hall (connection) to a wing."""
        with self._lock:
            wing = self.wings.get(wing_id)
            if not wing:
                return False

            wing.halls[hall.id] = hall

            # Update room connections
            from_room = self.get_room(hall.from_room)
            to_room = self.get_room(hall.to_room)

            if from_room and hall.id not in from_room.connections:
                from_room.connections.append(hall.id)
            if to_room and hall.bidirectional and hall.id not in to_room.connections:
                to_room.connections.append(hall.id)

            logger.debug(f"Added hall: {hall.name}")
            return True

    def add_tunnel(self, tunnel: Tunnel) -> None:
        """Add a tunnel (shortcut) to the palace."""
        with self._lock:
            self.tunnels[tunnel.id] = tunnel

            # Update room tunnels
            from_room = self.get_room(tunnel.from_location)
            to_room = self.get_room(tunnel.to_location)

            if from_room and tunnel.id not in from_room.tunnels:
                from_room.tunnels.append(tunnel.id)
            if to_room and tunnel.id not in to_room.tunnels:
                to_room.tunnels.append(tunnel.id)

            logger.debug(f"Added tunnel: {tunnel.name}")

    def place_item(self, item_id: str, room_id: str, keywords: Optional[List[str]] = None) -> bool:
        """Place a memory item in a room."""
        with self._lock:
            room = self.get_room(room_id)
            if not room:
                logger.warning(f"Room not found: {room_id}")
                return False

            room.add_item(item_id)
            self._item_index[item_id] = room_id

            # Index keywords
            if keywords:
                for keyword in keywords:
                    self._keyword_index[keyword.lower()].add(item_id)

            logger.debug(f"Placed item {item_id} in room {room.name}")
            return True

    def remove_item(self, item_id: str) -> bool:
        """Remove a memory item from its room."""
        with self._lock:
            room_id = self._item_index.get(item_id)
            if not room_id:
                return False

            room = self.get_room(room_id)
            if room:
                room.remove_item(item_id)

            del self._item_index[item_id]
            logger.debug(f"Removed item {item_id}")
            return True

    def find_item(self, item_id: str) -> Optional[str]:
        """Find the room containing an item."""
        return self._item_index.get(item_id)

    def search_by_keyword(self, keyword: str) -> List[str]:
        """Search for items by keyword."""
        with self._lock:
            return list(self._keyword_index.get(keyword.lower(), set()))

    def search_by_room(self, room_id: str) -> List[str]:
        """Get all items in a room."""
        room = self.get_room(room_id)
        return room.items if room else []

    def navigate(self, from_room: str, to_room: str) -> List[str]:
        """Find a path between two rooms."""
        with self._lock:
            if from_room == to_room:
                return [from_room]

            # BFS for shortest path
            visited: Set[str] = set()
            queue: List[Tuple[str, List[str]]] = [(from_room, [from_room])]

            while queue:
                current, path = queue.pop(0)

                if current in visited:
                    continue
                visited.add(current)

                room = self.get_room(current)
                if not room:
                    continue

                # Check halls and tunnels
                neighbors = []
                for hall_id in room.connections:
                    for wing in self.wings.values():
                        if hall_id in wing.halls:
                            hall = wing.halls[hall_id]
                            if hall.from_room == current:
                                neighbors.append(hall.to_room)
                            elif hall.bidirectional and hall.to_room == current:
                                neighbors.append(hall.from_room)

                for tunnel_id in room.tunnels:
                    if tunnel_id in self.tunnels:
                        tunnel = self.tunnels[tunnel_id]
                        if tunnel.from_location == current:
                            neighbors.append(tunnel.to_location)
                        else:
                            neighbors.append(tunnel.from_location)

                for neighbor in neighbors:
                    if neighbor == to_room:
                        return path + [neighbor]
                    if neighbor not in visited:
                        queue.append((neighbor, path + [neighbor]))

            return []  # No path found

    def get_all_items(self) -> List[str]:
        """Get all item IDs in the palace."""
        with self._lock:
            return list(self._item_index.keys())

    def get_stats(self) -> Dict[str, Any]:
        """Get palace statistics."""
        with self._lock:
            total_rooms = sum(len(w.rooms) for w in self.wings.values())
            total_halls = sum(len(w.halls) for w in self.wings.values())
            return {
                "name": self.name,
                "wings": len(self.wings),
                "rooms": total_rooms,
                "halls": total_halls,
                "tunnels": len(self.tunnels),
                "items": len(self._item_index),
                "keywords_indexed": len(self._keyword_index),
            }

    def clear(self) -> None:
        """Clear the entire palace."""
        with self._lock:
            self.wings.clear()
            self.tunnels.clear()
            self._item_index.clear()
            self._keyword_index.clear()
            self._path_index.clear()
            logger.info("Cleared palace")

    def to_dict(self) -> Dict[str, Any]:
        """Export palace to dictionary."""
        with self._lock:
            return {
                "name": self.name,
                "description": self.description,
                "wings": {k: v.to_dict() for k, v in self.wings.items()},
                "tunnels": {k: v.to_dict() for k, v in self.tunnels.items()},
                "stats": self.get_stats(),
            }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Palace":
        """Create palace from dictionary."""
        palace = cls(
            name=data.get("name", "Memory Palace"), description=data.get("description", "")
        )

        for wing_data in data.get("wings", {}).values():
            wing = Wing(
                id=wing_data["id"],
                name=wing_data["name"],
                description=wing_data.get("description", ""),
                metadata=wing_data.get("metadata", {}),
            )

            for room_data in wing_data.get("rooms", {}).values():
                room = Room(
                    id=room_data["id"],
                    name=room_data["name"],
                    wing_id=wing.id,
                    description=room_data.get("description", ""),
                    items=room_data.get("items", []),
                    connections=room_data.get("connections", []),
                    tunnels=room_data.get("tunnels", []),
                    metadata=room_data.get("metadata", {}),
                )
                wing.add_room(room)
                palace._item_index.update({item: room.id for item in room.items})

            for hall_data in wing_data.get("halls", {}).values():
                hall = Hall(
                    id=hall_data["id"],
                    name=hall_data["name"],
                    from_room=hall_data["from_room"],
                    to_room=hall_data["to_room"],
                    bidirectional=hall_data.get("bidirectional", True),
                    metadata=hall_data.get("metadata", {}),
                )
                wing.halls[hall.id] = hall

            palace.wings[wing.id] = wing

        for tunnel_data in data.get("tunnels", {}).values():
            tunnel = Tunnel(
                id=tunnel_data["id"],
                name=tunnel_data["name"],
                from_location=tunnel_data["from_location"],
                to_location=tunnel_data["to_location"],
                shortcut_type=tunnel_data.get("shortcut_type", "direct"),
                metadata=tunnel_data.get("metadata", {}),
            )
            palace.tunnels[tunnel.id] = tunnel

        return palace
