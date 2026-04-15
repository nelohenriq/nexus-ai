"""Access Control List (ACL) Module - Resource-level permissions."""

from typing import Dict, List, Optional, Set, Any
from dataclasses import dataclass, field
from enum import Enum
import threading
import logging

logger = logging.getLogger(__name__)


class Permission(Enum):
    """Permission types."""

    READ = "read"
    WRITE = "write"
    DELETE = "delete"
    EXECUTE = "execute"
    ADMIN = "admin"


@dataclass
class Resource:
    """A protected resource."""

    id: str
    name: str
    resource_type: str
    parent_id: Optional[str] = None
    owner: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "name": self.name,
            "resource_type": self.resource_type,
            "parent_id": self.parent_id,
            "owner": self.owner,
            "metadata": self.metadata,
        }


@dataclass
class ACE:
    """Access Control Entry - Single permission rule."""

    principal: str  # User or role ID
    resource_id: str
    permissions: Set[Permission]
    inherited: bool = False
    deny: bool = False  # Deny ACE takes precedence

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "principal": self.principal,
            "resource_id": self.resource_id,
            "permissions": [p.value for p in self.permissions],
            "inherited": self.inherited,
            "deny": self.deny,
        }


@dataclass
class ACL:
    """Access Control List for a resource."""

    resource_id: str
    entries: List[ACE] = field(default_factory=list)

    def add_entry(self, ace: ACE) -> None:
        """Add an ACE to the ACL."""
        self.entries.append(ace)

    def remove_entry(self, principal: str) -> bool:
        """Remove ACE for a principal."""
        initial_len = len(self.entries)
        self.entries = [e for e in self.entries if e.principal != principal]
        return len(self.entries) < initial_len

    def get_entries(self, principal: Optional[str] = None) -> List[ACE]:
        """Get ACEs, optionally filtered by principal."""
        if principal:
            return [e for e in self.entries if e.principal == principal]
        return self.entries.copy()

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "resource_id": self.resource_id,
            "entries": [e.to_dict() for e in self.entries],
        }


class AccessControl:
    """Access Control with resource hierarchy and permission inheritance."""

    def __init__(self):
        self._resources: Dict[str, Resource] = {}
        self._acls: Dict[str, ACL] = {}
        self._hierarchy: Dict[str, List[str]] = {}  # parent -> children
        self._lock = threading.RLock()
        self._stats = {
            "permission_checks": 0,
            "granted": 0,
            "denied": 0,
            "inheritance_resolutions": 0,
        }

    def register_resource(
        self,
        resource_id: str,
        name: str,
        resource_type: str,
        parent_id: Optional[str] = None,
        owner: Optional[str] = None,
    ) -> Resource:
        """Register a resource in the hierarchy."""
        with self._lock:
            resource = Resource(
                id=resource_id,
                name=name,
                resource_type=resource_type,
                parent_id=parent_id,
                owner=owner,
            )
            self._resources[resource_id] = resource

            # Update hierarchy
            if parent_id:
                if parent_id not in self._hierarchy:
                    self._hierarchy[parent_id] = []
                self._hierarchy[parent_id].append(resource_id)

            # Create empty ACL
            if resource_id not in self._acls:
                self._acls[resource_id] = ACL(resource_id=resource_id)

            logger.info(f"Registered resource: {resource_id} (parent: {parent_id})")
            return resource

    def unregister_resource(self, resource_id: str) -> bool:
        """Unregister a resource."""
        with self._lock:
            if resource_id not in self._resources:
                return False

            resource = self._resources[resource_id]

            # Remove from parent's children
            if resource.parent_id and resource.parent_id in self._hierarchy:
                self._hierarchy[resource.parent_id] = [
                    c for c in self._hierarchy[resource.parent_id] if c != resource_id
                ]

            # Remove ACL
            self._acls.pop(resource_id, None)

            # Remove resource
            del self._resources[resource_id]

            return True

    def grant_permission(
        self,
        principal: str,
        resource_id: str,
        permissions: Set[Permission],
        inherit: bool = True,
    ) -> bool:
        """Grant permissions to a principal on a resource."""
        with self._lock:
            if resource_id not in self._acls:
                return False

            ace = ACE(
                principal=principal,
                resource_id=resource_id,
                permissions=permissions,
                inherited=False,
                deny=False,
            )
            self._acls[resource_id].add_entry(ace)

            # Propagate to children if inherit is True
            if inherit and resource_id in self._hierarchy:
                self._propagate_permissions(resource_id, principal, permissions)

            logger.info(f"Granted {permissions} to {principal} on {resource_id}")
            return True

    def revoke_permission(
        self,
        principal: str,
        resource_id: str,
    ) -> bool:
        """Revoke all permissions for a principal on a resource."""
        with self._lock:
            if resource_id not in self._acls:
                return False

            return self._acls[resource_id].remove_entry(principal)

    def deny_permission(
        self,
        principal: str,
        resource_id: str,
        permissions: Set[Permission],
    ) -> bool:
        """Explicitly deny permissions (takes precedence)."""
        with self._lock:
            if resource_id not in self._acls:
                return False

            ace = ACE(
                principal=principal,
                resource_id=resource_id,
                permissions=permissions,
                inherited=False,
                deny=True,
            )
            self._acls[resource_id].add_entry(ace)
            return True

    def _propagate_permissions(
        self,
        parent_id: str,
        principal: str,
        permissions: Set[Permission],
    ) -> None:
        """Propagate permissions to child resources."""
        children = self._hierarchy.get(parent_id, [])
        for child_id in children:
            ace = ACE(
                principal=principal,
                resource_id=child_id,
                permissions=permissions,
                inherited=True,
                deny=False,
            )
            if child_id in self._acls:
                self._acls[child_id].add_entry(ace)

            # Recursively propagate
            self._propagate_permissions(child_id, principal, permissions)

    def check_permission(
        self,
        principal: str,
        resource_id: str,
        permission: Permission,
    ) -> bool:
        """Check if a principal has a permission on a resource."""
        with self._lock:
            self._stats["permission_checks"] += 1

            if resource_id not in self._acls:
                # Check parent hierarchy
                return self._check_inherited_permission(principal, resource_id, permission)

            acl = self._acls[resource_id]

            # Check for deny ACE first (deny takes precedence)
            for ace in acl.get_entries(principal):
                if ace.deny and permission in ace.permissions:
                    self._stats["denied"] += 1
                    return False

            # Check for allow ACE
            for ace in acl.get_entries(principal):
                if not ace.deny and permission in ace.permissions:
                    self._stats["granted"] += 1
                    return True

            # Check inherited permissions
            return self._check_inherited_permission(principal, resource_id, permission)

    def _check_inherited_permission(
        self,
        principal: str,
        resource_id: str,
        permission: Permission,
    ) -> bool:
        """Check inherited permissions from parent resources."""
        self._stats["inheritance_resolutions"] += 1

        resource = self._resources.get(resource_id)
        if not resource or not resource.parent_id:
            return False

        parent_id = resource.parent_id

        # Check parent ACL
        if parent_id in self._acls:
            parent_acl = self._acls[parent_id]
            for ace in parent_acl.get_entries(principal):
                if not ace.deny and permission in ace.permissions:
                    self._stats["granted"] += 1
                    return True

        # Recursively check ancestors
        return self._check_inherited_permission(principal, parent_id, permission)

    def get_resource(self, resource_id: str) -> Optional[Resource]:
        """Get a resource by ID."""
        with self._lock:
            return self._resources.get(resource_id)

    def get_children(self, resource_id: str) -> List[Resource]:
        """Get child resources."""
        with self._lock:
            child_ids = self._hierarchy.get(resource_id, [])
            return [self._resources[cid] for cid in child_ids if cid in self._resources]

    def get_acl(self, resource_id: str) -> Optional[ACL]:
        """Get ACL for a resource."""
        with self._lock:
            return self._acls.get(resource_id)

    def get_permissions(self, principal: str, resource_id: str) -> Set[Permission]:
        """Get all permissions a principal has on a resource."""
        permissions: Set[Permission] = set()

        with self._lock:
            if resource_id not in self._acls:
                return permissions

            acl = self._acls[resource_id]
            for ace in acl.get_entries(principal):
                if not ace.deny:
                    permissions.update(ace.permissions)

            # Add inherited permissions
            resource = self._resources.get(resource_id)
            if resource and resource.parent_id:
                inherited = self.get_permissions(principal, resource.parent_id)
                permissions.update(inherited)

        return permissions

    def get_stats(self) -> Dict[str, Any]:
        """Get access control statistics."""
        with self._lock:
            return {
                **self._stats,
                "resources": len(self._resources),
                "acls": len(self._acls),
            }
