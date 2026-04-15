"""Unit tests for Message Bus."""

import pytest
import asyncio
from nexus.multiagent.message_bus import (
    MessageBus,
    Message,
    MessageType,
    MessagePriority,
    Subscription,
)


class TestMessage:
    """Tests for Message."""

    def test_message_creation(self):
        """Test creating a message."""
        msg = Message(
            sender="agent1",
            recipient="agent2",
            content="Hello",
        )

        assert msg.sender == "agent1"
        assert msg.recipient == "agent2"
        assert msg.content == "Hello"
        assert msg.message_type == MessageType.DIRECT

    def test_message_reply(self):
        """Test creating a reply message."""
        msg = Message(
            sender="agent1",
            recipient="agent2",
            content="Request",
            message_type=MessageType.REQUEST,
        )

        reply = msg.reply("Response")

        assert reply.sender == "agent2"
        assert reply.recipient == "agent1"
        assert reply.content == "Response"
        assert reply.message_type == MessageType.RESPONSE
        assert reply.reply_to == msg.id


class TestMessageBus:
    """Tests for MessageBus."""

    @pytest.mark.asyncio
    async def test_register_agent(self):
        """Test agent registration."""
        bus = MessageBus()
        queue = bus.register_agent("agent1")

        assert queue is not None
        stats = bus.get_stats()
        assert stats["registered_agents"] == 1

    @pytest.mark.asyncio
    async def test_unregister_agent(self):
        """Test agent unregistration."""
        bus = MessageBus()
        bus.register_agent("agent1")
        bus.unregister_agent("agent1")

        stats = bus.get_stats()
        assert stats["registered_agents"] == 0

    @pytest.mark.asyncio
    async def test_send_direct_message(self):
        """Test sending direct message."""
        bus = MessageBus()
        bus.register_agent("agent1")
        bus.register_agent("agent2")

        msg = Message(
            sender="agent1",
            recipient="agent2",
            content="Hello",
        )

        result = await bus.send(msg)
        assert result is True

        queue = bus.get_queue_size("agent2")
        assert queue == 1

    @pytest.mark.asyncio
    async def test_receive_message(self):
        """Test receiving a message."""
        bus = MessageBus()
        bus.register_agent("agent1")
        bus.register_agent("agent2")

        msg = Message(
            sender="agent1",
            recipient="agent2",
            content="Hello",
        )
        await bus.send(msg)

        received = await bus.receive("agent2", timeout=1.0)
        assert received is not None
        assert received.content == "Hello"

    @pytest.mark.asyncio
    async def test_broadcast_message(self):
        """Test broadcasting a message."""
        bus = MessageBus()
        bus.register_agent("agent1")
        bus.register_agent("agent2")
        bus.register_agent("agent3")

        msg = Message(
            sender="agent1",
            content="Broadcast",
            message_type=MessageType.BROADCAST,
        )

        result = await bus.send(msg)
        assert result is True

        assert bus.get_queue_size("agent2") == 1
        assert bus.get_queue_size("agent3") == 1
        assert bus.get_queue_size("agent1") == 0

    @pytest.mark.asyncio
    async def test_topic_publish_subscribe(self):
        """Test pub/sub messaging."""
        bus = MessageBus()
        bus.register_agent("agent1")
        bus.register_agent("agent2")

        bus.subscribe("agent2", "news")

        msg = Message(
            sender="agent1",
            topic="news",
            content="Breaking news!",
            message_type=MessageType.TOPIC,
        )

        result = await bus.send(msg)
        assert result is True

        received = await bus.receive("agent2", timeout=1.0)
        assert received is not None
        assert received.topic == "news"

    @pytest.mark.asyncio
    async def test_unsubscribe(self):
        """Test unsubscribing from topic."""
        bus = MessageBus()
        bus.register_agent("agent1")
        bus.register_agent("agent2")

        bus.subscribe("agent2", "news")
        count = bus.unsubscribe("agent2", "news")
        assert count == 1

    @pytest.mark.asyncio
    async def test_request_response(self):
        """Test request/response pattern."""
        bus = MessageBus()
        bus.register_agent("agent1")
        bus.register_agent("agent2")

        async def responder():
            msg = await bus.receive("agent2", timeout=2.0)
            if msg:
                response = msg.reply("Response data")
                await bus.respond(response)

        asyncio.create_task(responder())

        response = await bus.request(
            sender="agent1",
            recipient="agent2",
            content="Request data",
            timeout=2.0,
        )

        assert response is not None
        assert response.content == "Response data"

    @pytest.mark.asyncio
    async def test_message_history(self):
        """Test message history."""
        bus = MessageBus()
        bus.register_agent("agent1")
        bus.register_agent("agent2")

        msg = Message(sender="agent1", recipient="agent2", content="Test")
        await bus.send(msg)

        history = bus.get_history()
        assert len(history) == 1
        assert history[0].content == "Test"

    @pytest.mark.asyncio
    async def test_queue_full(self):
        """Test queue full handling."""
        bus = MessageBus(max_queue_size=2)
        bus.register_agent("agent1")
        bus.register_agent("agent2")

        for i in range(3):
            msg = Message(sender="agent1", recipient="agent2", content=f"Msg {i}")
            await bus.send(msg)

        stats = bus.get_stats()
        assert stats["messages_dropped"] == 1

    @pytest.mark.asyncio
    async def test_get_stats(self):
        """Test getting bus statistics."""
        bus = MessageBus()
        bus.register_agent("agent1")
        bus.register_agent("agent2")
        bus.subscribe("agent2", "topic1")

        stats = bus.get_stats()
        assert stats["registered_agents"] == 2
        assert stats["active_topics"] == 1

    @pytest.mark.asyncio
    async def test_clear_bus(self):
        """Test clearing the bus."""
        bus = MessageBus()
        bus.register_agent("agent1")
        bus.subscribe("agent1", "topic")

        bus.clear()

        stats = bus.get_stats()
        assert stats["registered_agents"] == 0
        assert stats["active_topics"] == 0

    @pytest.mark.asyncio
    async def test_message_to_unregistered_agent(self):
        """Test sending to unregistered agent."""
        bus = MessageBus()
        bus.register_agent("agent1")

        msg = Message(sender="agent1", recipient="agent2", content="Test")
        result = await bus.send(msg)

        assert result is False
        stats = bus.get_stats()
        assert stats["messages_dropped"] == 1

    @pytest.mark.asyncio
    async def test_callback_on_topic(self):
        """Test callback on topic message."""
        bus = MessageBus()
        bus.register_agent("agent1")
        bus.register_agent("agent2")

        called = []

        async def callback(msg):
            called.append(msg.content)

        bus.subscribe("agent2", "updates", callback=callback)

        msg = Message(
            sender="agent1", topic="updates", content="Update!", message_type=MessageType.TOPIC
        )
        await bus.send(msg)

        await asyncio.sleep(0.1)
        assert "Update!" in called
