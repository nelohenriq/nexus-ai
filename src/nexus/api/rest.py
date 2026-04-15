"""REST API - FastAPI backend with OpenAPI documentation."""

import json
import time
import logging
import asyncio
from typing import Dict, List, Optional, Any, Callable, Tuple
from dataclasses import dataclass, field
from enum import Enum
from functools import wraps

logger = logging.getLogger(__name__)

try:
    from fastapi import FastAPI, Request, Response, HTTPException, Depends
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.responses import JSONResponse
    from pydantic import BaseModel

    FASTAPI_AVAILABLE = True
except ImportError:
    FASTAPI_AVAILABLE = False
    BaseModel = object


class AuthMethod(Enum):
    """Authentication methods."""

    NONE = "none"
    API_KEY = "api_key"
    JWT = "jwt"
    BASIC = "basic"


class RateLimitStrategy(Enum):
    """Rate limiting strategies."""

    FIXED_WINDOW = "fixed_window"
    SLIDING_WINDOW = "sliding_window"
    TOKEN_BUCKET = "token_bucket"


@dataclass
class APIKey:
    """An API key for authentication."""

    key: str
    name: str
    permissions: List[str] = field(default_factory=list)
    rate_limit: int = 100
    created_at: float = field(default_factory=time.time)
    expires_at: Optional[float] = None
    is_active: bool = True


@dataclass
class RateLimitInfo:
    """Rate limit information for a client."""

    requests: int = 0
    window_start: float = field(default_factory=time.time)
    reset_at: float = 0.0


if FASTAPI_AVAILABLE:

    class MessageRequest(BaseModel):
        request: str
        context: Optional[Dict[str, Any]] = None

    class MessageResponse(BaseModel):
        response: str
        agent_id: str
        conversation_id: str
        metadata: Dict[str, Any] = {}

    class AgentInfo(BaseModel):
        id: str
        name: str
        status: str
        capabilities: List[str] = []

    class ConversationInfo(BaseModel):
        id: str
        agent_id: str
        message_count: int
        created_at: float

    class SearchResult(BaseModel):
        query: str
        results: List[Dict[str, Any]]
        total: int

    class ErrorResponse(BaseModel):
        error: str
        detail: Optional[str] = None
        code: Optional[str] = None


class RESTAPI:
    """REST API with FastAPI backend."""

    def __init__(
        self,
        title: str = "NEXUS API",
        version: str = "1.0.0",
        auth_method: AuthMethod = AuthMethod.NONE,
        rate_limit_strategy: RateLimitStrategy = RateLimitStrategy.SLIDING_WINDOW,
        default_rate_limit: int = 100,
    ):
        if not FASTAPI_AVAILABLE:
            raise ImportError("FastAPI is not installed. Install with: pip install fastapi")

        self._title = title
        self._version = version
        self._auth_method = auth_method
        self._rate_limit_strategy = rate_limit_strategy
        self._default_rate_limit = default_rate_limit

        self._app = FastAPI(
            title=title,
            version=version,
            description="NEXUS Framework REST API",
        )

        self._api_keys: Dict[str, APIKey] = {}
        self._rate_limits: Dict[str, RateLimitInfo] = {}
        self._agents: Dict[str, Dict[str, Any]] = {}
        self._conversations: Dict[str, Dict[str, Any]] = {}
        self._message_handlers: Dict[str, Callable] = {}

        self._setup_middleware()
        self._setup_routes()

        self._stats = {
            "requests_total": 0,
            "requests_success": 0,
            "requests_error": 0,
            "requests_rate_limited": 0,
            "requests_unauthorized": 0,
        }

    def _setup_middleware(self) -> None:
        """Setup CORS and other middleware."""
        self._app.add_middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    def _setup_routes(self) -> None:
        """Setup API routes."""

        @self._app.get("/")
        async def root():
            return {"name": self._title, "version": self._version, "status": "running"}

        @self._app.get("/health")
        async def health():
            return {"status": "healthy", "timestamp": time.time()}

        @self._app.get("/stats")
        async def stats():
            return self._stats.copy()

        @self._app.get("/agents")
        async def list_agents():
            return list(self._agents.values())

        @self._app.get("/agents/{agent_id}")
        async def get_agent(agent_id: str):
            if agent_id not in self._agents:
                raise HTTPException(status_code=404, detail="Agent not found")
            return self._agents[agent_id]

        @self._app.post("/agents")
        async def create_agent(agent: AgentInfo):
            self._agents[agent.id] = agent.dict()
            return {"id": agent.id, "status": "created"}

        @self._app.delete("/agents/{agent_id}")
        async def delete_agent(agent_id: str):
            if agent_id not in self._agents:
                raise HTTPException(status_code=404, detail="Agent not found")
            del self._agents[agent_id]
            return {"id": agent_id, "status": "deleted"}

        @self._app.get("/conversations")
        async def list_conversations():
            return list(self._conversations.values())

        @self._app.get("/conversations/{conversation_id}")
        async def get_conversation(conversation_id: str):
            if conversation_id not in self._conversations:
                raise HTTPException(status_code=404, detail="Conversation not found")
            return self._conversations[conversation_id]

        @self._app.post("/conversations/{conversation_id}/messages")
        async def send_message(conversation_id: str, request: MessageRequest):
            self._stats["requests_total"] += 1

            if conversation_id not in self._conversations:
                raise HTTPException(status_code=404, detail="Conversation not found")

            conversation = self._conversations[conversation_id]
            agent_id = conversation.get("agent_id")

            if agent_id in self._message_handlers:
                handler = self._message_handlers[agent_id]
                try:
                    if asyncio.iscoroutinefunction(handler):
                        response = await handler(request.request, request.context)
                    else:
                        response = handler(request.request, request.context)
                    self._stats["requests_success"] += 1
                    return {
                        "response": response,
                        "agent_id": agent_id,
                        "conversation_id": conversation_id,
                    }
                except Exception as e:
                    self._stats["requests_error"] += 1
                    raise HTTPException(status_code=500, detail=str(e))

            self._stats["requests_success"] += 1
            return {
                "response": "No handler registered",
                "agent_id": agent_id,
                "conversation_id": conversation_id,
            }

        @self._app.post("/conversations")
        async def create_conversation(conv: ConversationInfo):
            self._conversations[conv.id] = conv.dict()
            return {"id": conv.id, "status": "created"}

        @self._app.delete("/conversations/{conversation_id}")
        async def delete_conversation(conversation_id: str):
            if conversation_id not in self._conversations:
                raise HTTPException(status_code=404, detail="Conversation not found")
            del self._conversations[conversation_id]
            return {"id": conversation_id, "status": "deleted"}

    @property
    def app(self):
        """Get the FastAPI app instance."""
        return self._app

    def register_message_handler(self, agent_id: str, handler: Callable) -> None:
        """Register a message handler for an agent."""
        self._message_handlers[agent_id] = handler

    def unregister_message_handler(self, agent_id: str) -> bool:
        """Unregister a message handler."""
        if agent_id in self._message_handlers:
            del self._message_handlers[agent_id]
            return True
        return False

    def create_api_key(
        self,
        name: str,
        permissions: Optional[List[str]] = None,
        rate_limit: Optional[int] = None,
        expires_in: Optional[float] = None,
    ) -> APIKey:
        """Create a new API key."""
        import secrets

        key = secrets.token_urlsafe(32)

        api_key = APIKey(
            key=key,
            name=name,
            permissions=permissions or [],
            rate_limit=rate_limit or self._default_rate_limit,
            expires_at=time.time() + expires_in if expires_in else None,
        )

        self._api_keys[key] = api_key
        return api_key

    def validate_api_key(self, key: str) -> Optional[APIKey]:
        """Validate an API key."""
        if key not in self._api_keys:
            return None

        api_key = self._api_keys[key]

        if not api_key.is_active:
            return None

        if api_key.expires_at and api_key.expires_at < time.time():
            return None

        return api_key

    def revoke_api_key(self, key: str) -> bool:
        """Revoke an API key."""
        if key in self._api_keys:
            self._api_keys[key].is_active = False
            return True
        return False

    def check_rate_limit(self, client_id: str, limit: Optional[int] = None) -> Tuple[bool, int]:
        """Check rate limit for a client."""
        limit = limit or self._default_rate_limit
        now = time.time()

        if client_id not in self._rate_limits:
            self._rate_limits[client_id] = RateLimitInfo()

        rate_info = self._rate_limits[client_id]

        if self._rate_limit_strategy == RateLimitStrategy.FIXED_WINDOW:
            if now - rate_info.window_start >= 60:
                rate_info.requests = 0
                rate_info.window_start = now

            if rate_info.requests >= limit:
                rate_info.reset_at = rate_info.window_start + 60
                return False, 0

            rate_info.requests += 1
            return True, limit - rate_info.requests

        elif self._rate_limit_strategy == RateLimitStrategy.SLIDING_WINDOW:
            if rate_info.requests >= limit:
                reset = rate_info.window_start + 60
                if now - rate_info.window_start >= 60:
                    rate_info.requests = 1
                    rate_info.window_start = now
                    return True, limit - 1
                rate_info.reset_at = reset
                return False, 0

            rate_info.requests += 1
            return True, limit - rate_info.requests

        return True, limit

    def get_rate_limit_headers(self, client_id: str, limit: int) -> Dict[str, str]:
        """Get rate limit headers for response."""
        rate_info = self._rate_limits.get(client_id)

        if rate_info:
            remaining = max(0, limit - rate_info.requests)
            reset = int(rate_info.reset_at if rate_info.reset_at else rate_info.window_start + 60)
        else:
            remaining = limit
            reset = int(time.time() + 60)

        return {
            "X-RateLimit-Limit": str(limit),
            "X-RateLimit-Remaining": str(remaining),
            "X-RateLimit-Reset": str(reset),
        }

    def get_stats(self) -> Dict[str, Any]:
        """Get API statistics."""
        return {
            **self._stats,
            "total_agents": len(self._agents),
            "total_conversations": len(self._conversations),
            "total_api_keys": len(self._api_keys),
            "active_api_keys": len([k for k in self._api_keys.values() if k.is_active]),
        }

    def run(self, host: str = "0.0.0.0", port: int = 8000) -> None:
        """Run the API server."""
        import uvicorn

        uvicorn.run(self._app, host=host, port=port)
