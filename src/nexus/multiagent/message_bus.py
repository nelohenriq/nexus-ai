"""Message Bus - Inter-agent communication with pub/sub."""

import asyncio
import threading
import time
import logging
from typing import Dict, List, Any, Optional, Callable, Set
from dataclasses import dataclass, field
from enum import Enum
from collections import defaultdict
import uuid

logger = logging.getLogger(__name__)


class MessageType(Enum):
    """Types of messages."""

    DIRECT = "direct"
    BROADCAST = "broadcast"
    TOPIC = "topic"
    REQUEST = "request"
    RESPONSE = "response"
    ERROR = "error"


class MessagePriority(Enum):
    """Message priority levels."""

    LOW = 0
    NORMAL = 1
    HIGH = 2
    URGENT = 3


@dataclass
class Message:
    """A message in the bus."""

    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    sender: str = ""
    recipient: Optional[str] = None
    topic: Optional[str] = None
    content: Any = None
    message_type: MessageType = MessageType.DIRECT
    priority: MessagePriority = MessagePriority.NORMAL
    timestamp: float = field(default_factory=time.time)
    correlation_id: Optional[str] = None
    reply_to: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def reply(self, content: Any, message_type: MessageType = MessageType.RESPONSE) -> "Message":
        """Create a reply to this message."""
        return Message(
            sender=self.recipient or "",
            recipient=self.sender,
            content=content,
            message_type=message_type,
            correlation_id=self.correlation_id or self.id,
            reply_to=self.id,
        )


@dataclass
class Subscription:
    """A subscription to a topic."""

    agent_id: str
    topic: str
    callback: Optional[Callable] = None
    created_at: float = field(default_factory=time.time)


class MessageBus:
    """Pub/sub message bus for inter-agent communication."""

    def __init__(self, max_queue_size: int = 1000):
        self._queues: Dict[str, asyncio.Queue] = {}
        self._subscriptions: Dict[str, List[Subscription]] = defaultdict(list)
        self._pending_responses: Dict[str, asyncio.Future] = {}
        self._message_history: List[Message] = []
        self._max_history = 1000
        self._max_queue_size = max_queue_size
        self._lock = threading.RLock()
        self._stats = {
            "messages_sent": 0,
            "messages_delivered": 0,
            "messages_dropped": 0,
        }

    def register_agent(self, agent_id: str) -> asyncio.Queue:
        """Register an agent and get its message queue."""
        with self._lock:
            if agent_id not in self._queues:
                self._queues[agent_id] = asyncio.Queue(maxsize=self._max_queue_size)
                logger.info(f"Registered agent queue: {agent_id}")
            return self._queues[agent_id]

    def unregister_agent(self, agent_id: str) -> None:
        """Unregister an agent."""
        with self._lock:
            self._queues.pop(agent_id, None)

            topics_to_remove = []
            for topic, subs in self._subscriptions.items():
                subs.discard(next((s for s in subs if s.agent_id == agent_id), None))
                if not subs:
                    topics_to_remove.append(topic)

            for topic in topics_to_remove:
                del self._subscriptions[topic]

            logger.info(f"Unregistered agent: {agent_id}")

    async def send(self, message: Message) -> bool:
        """Send a message."""
        self._stats["messages_sent"] += 1

        if message.message_type == MessageType.DIRECT:
            return await self._send_direct(message)
        elif message.message_type == MessageType.BROADCAST:
            return await self._send_broadcast(message)
        elif message.message_type == MessageType.TOPIC:
            return await self._send_topic(message)
        elif message.message_type == MessageType.REQUEST:
            return await self._send_request(message)
        else:
            return await self._send_direct(message)

    async def _send_direct(self, message: Message) -> bool:
        """Send direct message to recipient."""
        if not message.recipient:
            logger.warning("Direct message has no recipient")
            return False

        with self._lock:
            queue = self._queues.get(message.recipient)
            if not queue:
                logger.warning(f"Agent {message.recipient} not registered")
                self._stats["messages_dropped"] += 1
                return False

            try:
                queue.put_nowait(message)
                self._stats["messages_delivered"] += 1
                self._add_to_history(message)
                return True
            except asyncio.QueueFull:
                logger.warning(f"Queue full for {message.recipient}")
                self._stats["messages_dropped"] += 1
                return False

    async def _send_broadcast(self, message: Message) -> bool:
        """Broadcast to all agents."""
        delivered = 0

        with self._lock:
            recipients = list(self._queues.keys())

        for agent_id in recipients:
            if agent_id != message.sender:
                msg_copy = Message(
                    id=str(uuid.uuid4()),
                    sender=message.sender,
                    recipient=agent_id,
                    content=message.content,
                    message_type=MessageType.BROADCAST,
                    priority=message.priority,
                    metadata=message.metadata.copy(),
                )
                if await self._send_direct(msg_copy):
                    delivered += 1

        return delivered > 0

    async def _send_topic(self, message: Message) -> bool:
        """Send to topic subscribers."""
        if not message.topic:
            return False

        delivered = 0

        with self._lock:
            subs = list(self._subscriptions.get(message.topic, []))

        for sub in subs:
            if sub.agent_id != message.sender:
                msg_copy = Message(
                    id=str(uuid.uuid4()),
                    sender=message.sender,
                    recipient=sub.agent_id,
                    topic=message.topic,
                    content=message.content,
                    message_type=MessageType.TOPIC,
                    priority=message.priority,
                    metadata=message.metadata.copy(),
                )
                if await self._send_direct(msg_copy):
                    delivered += 1

                    if sub.callback:
                        try:
                            if asyncio.iscoroutinefunction(sub.callback):
                                await sub.callback(msg_copy)
                            else:
                                sub.callback(msg_copy)
                        except Exception as e:
                            logger.error(f"Callback error: {e}")

        return delivered > 0

    async def _send_request(self, message: Message) -> bool:
        """Send request and wait for response."""
        if not message.recipient:
            return False

        correlation_id = message.id

        loop = asyncio.get_event_loop()
        future = loop.create_future()
        self._pending_responses[correlation_id] = future

        message.correlation_id = correlation_id

        if not await self._send_direct(message):
            del self._pending_responses[correlation_id]
            return False

        return True

    async def request(
        self,
        sender: str,
        recipient: str,
        content: Any,
        timeout: float = 30.0,
    ) -> Optional[Message]:
        """Send request and wait for response."""
        correlation_id = str(uuid.uuid4())

        loop = asyncio.get_event_loop()
        future = loop.create_future()
        self._pending_responses[correlation_id] = future

        message = Message(
            sender=sender,
            recipient=recipient,
            content=content,
            message_type=MessageType.REQUEST,
            correlation_id=correlation_id,
        )

        if not await self._send_direct(message):
            del self._pending_responses[correlation_id]
            return None

        try:
            response = await asyncio.wait_for(future, timeout=timeout)
            return response
        except asyncio.TimeoutError:
            del self._pending_responses[correlation_id]
            logger.warning(f"Request {correlation_id} timed out")
            return None

    async def respond(self, response: Message) -> bool:
        """Send response to a request."""
        if response.correlation_id and response.correlation_id in self._pending_responses:
            future = self._pending_responses.pop(response.correlation_id)
            if not future.done():
                future.set_result(response)

        return await self._send_direct(response)

    def subscribe(
        self,
        agent_id: str,
        topic: str,
        callback: Optional[Callable] = None,
    ) -> Subscription:
        """Subscribe to a topic."""
        with self._lock:
            sub = Subscription(
                agent_id=agent_id,
                topic=topic,
                callback=callback,
            )
            self._subscriptions[topic].append(sub)
            logger.info(f"Agent {agent_id} subscribed to {topic}")
            return sub

    def unsubscribe(self, agent_id: str, topic: Optional[str] = None) -> int:
        """Unsubscribe from topic(s)."""
        count = 0
        with self._lock:
            if topic:
                before = len(self._subscriptions[topic])
                self._subscriptions[topic] = [
                    s for s in self._subscriptions[topic] if s.agent_id != agent_id
                ]
                count = before - len(self._subscriptions[topic])
            else:
                for t in list(self._subscriptions.keys()):
                    before = len(self._subscriptions[t])
                    self._subscriptions[t] = [
                        s for s in self._subscriptions[t] if s.agent_id != agent_id
                    ]
                    count += before - len(self._subscriptions[t])

        return count

    async def receive(self, agent_id: str, timeout: float = 1.0) -> Optional[Message]:
        """Receive a message for an agent."""
        queue = self._queues.get(agent_id)
        if not queue:
            return None

        try:
            message = await asyncio.wait_for(queue.get(), timeout=timeout)
            return message
        except asyncio.TimeoutError:
            return None

    def get_queue_size(self, agent_id: str) -> int:
        """Get message queue size for an agent."""
        queue = self._queues.get(agent_id)
        return queue.qsize() if queue else 0

    def _add_to_history(self, message: Message) -> None:
        """Add message to history."""
        self._message_history.append(message)
        if len(self._message_history) > self._max_history:
            self._message_history = self._message_history[-self._max_history :]

    def get_history(
        self,
        agent_id: Optional[str] = None,
        topic: Optional[str] = None,
        limit: int = 100,
    ) -> List[Message]:
        """Get message history."""
        messages = self._message_history.copy()

        if agent_id:
            messages = [m for m in messages if m.sender == agent_id or m.recipient == agent_id]
        if topic:
            messages = [m for m in messages if m.topic == topic]

        return messages[-limit:]

    def get_stats(self) -> Dict[str, Any]:
        """Get bus statistics."""
        with self._lock:
            return {
                **self._stats,
                "registered_agents": len(self._queues),
                "active_topics": len(self._subscriptions),
                "total_subscriptions": sum(len(s) for s in self._subscriptions.values()),
                "history_size": len(self._message_history),
                "pending_responses": len(self._pending_responses),
            }

    def clear(self) -> None:
        """Clear all state."""
        with self._lock:
            self._queues.clear()
            self._subscriptions.clear()
            self._pending_responses.clear()
            self._message_history.clear()
