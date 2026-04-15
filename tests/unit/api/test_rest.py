"""Unit tests for REST API."""

import pytest
import time

from nexus.api.rest import (
    RESTAPI,
    APIKey,
    AuthMethod,
    RateLimitStrategy,
)

FASTAPI_AVAILABLE = True
try:
    from fastapi.testclient import TestClient
except ImportError:
    FASTAPI_AVAILABLE = False


@pytest.mark.skipif(not FASTAPI_AVAILABLE, reason="FastAPI not installed")
class TestRESTAPI:
    """Tests for RESTAPI."""

    def test_init(self):
        """Test initialization."""
        api = RESTAPI()
        assert api._title == "NEXUS API"
        assert api._version == "1.0.0"

    def test_init_with_params(self):
        """Test initialization with parameters."""
        api = RESTAPI(
            title="Custom API",
            version="2.0.0",
            auth_method=AuthMethod.API_KEY,
        )
        assert api._title == "Custom API"
        assert api._version == "2.0.0"

    def test_app_property(self):
        """Test app property."""
        api = RESTAPI()
        app = api.app
        assert app is not None

    def test_create_api_key(self):
        """Test creating an API key."""
        api = RESTAPI()
        key = api.create_api_key(
            name="test_key",
            permissions=["read", "write"],
            rate_limit=100,
        )

        assert key.name == "test_key"
        assert "read" in key.permissions
        assert key.rate_limit == 100
        assert key.is_active is True

    def test_create_api_key_with_expiry(self):
        """Test creating an API key with expiry."""
        api = RESTAPI()
        key = api.create_api_key(
            name="temp_key",
            expires_in=3600,
        )

        assert key.expires_at is not None
        assert key.expires_at > time.time()

    def test_validate_api_key(self):
        """Test validating an API key."""
        api = RESTAPI()
        key = api.create_api_key("test_key")

        validated = api.validate_api_key(key.key)
        assert validated is not None
        assert validated.name == "test_key"

    def test_validate_nonexistent_key(self):
        """Test validating nonexistent key."""
        api = RESTAPI()
        validated = api.validate_api_key("nonexistent")
        assert validated is None

    def test_validate_inactive_key(self):
        """Test validating inactive key."""
        api = RESTAPI()
        key = api.create_api_key("test_key")
        key.is_active = False

        validated = api.validate_api_key(key.key)
        assert validated is None

    def test_revoke_api_key(self):
        """Test revoking an API key."""
        api = RESTAPI()
        key = api.create_api_key("test_key")

        result = api.revoke_api_key(key.key)
        assert result is True
        assert api._api_keys[key.key].is_active is False

    def test_revoke_nonexistent_key(self):
        """Test revoking nonexistent key."""
        api = RESTAPI()
        result = api.revoke_api_key("nonexistent")
        assert result is False

    def test_check_rate_limit_fixed_window(self):
        """Test rate limiting with fixed window."""
        api = RESTAPI(rate_limit_strategy=RateLimitStrategy.FIXED_WINDOW, default_rate_limit=2)

        ok, remaining = api.check_rate_limit("client1")
        assert ok is True
        assert remaining == 1

        ok, remaining = api.check_rate_limit("client1")
        assert ok is True
        assert remaining == 0

        ok, remaining = api.check_rate_limit("client1")
        assert ok is False

    def test_get_rate_limit_headers(self):
        """Test getting rate limit headers."""
        api = RESTAPI()
        headers = api.get_rate_limit_headers("client1", 100)

        assert "X-RateLimit-Limit" in headers
        assert "X-RateLimit-Remaining" in headers
        assert "X-RateLimit-Reset" in headers

    def test_register_message_handler(self):
        """Test registering a message handler."""
        api = RESTAPI()

        def handler(msg, ctx):
            return "response"

        api.register_message_handler("agent1", handler)
        assert "agent1" in api._message_handlers

    def test_unregister_message_handler(self):
        """Test unregistering a message handler."""
        api = RESTAPI()
        api._message_handlers["agent1"] = lambda m, c: "response"

        result = api.unregister_message_handler("agent1")
        assert result is True
        assert "agent1" not in api._message_handlers

    def test_get_stats(self):
        """Test getting statistics."""
        api = RESTAPI()
        stats = api.get_stats()

        assert "requests_total" in stats
        assert "total_agents" in stats
        assert "total_conversations" in stats


@pytest.mark.skipif(not FASTAPI_AVAILABLE, reason="FastAPI not installed")
class TestRESTAPIEndpoints:
    """Tests for REST API endpoints."""

    def test_root_endpoint(self):
        """Test root endpoint."""
        api = RESTAPI()
        client = TestClient(api.app)

        response = client.get("/")
        assert response.status_code == 200
        assert response.json()["name"] == "NEXUS API"

    def test_health_endpoint(self):
        """Test health endpoint."""
        api = RESTAPI()
        client = TestClient(api.app)

        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "healthy"

    def test_stats_endpoint(self):
        """Test stats endpoint."""
        api = RESTAPI()
        client = TestClient(api.app)

        response = client.get("/stats")
        assert response.status_code == 200
        assert "requests_total" in response.json()

    def test_list_agents_empty(self):
        """Test listing agents when empty."""
        api = RESTAPI()
        client = TestClient(api.app)

        response = client.get("/agents")
        assert response.status_code == 200
        assert response.json() == []

    def test_create_agent(self):
        """Test creating an agent."""
        api = RESTAPI()
        client = TestClient(api.app)

        response = client.post(
            "/agents",
            json={
                "id": "agent1",
                "name": "Test Agent",
                "status": "active",
                "capabilities": ["chat"],
            },
        )
        assert response.status_code == 200
        assert response.json()["status"] == "created"

    def test_get_agent(self):
        """Test getting an agent."""
        api = RESTAPI()
        client = TestClient(api.app)

        client.post(
            "/agents",
            json={
                "id": "agent1",
                "name": "Test Agent",
                "status": "active",
            },
        )

        response = client.get("/agents/agent1")
        assert response.status_code == 200
        assert response.json()["id"] == "agent1"

    def test_get_nonexistent_agent(self):
        """Test getting nonexistent agent."""
        api = RESTAPI()
        client = TestClient(api.app)

        response = client.get("/agents/nonexistent")
        assert response.status_code == 404

    def test_delete_agent(self):
        """Test deleting an agent."""
        api = RESTAPI()
        client = TestClient(api.app)

        client.post(
            "/agents",
            json={
                "id": "agent1",
                "name": "Test Agent",
                "status": "active",
            },
        )

        response = client.delete("/agents/agent1")
        assert response.status_code == 200

        response = client.get("/agents/agent1")
        assert response.status_code == 404

    def test_list_conversations_empty(self):
        """Test listing conversations when empty."""
        api = RESTAPI()
        client = TestClient(api.app)

        response = client.get("/conversations")
        assert response.status_code == 200
        assert response.json() == []

    def test_create_conversation(self):
        """Test creating a conversation."""
        api = RESTAPI()
        client = TestClient(api.app)

        response = client.post(
            "/conversations",
            json={
                "id": "conv1",
                "agent_id": "agent1",
                "message_count": 0,
                "created_at": time.time(),
            },
        )
        assert response.status_code == 200
        assert response.json()["status"] == "created"

    def test_send_message(self):
        """Test sending a message."""
        api = RESTAPI()
        client = TestClient(api.app)

        client.post(
            "/conversations",
            json={
                "id": "conv1",
                "agent_id": "agent1",
                "message_count": 0,
                "created_at": time.time(),
            },
        )

        response = client.post(
            "/conversations/conv1/messages",
            json={
                "request": "Hello",
                "context": {},
            },
        )
        assert response.status_code == 200
        assert response.json()["status"] == "created"

    def test_send_message(self):
        """Test sending a message."""
        api = RESTAPI()
        client = TestClient(api.app)

        response = client.post(
            "/conversations",
            json={
                "id": "conv1",
                "agent_id": "agent1",
                "message_count": 0,
                "created_at": time.time(),
            },
        )
        assert response.status_code == 200

        response = client.post(
            "/conversations/conv1/messages",
            json={
                "request": "Hello",
                "context": {},
            },
        )
        assert response.status_code == 200


class TestAPIKey:
    """Tests for APIKey dataclass."""

    def test_defaults(self):
        """Test default values."""
        key = APIKey(key="test", name="Test Key")

        assert key.key == "test"
        assert key.name == "Test Key"
        assert key.permissions == []
        assert key.rate_limit == 100
        assert key.is_active is True

    def test_with_expiry(self):
        """Test with expiry."""
        key = APIKey(
            key="test",
            name="Test Key",
            expires_at=time.time() + 3600,
        )

        assert key.expires_at is not None


class TestAuthMethod:
    """Tests for AuthMethod enum."""

    def test_values(self):
        """Test enum values."""
        assert AuthMethod.NONE.value == "none"
        assert AuthMethod.API_KEY.value == "api_key"
        assert AuthMethod.JWT.value == "jwt"
        assert AuthMethod.BASIC.value == "basic"


class TestRateLimitStrategy:
    """Tests for RateLimitStrategy enum."""

    def test_values(self):
        """Test enum values."""
        assert RateLimitStrategy.FIXED_WINDOW.value == "fixed_window"
        assert RateLimitStrategy.SLIDING_WINDOW.value == "sliding_window"
        assert RateLimitStrategy.TOKEN_BUCKET.value == "token_bucket"
