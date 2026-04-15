"""Safety Verifier - Verify worktree changes and block unsafe operations."""

import os
import re
import time
import threading
import logging
from typing import Any, Callable, Dict, List, Optional, Set
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

logger = logging.getLogger(__name__)


class SafetyLevel(Enum):
    """Safety verification level."""

    NONE = "none"
    MINIMAL = "minimal"
    STANDARD = "standard"
    STRICT = "strict"
    PARANOID = "paranoid"


@dataclass
class SafetyConfig:
    """Configuration for safety verification."""

    level: SafetyLevel = SafetyLevel.STANDARD
    # Blocked file patterns
    blocked_files: List[str] = field(
        default_factory=lambda: [
            ".env",
            ".git/config",
            "*.pem",
            "*.key",
            "*.secret",
            "credentials*",
            "*.credentials",
        ]
    )
    # Blocked directories
    blocked_dirs: List[str] = field(
        default_factory=lambda: [
            ".git",
            ".ssh",
            ".gnupg",
        ]
    )
    # Allowed file patterns
    allowed_extensions: List[str] = field(
        default_factory=lambda: [
            ".py",
            ".js",
            ".ts",
            ".json",
            ".yaml",
            ".yml",
            ".md",
            ".txt",
            ".html",
            ".css",
            ".xml",
            ".toml",
            ".ini",
            ".cfg",
        ]
    )
    # Blocked operations
    blocked_operations: List[str] = field(
        default_factory=lambda: [
            "rm -rf",
            "sudo",
            "chmod 777",
            "exec",
            "eval",
            "subprocess",
        ]
    )
    # Maximum file size to allow (bytes)
    max_file_size: int = 10 * 1024 * 1024  # 10MB
    # Require review for files over this size
    review_threshold: int = 100 * 1024  # 100KB


@dataclass
class AuditEntry:
    """Entry in the audit log."""

    timestamp: float
    action: str
    user: str
    resource: str
    allowed: bool
    reason: str
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "timestamp": self.timestamp,
            "action": self.action,
            "user": self.user,
            "resource": self.resource,
            "allowed": self.allowed,
            "reason": self.reason,
            "metadata": self.metadata,
        }


@dataclass
class AuditLog:
    """Audit log for safety verifications."""

    entries: List[AuditEntry] = field(default_factory=list)

    def add_entry(self, entry: AuditEntry) -> None:
        """Add an entry to the log."""
        self.entries.append(entry)

    def get_entries(
        self,
        action: Optional[str] = None,
        allowed: Optional[bool] = None,
        limit: int = 100,
    ) -> List[AuditEntry]:
        """Get entries with optional filters."""
        result = self.entries

        if action:
            result = [e for e in result if e.action == action]
        if allowed is not None:
            result = [e for e in result if e.allowed == allowed]

        return result[-limit:]

    def clear(self) -> int:
        """Clear the log and return count of cleared entries."""
        count = len(self.entries)
        self.entries.clear()
        return count


class SafetyVerifier:
    """Verifies worktree changes and blocks unsafe operations."""

    # Dangerous file patterns
    DANGEROUS_PATTERNS = [
        r"\.git/config",
        r"\.ssh/",
        r"\.gnupg/",
        r"\.env$",
        r"\.pem$",
        r"\.key$",
        r"credentials",
        r"secret",
        r"password",
        r"token",
        r"api.?key",
    ]

    # Dangerous code patterns
    DANGEROUS_CODE_PATTERNS = [
        r"eval\s*\(",
        r"exec\s*\(",
        r"subprocess\.",
        r"os\.system\s*\(",
        r"__import__\s*\(",
        r"compile\s*\(",
        r"input\s*\(",  # Potential for injection
    ]

    def __init__(self, config: Optional[SafetyConfig] = None):
        """Initialize the safety verifier."""
        self.config = config or SafetyConfig()
        self._audit_log = AuditLog()
        self._lock = threading.RLock()
        self._stats = {
            "verifications": 0,
            "allowed": 0,
            "blocked": 0,
            "reviews_required": 0,
        }

    def verify_file_change(
        self,
        file_path: str,
        operation: str,
        user: str = "agent",
    ) -> tuple[bool, str]:
        """Verify if a file change is allowed.

        Args:
            file_path: Path to the file
            operation: Operation type (create, modify, delete)
            user: User/agent making the change

        Returns:
            Tuple of (allowed, reason)
        """
        with self._lock:
            self._stats["verifications"] += 1

        # Check safety level
        if self.config.level == SafetyLevel.NONE:
            self._log_audit("file_change", user, file_path, True, "No safety checks")
            return True, "No safety checks configured"

        # Check if file is blocked
        file_name = os.path.basename(file_path)
        file_path_str = str(file_path)

        for pattern in self.config.blocked_files:
            if self._match_pattern(file_path_str, pattern):
                reason = f"File matches blocked pattern: {pattern}"
                self._log_audit("file_change", user, file_path, False, reason)
                with self._lock:
                    self._stats["blocked"] += 1
                return False, reason

        # Check blocked directories
        for blocked_dir in self.config.blocked_dirs:
            if blocked_dir in file_path_str:
                reason = f"File in blocked directory: {blocked_dir}"
                self._log_audit("file_change", user, file_path, False, reason)
                with self._lock:
                    self._stats["blocked"] += 1
                return False, reason

        # Check file extension (strict/paranoid levels)
        if self.config.level in (SafetyLevel.STRICT, SafetyLevel.PARANOID):
            _, ext = os.path.splitext(file_path)
            if ext and ext not in self.config.allowed_extensions:
                reason = f"File extension not allowed: {ext}"
                self._log_audit("file_change", user, file_path, False, reason)
                with self._lock:
                    self._stats["blocked"] += 1
                return False, reason

        # Check file size if modifying
        if operation in ("create", "modify") and os.path.exists(file_path):
            size = os.path.getsize(file_path)
            if size > self.config.max_file_size:
                reason = f"File too large: {size} bytes"
                self._log_audit("file_change", user, file_path, False, reason)
                with self._lock:
                    self._stats["blocked"] += 1
                return False, reason

            if size > self.config.review_threshold:
                with self._lock:
                    self._stats["reviews_required"] += 1
                # Log but allow
                self._log_audit(
                    "file_change", user, file_path, True, f"Review recommended: {size} bytes"
                )

        # Check dangerous patterns in file path
        for pattern in self.DANGEROUS_PATTERNS:
            if re.search(pattern, file_path_str, re.IGNORECASE):
                reason = f"File path contains dangerous pattern: {pattern}"
                self._log_audit("file_change", user, file_path, False, reason)
                with self._lock:
                    self._stats["blocked"] += 1
                return False, reason

        # All checks passed
        self._log_audit("file_change", user, file_path, True, "All checks passed")
        with self._lock:
            self._stats["allowed"] += 1
        return True, "All safety checks passed"

    def verify_code_content(
        self,
        content: str,
        file_path: str,
        user: str = "agent",
    ) -> tuple[bool, str, List[str]]:
        """Verify code content for dangerous patterns.

        Args:
            content: Code content to verify
            file_path: Path to the file
            user: User/agent making the change

        Returns:
            Tuple of (allowed, reason, findings)
        """
        findings = []

        if self.config.level == SafetyLevel.NONE:
            return True, "No safety checks", findings

        # Check for dangerous code patterns
        for pattern in self.DANGEROUS_CODE_PATTERNS:
            matches = re.findall(pattern, content, re.IGNORECASE)
            if matches:
                findings.append(f"Found: {pattern}")

        # Check for blocked operations
        content_lower = content.lower()
        for blocked_op in self.config.blocked_operations:
            if blocked_op.lower() in content_lower:
                findings.append(f"Blocked operation: {blocked_op}")

        if findings:
            if self.config.level in (SafetyLevel.STRICT, SafetyLevel.PARANOID):
                reason = f"Security issues found: {'; '.join(findings)}"
                self._log_audit("code_verify", user, file_path, False, reason)
                return False, reason, findings
            else:
                # Log warning but allow
                self._log_audit(
                    "code_verify", user, file_path, True, f"Warnings: {'; '.join(findings)}"
                )
                return True, f"Warnings: {'; '.join(findings)}", findings

        self._log_audit("code_verify", user, file_path, True, "No issues found")
        return True, "No security issues found", findings

    def verify_operation(
        self,
        operation: str,
        resource: str,
        user: str = "agent",
    ) -> tuple[bool, str]:
        """Verify if an operation is allowed.

        Args:
            operation: Operation to verify
            resource: Resource being operated on
            user: User/agent performing operation

        Returns:
            Tuple of (allowed, reason)
        """
        if self.config.level == SafetyLevel.NONE:
            return True, "No safety checks"

        # Check blocked operations
        operation_lower = operation.lower()
        for blocked in self.config.blocked_operations:
            if blocked.lower() in operation_lower:
                reason = f"Blocked operation: {blocked}"
                self._log_audit("operation", user, resource, False, reason)
                return False, reason

        self._log_audit("operation", user, resource, True, "Allowed")
        return True, "Operation allowed"

    def _match_pattern(self, path: str, pattern: str) -> bool:
        """Match a path against a pattern."""
        import fnmatch

        return fnmatch.fnmatch(path, pattern) or pattern in path

    def _log_audit(
        self,
        action: str,
        user: str,
        resource: str,
        allowed: bool,
        reason: str,
    ) -> None:
        """Log an audit entry."""
        entry = AuditEntry(
            timestamp=time.time(),
            action=action,
            user=user,
            resource=resource,
            allowed=allowed,
            reason=reason,
        )
        with self._lock:
            self._audit_log.add_entry(entry)

    def get_audit_log(
        self,
        action: Optional[str] = None,
        allowed: Optional[bool] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        """Get audit log entries."""
        with self._lock:
            entries = self._audit_log.get_entries(action, allowed, limit)
            return [e.to_dict() for e in entries]

    def get_stats(self) -> Dict[str, Any]:
        """Get verifier statistics."""
        with self._lock:
            return {
                **self._stats,
                "audit_entries": len(self._audit_log.entries),
            }

    def clear_audit_log(self) -> int:
        """Clear the audit log."""
        with self._lock:
            return self._audit_log.clear()
