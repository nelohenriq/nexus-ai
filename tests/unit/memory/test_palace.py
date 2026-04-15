"""Unit tests for Palace Memory Architecture."""

import pytest

from nexus.memory.palace import (
    Palace,
    Wing,
    Room,
    Hall,
    Tunnel,
    Location,
)


class TestLocation:
    """Tests for Location dataclass."""

    def test_defaults(self):
        """Test default values."""
        loc = Location(id="loc_1", name="Test", path="/test")

        assert loc.id == "loc_1"
        assert loc.name == "Test"
        assert loc.path == "/test"
        assert loc.items == []
        assert loc.connections == []

    def test_to_dict(self):
        """Test to_dict method."""
        loc = Location(id="loc_1", name="Test", path="/test")
        data = loc.to_dict()

        assert data["id"] == "loc_1"
        assert data["name"] == "Test"
        assert data["path"] == "/test"


class TestWing:
    """Tests for Wing dataclass."""

    def test_init(self):
        """Test initialization."""
        wing = Wing(id="wing_1", name="Projects")

        assert wing.id == "wing_1"
        assert wing.name == "Projects"
        assert wing.rooms == {}
        assert wing.halls == {}

    def test_add_room(self):
        """Test adding a room."""
        wing = Wing(id="wing_1", name="Projects")
        room = Room(id="room_1", name="Python", wing_id="wing_1")

        wing.add_room(room)
        assert len(wing.rooms) == 1
        assert "room_1" in wing.rooms

    def test_get_room(self):
        """Test getting a room."""
        wing = Wing(id="wing_1", name="Projects")
        room = Room(id="room_1", name="Python", wing_id="wing_1")
        wing.add_room(room)

        retrieved = wing.get_room("room_1")
        assert retrieved is not None
        assert retrieved.name == "Python"

    def test_to_dict(self):
        """Test to_dict method."""
        wing = Wing(id="wing_1", name="Projects")
        data = wing.to_dict()

        assert data["id"] == "wing_1"
        assert data["name"] == "Projects"


class TestRoom:
    """Tests for Room dataclass."""

    def test_init(self):
        """Test initialization."""
        room = Room(id="room_1", name="Python", wing_id="wing_1")

        assert room.id == "room_1"
        assert room.name == "Python"
        assert room.wing_id == "wing_1"
        assert room.items == []
        assert room.connections == []

    def test_add_item(self):
        """Test adding an item."""
        room = Room(id="room_1", name="Python", wing_id="wing_1")

        room.add_item("item_1")
        assert len(room.items) == 1
        assert "item_1" in room.items

    def test_remove_item(self):
        """Test removing an item."""
        room = Room(id="room_1", name="Python", wing_id="wing_1")
        room.add_item("item_1")

        result = room.remove_item("item_1")
        assert result is True
        assert len(room.items) == 0

    def test_to_dict(self):
        """Test to_dict method."""
        room = Room(id="room_1", name="Python", wing_id="wing_1")
        data = room.to_dict()

        assert data["id"] == "room_1"
        assert data["name"] == "Python"
        assert data["wing_id"] == "wing_1"


class TestHall:
    """Tests for Hall dataclass."""

    def test_init(self):
        """Test initialization."""
        hall = Hall(
            id="hall_1",
            name="Main Hall",
            from_room="room_1",
            to_room="room_2",
        )

        assert hall.id == "hall_1"
        assert hall.name == "Main Hall"
        assert hall.from_room == "room_1"
        assert hall.to_room == "room_2"
        assert hall.bidirectional is True

    def test_to_dict(self):
        """Test to_dict method."""
        hall = Hall(id="hall_1", name="Main Hall", from_room="r1", to_room="r2")
        data = hall.to_dict()

        assert data["id"] == "hall_1"
        assert data["from_room"] == "r1"
        assert data["to_room"] == "r2"


class TestTunnel:
    """Tests for Tunnel dataclass."""

    def test_init(self):
        """Test initialization."""
        tunnel = Tunnel(
            id="tunnel_1",
            name="Shortcut",
            from_location="room_1",
            to_location="room_5",
        )

        assert tunnel.id == "tunnel_1"
        assert tunnel.name == "Shortcut"
        assert tunnel.from_location == "room_1"
        assert tunnel.to_location == "room_5"
        assert tunnel.shortcut_type == "direct"

    def test_to_dict(self):
        """Test to_dict method."""
        tunnel = Tunnel(id="t_1", name="Test", from_location="a", to_location="b")
        data = tunnel.to_dict()

        assert data["id"] == "t_1"
        assert data["shortcut_type"] == "direct"


class TestPalace:
    """Tests for Palace coordinator."""

    def test_init(self):
        """Test initialization."""
        palace = Palace()

        assert palace.name == "Memory Palace"
        assert len(palace.wings) == 0
        assert len(palace.tunnels) == 0

    def test_add_wing(self):
        """Test adding a wing."""
        palace = Palace()
        wing = Wing(id="wing_1", name="Projects")

        palace.add_wing(wing)
        assert len(palace.wings) == 1
        assert "wing_1" in palace.wings

    def test_get_wing(self):
        """Test getting a wing."""
        palace = Palace()
        wing = Wing(id="wing_1", name="Projects")
        palace.add_wing(wing)

        retrieved = palace.get_wing("wing_1")
        assert retrieved is not None
        assert retrieved.name == "Projects"

    def test_add_room(self):
        """Test adding a room to a wing."""
        palace = Palace()
        wing = Wing(id="wing_1", name="Projects")
        palace.add_wing(wing)

        room = Room(id="room_1", name="Python", wing_id="wing_1")
        result = palace.add_room("wing_1", room)

        assert result is True
        assert len(palace.wings["wing_1"].rooms) == 1

    def test_add_room_nonexistent_wing(self):
        """Test adding room to nonexistent wing."""
        palace = Palace()
        room = Room(id="room_1", name="Python", wing_id="wing_1")

        result = palace.add_room("wing_1", room)
        assert result is False

    def test_get_room(self):
        """Test getting a room."""
        palace = Palace()
        wing = Wing(id="wing_1", name="Projects")
        palace.add_wing(wing)

        room = Room(id="room_1", name="Python", wing_id="wing_1")
        palace.add_room("wing_1", room)

        retrieved = palace.get_room("room_1")
        assert retrieved is not None
        assert retrieved.name == "Python"

    def test_get_room_by_path(self):
        """Test getting a room by path."""
        palace = Palace()
        wing = Wing(id="wing_1", name="Projects")
        palace.add_wing(wing)

        room = Room(id="room_1", name="Python", wing_id="wing_1")
        palace.add_room("wing_1", room)

        # Path should be /Projects/Python
        retrieved = palace.get_room_by_path("/Projects/Python")
        assert retrieved is not None

    def test_add_hall(self):
        """Test adding a hall."""
        palace = Palace()
        wing = Wing(id="wing_1", name="Projects")
        palace.add_wing(wing)

        room1 = Room(id="r1", name="Python", wing_id="wing_1")
        room2 = Room(id="r2", name="JavaScript", wing_id="wing_1")
        palace.add_room("wing_1", room1)
        palace.add_room("wing_1", room2)

        hall = Hall(id="h1", name="Connection", from_room="r1", to_room="r2")
        result = palace.add_hall("wing_1", hall)

        assert result is True
        assert len(palace.wings["wing_1"].halls) == 1

    def test_add_tunnel(self):
        """Test adding a tunnel."""
        palace = Palace()
        wing = Wing(id="wing_1", name="Projects")
        palace.add_wing(wing)

        room1 = Room(id="r1", name="Python", wing_id="wing_1")
        room2 = Room(id="r2", name="Database", wing_id="wing_1")
        palace.add_room("wing_1", room1)
        palace.add_room("wing_1", room2)

        tunnel = Tunnel(id="t1", name="Shortcut", from_location="r1", to_location="r2")
        palace.add_tunnel(tunnel)

        assert len(palace.tunnels) == 1
        assert "t1" in palace.get_room("r1").tunnels

    def test_place_item(self):
        """Test placing an item in a room."""
        palace = Palace()
        wing = Wing(id="wing_1", name="Projects")
        palace.add_wing(wing)

        room = Room(id="room_1", name="Python", wing_id="wing_1")
        palace.add_room("wing_1", room)

        result = palace.place_item("item_1", "room_1", keywords=["python", "code"])
        assert result is True

        # Check room has item
        retrieved = palace.get_room("room_1")
        assert "item_1" in retrieved.items

        # Check index
        assert palace.find_item("item_1") == "room_1"

    def test_remove_item(self):
        """Test removing an item."""
        palace = Palace()
        wing = Wing(id="wing_1", name="Projects")
        palace.add_wing(wing)

        room = Room(id="room_1", name="Python", wing_id="wing_1")
        palace.add_room("wing_1", room)
        palace.place_item("item_1", "room_1")

        result = palace.remove_item("item_1")
        assert result is True
        assert palace.find_item("item_1") is None

    def test_search_by_keyword(self):
        """Test searching by keyword."""
        palace = Palace()
        wing = Wing(id="wing_1", name="Projects")
        palace.add_wing(wing)

        room = Room(id="room_1", name="Python", wing_id="wing_1")
        palace.add_room("wing_1", room)
        palace.place_item("item_1", "room_1", keywords=["python", "code"])

        results = palace.search_by_keyword("python")
        assert "item_1" in results

    def test_search_by_room(self):
        """Test getting items in a room."""
        palace = Palace()
        wing = Wing(id="wing_1", name="Projects")
        palace.add_wing(wing)

        room = Room(id="room_1", name="Python", wing_id="wing_1")
        palace.add_room("wing_1", room)
        palace.place_item("item_1", "room_1")
        palace.place_item("item_2", "room_1")

        items = palace.search_by_room("room_1")
        assert len(items) == 2

    def test_navigate(self):
        """Test navigation between rooms."""
        palace = Palace()
        wing = Wing(id="wing_1", name="Projects")
        palace.add_wing(wing)

        room1 = Room(id="r1", name="Python", wing_id="wing_1")
        room2 = Room(id="r2", name="JavaScript", wing_id="wing_1")
        room3 = Room(id="r3", name="Database", wing_id="wing_1")
        palace.add_room("wing_1", room1)
        palace.add_room("wing_1", room2)
        palace.add_room("wing_1", room3)

        # r1 -> r2 -> r3
        hall1 = Hall(id="h1", name="Link", from_room="r1", to_room="r2")
        hall2 = Hall(id="h2", name="Link", from_room="r2", to_room="r3")
        palace.add_hall("wing_1", hall1)
        palace.add_hall("wing_1", hall2)

        path = palace.navigate("r1", "r3")
        assert path == ["r1", "r2", "r3"]

    def test_navigate_no_path(self):
        """Test navigation when no path exists."""
        palace = Palace()
        wing = Wing(id="wing_1", name="Projects")
        palace.add_wing(wing)

        room1 = Room(id="r1", name="Python", wing_id="wing_1")
        room2 = Room(id="r2", name="Isolated", wing_id="wing_1")
        palace.add_room("wing_1", room1)
        palace.add_room("wing_1", room2)

        path = palace.navigate("r1", "r2")
        assert path == []

    def test_navigate_with_tunnel(self):
        """Test navigation using tunnel shortcut."""
        palace = Palace()
        wing = Wing(id="wing_1", name="Projects")
        palace.add_wing(wing)

        room1 = Room(id="r1", name="Python", wing_id="wing_1")
        room5 = Room(id="r5", name="Database", wing_id="wing_1")
        palace.add_room("wing_1", room1)
        palace.add_room("wing_1", room5)

        tunnel = Tunnel(id="t1", name="Shortcut", from_location="r1", to_location="r5")
        palace.add_tunnel(tunnel)

        path = palace.navigate("r1", "r5")
        assert path == ["r1", "r5"]

    def test_get_all_items(self):
        """Test getting all items."""
        palace = Palace()
        wing = Wing(id="wing_1", name="Projects")
        palace.add_wing(wing)

        room1 = Room(id="r1", name="Python", wing_id="wing_1")
        room2 = Room(id="r2", name="JS", wing_id="wing_1")
        palace.add_room("wing_1", room1)
        palace.add_room("wing_1", room2)

        palace.place_item("item_1", "r1")
        palace.place_item("item_2", "r2")

        items = palace.get_all_items()
        assert len(items) == 2

    def test_get_stats(self):
        """Test getting statistics."""
        palace = Palace()
        wing = Wing(id="wing_1", name="Projects")
        palace.add_wing(wing)

        room = Room(id="r1", name="Python", wing_id="wing_1")
        palace.add_room("wing_1", room)
        palace.place_item("item_1", "r1")

        stats = palace.get_stats()
        assert stats["wings"] == 1
        assert stats["rooms"] == 1
        assert stats["items"] == 1

    def test_clear(self):
        """Test clearing palace."""
        palace = Palace()
        wing = Wing(id="wing_1", name="Projects")
        palace.add_wing(wing)

        room = Room(id="r1", name="Python", wing_id="wing_1")
        palace.add_room("wing_1", room)
        palace.place_item("item_1", "r1")

        palace.clear()
        assert len(palace.wings) == 0
        assert len(palace.tunnels) == 0

    def test_to_dict_and_from_dict(self):
        """Test serialization."""
        palace = Palace(name="Test Palace")
        wing = Wing(id="wing_1", name="Projects")
        palace.add_wing(wing)

        room = Room(id="r1", name="Python", wing_id="wing_1")
        palace.add_room("wing_1", room)

        tunnel = Tunnel(id="t1", name="Shortcut", from_location="r1", to_location="r2")
        palace.add_tunnel(tunnel)

        data = palace.to_dict()
        restored = Palace.from_dict(data)

        assert restored.name == "Test Palace"
        assert len(restored.wings) == 1
        assert len(restored.tunnels) == 1
