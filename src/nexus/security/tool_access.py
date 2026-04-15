"""Tool Access Control - Control which tools agents can use."""

from typing import Dict, List, Set, Optional
from dataclasses import dataclass, field
from enum import Enum


class AccessDecision(Enum):
    """Access decision for tool use."""

    ALLOW = "allow"
    DENY = "deny"
    REQUIRE_APPROVAL = "require_approval"


@dataclass
class ToolAccessConfig:
    """Configuration for tool access control."""

    default_decision: AccessDecision = AccessDecision.ALLOW
    require_approval_for: Set[str] = field(
        default_factory=lambda: {"execute_code", "delete_file", "network_request", "system_command"}
    )
    denied_tools: Set[str] = field(default_factory=set)
    allowed_tools: Optional[Set[str]] = None


class ToolAccessControl:
    """Control access to tools based on permissions."""

    def __init__(self, config: Optional[ToolAccessConfig] = None):
        self.config = config or ToolAccessConfig()
        self._role_permissions: Dict[str, Set[str]] = {}
        self._user_permissions: Dict[str, Set[str]] = {}
        self._approval_requests: Dict[str, List[Dict]] = {}

    def check_access(
        self,
        tool_name: str,
        user_id: Optional[str] = None,
        role: Optional[str] = None,
    ) -> AccessDecision:
        """Check if tool access is allowed."""
        if self.config.denied_tools and tool_name in self.config.denied_tools:
            return AccessDecision.DENY

        if self.config.allowed_tools is not None:
            if tool_name not in self.config.allowed_tools:
                return AccessDecision.DENY

        if role and role in self._role_permissions:
            role_perms = self._role_permissions[role]
            if role_perms and tool_name not in role_perms:
                return AccessDecision.DENY

        if user_id and user_id in self._user_permissions:
            user_perms = self._user_permissions[user_id]
            if user_perms and tool_name not in user_perms:
                return AccessDecision.DENY

        if tool_name in self.config.require_approval_for:
            return AccessDecision.REQUIRE_APPROVAL

        return self.config.default_decision

    def set_role_permissions(self, role: str, tools: Set[str]) -> None:
        """Set tools available to a role."""
        self._role_permissions[role] = tools

    def set_user_permissions(self, user_id: str, tools: Set[str]) -> None:
        """Set tools available to a user."""
        self._user_permissions[user_id] = tools

    def grant_tool(self, user_id: str, tool_name: str) -> None:
        """Grant a specific tool to a user."""
        if user_id not in self._user_permissions:
            self._user_permissions[user_id] = set()
        self._user_permissions[user_id].add(tool_name)

    def revoke_tool(self, user_id: str, tool_name: str) -> None:
        """Revoke a specific tool from a user."""
        if user_id in self._user_permissions:
            self._user_permissions[user_id].discard(tool_name)

    def request_approval(
        self,
        tool_name: str,
        user_id: str,
        context: Optional[Dict] = None,
    ) -> str:
        """Request approval for tool use."""
        import uuid

        request_id = str(uuid.uuid4())
        request = {
            "id": request_id,
            "tool_name": tool_name,
            "user_id": user_id,
            "context": context or {},
            "status": "pending",
        }

        if user_id not in self._approval_requests:
            self._approval_requests[user_id] = []
        self._approval_requests[user_id].append(request)

        return request_id

    def get_pending_approvals(self, user_id: str) -> List[Dict]:
        """Get pending approval requests for a user."""
        requests = self._approval_requests.get(user_id, [])
        return [r for r in requests if r["status"] == "pending"]

    def approve_request(self, request_id: str, approver: str) -> bool:
        """Approve a pending request."""
        for user_requests in self._approval_requests.values():
            for request in user_requests:
                if request["id"] == request_id:
                    request["status"] = "approved"
                    request["approver"] = approver
                    return True
        return False

    def deny_request(self, request_id: str, approver: str) -> bool:
        """Deny a pending request."""
        for user_requests in self._approval_requests.values():
            for request in user_requests:
                if request["id"] == request_id:
                    request["status"] = "denied"
                    request["approver"] = approver
                    return True
        return False
