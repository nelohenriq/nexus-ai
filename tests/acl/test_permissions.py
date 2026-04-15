"""Tests for ACL (Access Control Lists)."""

import pytest

from nexus.acl.acl import (
    AccessControl,
    ACL,
    ACE,
    Resource,
    Permission,
)


class TestPermission:
    """Tests for Permission enum."""

    def test_values(self):
        """Test permission values."""
        assert Permission.READ.value == "read"
        assert Permission.WRITE.value == "write"
        assert Permission.DELETE.value == "delete"
        assert Permission.EXECUTE.value == "execute"
        assert Permission.ADMIN.value == "admin"


class TestResource:
    """Tests for Resource."""

    def test_defaults(self):
        """Test default values."""
        resource = Resource(id="res_1", name="Test", resource_type="file")
        assert resource.id == "res_1"
        assert resource.name == "Test"
        assert resource.resource_type == "file"
        assert resource.parent_id is None
        assert resource.owner is None

    def test_to_dict(self):
        """Test converting to dict."""
        resource = Resource(
            id="res_1",
            name="Test",
            resource_type="file",
            parent_id="parent",
            owner="user_1",
        )
        data = resource.to_dict()
        assert data["id"] == "res_1"
        assert data["name"] == "Test"
        assert data["parent_id"] == "parent"


class TestACE:
    """Tests for ACE (Access Control Entry)."""

    def test_defaults(self):
        """Test default values."""
        ace = ACE(
            principal="user_1",
            resource_id="res_1",
            permissions={Permission.READ, Permission.WRITE},
        )
        assert ace.principal == "user_1"
        assert ace.resource_id == "res_1"
        assert Permission.READ in ace.permissions
        assert ace.inherited is False
        assert ace.deny is False

    def test_to_dict(self):
        """Test converting to dict."""
        ace = ACE(
            principal="user_1",
            resource_id="res_1",
            permissions={Permission.READ},
            inherited=True,
            deny=True,
        )
        data = ace.to_dict()
        assert data["principal"] == "user_1"
        assert data["inherited"] is True
        assert data["deny"] is True


class TestACL:
    """Tests for ACL."""

    def test_defaults(self):
        """Test default values."""
        acl = ACL(resource_id="res_1")
        assert acl.resource_id == "res_1"
        assert len(acl.entries) == 0

    def test_add_entry(self):
        """Test adding an entry."""
        acl = ACL(resource_id="res_1")
        ace = ACE(
            principal="user_1",
            resource_id="res_1",
            permissions={Permission.READ},
        )
        acl.add_entry(ace)
        assert len(acl.entries) == 1

    def test_remove_entry(self):
        """Test removing an entry."""
        acl = ACL(resource_id="res_1")
        ace = ACE(
            principal="user_1",
            resource_id="res_1",
            permissions={Permission.READ},
        )
        acl.add_entry(ace)

        result = acl.remove_entry("user_1")
        assert result is True
        assert len(acl.entries) == 0

    def test_remove_nonexistent(self):
        """Test removing nonexistent entry."""
        acl = ACL(resource_id="res_1")
        result = acl.remove_entry("nonexistent")
        assert result is False

    def test_get_entries(self):
        """Test getting entries."""
        acl = ACL(resource_id="res_1")
        ace1 = ACE(principal="user_1", resource_id="res_1", permissions={Permission.READ})
        ace2 = ACE(principal="user_2", resource_id="res_1", permissions={Permission.WRITE})
        acl.add_entry(ace1)
        acl.add_entry(ace2)

        entries = acl.get_entries("user_1")
        assert len(entries) == 1

        all_entries = acl.get_entries()
        assert len(all_entries) == 2


class TestAccessControl:
    """Tests for AccessControl."""

    def test_register_resource(self):
        """Test registering a resource."""
        ac = AccessControl()
        resource = ac.register_resource(
            resource_id="res_1",
            name="Test Resource",
            resource_type="file",
        )
        assert resource.id == "res_1"
        assert resource.name == "Test Resource"

    def test_register_with_parent(self):
        """Test registering with parent."""
        ac = AccessControl()
        ac.register_resource(
            resource_id="parent",
            name="Parent",
            resource_type="folder",
        )
        child = ac.register_resource(
            resource_id="child",
            name="Child",
            resource_type="file",
            parent_id="parent",
        )
        assert child.parent_id == "parent"

    def test_unregister_resource(self):
        """Test unregistering a resource."""
        ac = AccessControl()
        ac.register_resource(resource_id="res_1", name="Test", resource_type="file")
        result = ac.unregister_resource("res_1")
        assert result is True
        assert ac.get_resource("res_1") is None

    def test_grant_permission(self):
        """Test granting permission."""
        ac = AccessControl()
        ac.register_resource(resource_id="res_1", name="Test", resource_type="file")

        result = ac.grant_permission(
            principal="user_1",
            resource_id="res_1",
            permissions={Permission.READ, Permission.WRITE},
        )
        assert result is True

    def test_revoke_permission(self):
        """Test revoking permission."""
        ac = AccessControl()
        ac.register_resource(resource_id="res_1", name="Test", resource_type="file")
        ac.grant_permission(
            principal="user_1",
            resource_id="res_1",
            permissions={Permission.READ},
        )

        result = ac.revoke_permission("user_1", "res_1")
        assert result is True

    def test_check_permission_granted(self):
        """Test checking granted permission."""
        ac = AccessControl()
        ac.register_resource(resource_id="res_1", name="Test", resource_type="file")
        ac.grant_permission(
            principal="user_1",
            resource_id="res_1",
            permissions={Permission.READ},
        )

        result = ac.check_permission("user_1", "res_1", Permission.READ)
        assert result is True

    def test_check_permission_denied(self):
        """Test checking denied permission."""
        ac = AccessControl()
        ac.register_resource(resource_id="res_1", name="Test", resource_type="file")
        ac.grant_permission(
            principal="user_1",
            resource_id="res_1",
            permissions={Permission.READ},
        )

        result = ac.check_permission("user_1", "res_1", Permission.DELETE)
        assert result is False

    def test_explicit_deny(self):
        """Test explicit deny takes precedence."""
        ac = AccessControl()
        ac.register_resource(resource_id="res_1", name="Test", resource_type="file")
        ac.grant_permission(
            principal="user_1",
            resource_id="res_1",
            permissions={Permission.READ, Permission.WRITE, Permission.DELETE},
        )
        ac.deny_permission(
            principal="user_1",
            resource_id="res_1",
            permissions={Permission.DELETE},
        )

        # Should be able to read
        assert ac.check_permission("user_1", "res_1", Permission.READ) is True
        # Should NOT be able to delete (explicitly denied)
        assert ac.check_permission("user_1", "res_1", Permission.DELETE) is False

    def test_inheritance(self):
        """Test permission inheritance."""
        ac = AccessControl()
        ac.register_resource(resource_id="parent", name="Parent", resource_type="folder")
        ac.register_resource(
            resource_id="child",
            name="Child",
            resource_type="file",
            parent_id="parent",
        )

        # Grant on parent with inheritance
        ac.grant_permission(
            principal="user_1",
            resource_id="parent",
            permissions={Permission.READ},
            inherit=True,
        )

        # Should have access to child
        result = ac.check_permission("user_1", "child", Permission.READ)
        assert result is True

    def test_get_children(self):
        """Test getting child resources."""
        ac = AccessControl()
        ac.register_resource(resource_id="parent", name="Parent", resource_type="folder")
        ac.register_resource(
            resource_id="child1",
            name="Child 1",
            resource_type="file",
            parent_id="parent",
        )
        ac.register_resource(
            resource_id="child2",
            name="Child 2",
            resource_type="file",
            parent_id="parent",
        )

        children = ac.get_children("parent")
        assert len(children) == 2

    def test_get_permissions(self):
        """Test getting all permissions."""
        ac = AccessControl()
        ac.register_resource(resource_id="res_1", name="Test", resource_type="file")
        ac.grant_permission(
            principal="user_1",
            resource_id="res_1",
            permissions={Permission.READ, Permission.WRITE},
        )

        permissions = ac.get_permissions("user_1", "res_1")
        assert Permission.READ in permissions
        assert Permission.WRITE in permissions
        assert Permission.DELETE not in permissions

    def test_get_stats(self):
        """Test getting statistics."""
        ac = AccessControl()
        ac.register_resource(resource_id="res_1", name="Test", resource_type="file")
        ac.grant_permission(
            principal="user_1",
            resource_id="res_1",
            permissions={Permission.READ},
        )
        ac.check_permission("user_1", "res_1", Permission.READ)

        stats = ac.get_stats()
        assert stats["resources"] == 1
        assert stats["permission_checks"] >= 1
        assert stats["granted"] >= 1


class TestThreadSafety:
    """Tests for thread safety."""

    def test_concurrent_permission_checks(self):
        """Test concurrent permission checks."""
        import threading

        ac = AccessControl()
        ac.register_resource(resource_id="res_1", name="Test", resource_type="file")
        ac.grant_permission(
            principal="user_1",
            resource_id="res_1",
            permissions={Permission.READ},
        )

        results = []
        errors = []

        def check_perm():
            try:
                result = ac.check_permission("user_1", "res_1", Permission.READ)
                results.append(result)
            except Exception as e:
                errors.append(str(e))

        threads = [threading.Thread(target=check_perm) for _ in range(10)]

        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0
        assert len(results) == 10
        assert all(results)
