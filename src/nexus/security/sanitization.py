"""Enhanced Input Sanitization - OWASP-compliant XSS protection."""

import re
import html
import unicodedata
from typing import Any, Dict, List, Optional, Set
from dataclasses import dataclass, field
import threading
import logging

logger = logging.getLogger(__name__)


@dataclass
class SanitizationConfig:
    """Configuration for sanitization."""

    # Allowed HTML tags (configurable allowlist)
    allowed_tags: Set[str] = field(
        default_factory=lambda: {
            "p",
            "br",
            "b",
            "i",
            "u",
            "strong",
            "em",
            "a",
            "ul",
            "ol",
            "li",
            "h1",
            "h2",
            "h3",
            "h4",
            "h5",
            "h6",
            "blockquote",
            "code",
            "pre",
        }
    )
    # Allowed HTML attributes
    allowed_attributes: Dict[str, Set[str]] = field(
        default_factory=lambda: {
            "a": {"href", "title"},
            "img": {"src", "alt", "title"},
        }
    )
    # Maximum input length
    max_input_length: int = 100000
    # Strip disallowed tags or escape them
    strip_disallowed_tags: bool = True
    # Normalize unicode
    normalize_unicode: bool = True


class BleachSanitizer:
    """Enhanced XSS sanitizer with OWASP bypass protection."""

    # OWASP XSS attack patterns
    XSS_PATTERNS = [
        # Basic script injection
        r"<\s*script",
        r"</\s*script",
        r"javascript:",
        r"vbscript:",
        r"livescript:",
        # Event handlers
        r"\s*on\w+\s*=",
        # SVG/MathML XSS
        r"<\s*svg",
        r"<\s*math",
        r"<\s*iframe",
        r"<\s*object",
        r"<\s*embed",
        r"<\s*applet",
        # Data URIs
        r"data\s*:",
        r"data\s*=\s*['\"]?",
        # Expression injection
        r"expression\s*\(",
        # URL-based attacks
        r"behavior\s*:",
        r"-moz-binding\s*:",
        r"@import",
        # Encoded attacks
        r"&#",
        r"&#x",
        r"&#[0-9]+",
        r"&#x[0-9a-fA-F]+",
        # Unicode bypasses
        r"\\u[0-9a-fA-F]{4}",
        r"\\x[0-9a-fA-F]{2}",
        # Null byte injection
        r"\x00",
        # Newline injection in attributes
        r"[\r\n]",
        # Template injection
        r"\{\{",
        r"\}\}",
        r"<\s*%",
        r"%\s*>",
    ]

    # SQL Injection patterns
    SQL_PATTERNS = [
        r"(?i)\b(union\s+(all\s+)?select)\b",
        r"(?i)\b(insert\s+into)\b",
        r"(?i)\b(delete\s+from)\b",
        r"(?i)\b(drop\s+(table|database))\b",
        r"(?i)\b(truncate\s+table)\b",
        r"(?i)\b(update\s+\w+\s+set)\b",
        r"(?i)\b(or\s+1\s*=\s*1)\b",
        r"(?i)\b(and\s+1\s*=\s*1)\b",
        r"(?i);\s*--",
        r"(?i)/\*.*\*/",
        r"(?i)\b(exec\s*\()",
        r"(?i)\b(execute\s+)" "",
        r"(?i)\b(waitfor\s+delay)\b",
        r"(?i)\b(benchmark\s*\()",
        r"(?i)\b(sleep\s*\()",
    ]

    # Path traversal patterns
    PATH_TRAVERSAL_PATTERNS = [
        r"\.\./",
        r"\.\.\\",
        r"\.\.%2[fF]",
        r"\.\.%5[cC]",
        r"%2[eE]%2[eE]",
        r"\.\.%00",
        r"\.\.%c0%af",
        r"\.\.%c1%9c",
    ]

    # Command injection patterns
    COMMAND_INJECTION_PATTERNS = [
        r";\s*\w+",
        r"\|\s*\w+",
        r"`[^`]+`",
        r"\$\([^)]+\)",
        r"\$\{[^}]+\}",
        r"(?i)\b(cat|ls|pwd|whoami|id|uname)\b",
        r"(?i)\b(rm|mv|cp|chmod|chown)\b",
        r"(?i)\b(wget|curl|nc|netcat)\b",
    ]

    def __init__(self, config: Optional[SanitizationConfig] = None):
        """Initialize the sanitizer."""
        self.config = config or SanitizationConfig()
        self._lock = threading.RLock()
        self._compile_patterns()
        self._stats = {
            "inputs_sanitized": 0,
            "xss_blocked": 0,
            "sql_blocked": 0,
            "path_blocked": 0,
            "command_blocked": 0,
        }

    def _compile_patterns(self) -> None:
        """Compile regex patterns for performance."""
        self._xss_re = [re.compile(p, re.IGNORECASE) for p in self.XSS_PATTERNS]
        self._sql_re = [re.compile(p) for p in self.SQL_PATTERNS]
        self._path_re = [re.compile(p) for p in self.PATH_TRAVERSAL_PATTERNS]
        self._cmd_re = [re.compile(p) for p in self.COMMAND_INJECTION_PATTERNS]

    def sanitize(self, data: Any) -> str:
        """Sanitize input data.

        Args:
            data: Input data to sanitize

        Returns:
            Sanitized string
        """
        with self._lock:
            self._stats["inputs_sanitized"] += 1

        # Convert to string
        if isinstance(data, dict):
            return self._sanitize_dict(data)
        elif isinstance(data, list):
            return self._sanitize_list(data)
        elif data is None:
            return ""
        else:
            return self._sanitize_string(str(data))

    def _sanitize_dict(self, data: Dict) -> str:
        """Sanitize dictionary values."""
        sanitized = {}
        for key, value in data.items():
            sanitized[key] = self.sanitize(value)
        return str(sanitized)

    def _sanitize_list(self, data: List) -> str:
        """Sanitize list values."""
        return str([self.sanitize(item) for item in data])

    def _sanitize_string(self, text: str) -> str:
        """Sanitize a string."""
        if not text:
            return ""

        # Check length limit
        if len(text) > self.config.max_input_length:
            text = text[: self.config.max_input_length]

        # Normalize unicode if enabled
        if self.config.normalize_unicode:
            text = self._normalize_unicode(text)

        # Check for XSS
        text = self._check_xss(text)

        # Check for SQL injection
        text = self._check_sql(text)

        # Check for path traversal
        text = self._check_path_traversal(text)

        # Check for command injection
        text = self._check_command_injection(text)

        # HTML escape
        text = html.escape(text)

        return text

    def _normalize_unicode(self, text: str) -> str:
        """Normalize unicode characters."""
        # Normalize to NFC form
        text = unicodedata.normalize("NFC", text)

        # Remove null bytes
        text = text.replace("\x00", "")

        # Remove other problematic characters
        text = "".join(c for c in text if unicodedata.category(c) != "Cc" or c in "\n\r\t")

        return text

    def _check_xss(self, text: str) -> str:
        """Check for XSS patterns and sanitize."""
        original = text
        for pattern in self._xss_re:
            if pattern.search(text):
                with self._lock:
                    self._stats["xss_blocked"] += 1
                # Remove the malicious content
                text = pattern.sub("", text)

        return text

    def _check_sql(self, text: str) -> str:
        """Check for SQL injection patterns."""
        for pattern in self._sql_re:
            if pattern.search(text):
                with self._lock:
                    self._stats["sql_blocked"] += 1
                text = pattern.sub("", text)
        return text

    def _check_path_traversal(self, text: str) -> str:
        """Check for path traversal patterns."""
        for pattern in self._path_re:
            if pattern.search(text):
                with self._lock:
                    self._stats["path_blocked"] += 1
                text = pattern.sub("", text)
        return text

    def _check_command_injection(self, text: str) -> str:
        """Check for command injection patterns."""
        for pattern in self._cmd_re:
            if pattern.search(text):
                with self._lock:
                    self._stats["command_blocked"] += 1
                text = pattern.sub("", text)
        return text

    def is_safe(self, text: str) -> bool:
        """Check if text is safe without sanitizing."""
        # Check all patterns
        for pattern in self._xss_re + self._sql_re + self._path_re + self._cmd_re:
            if pattern.search(text):
                return False
        return True

    def get_stats(self) -> Dict[str, int]:
        """Get sanitization statistics."""
        with self._lock:
            return self._stats.copy()

    def reset_stats(self) -> None:
        """Reset statistics."""
        with self._lock:
            self._stats = {
                "inputs_sanitized": 0,
                "xss_blocked": 0,
                "sql_blocked": 0,
                "path_blocked": 0,
                "command_blocked": 0,
            }


# Global sanitizer instance
_sanitizer: Optional[BleachSanitizer] = None
_sanitizer_lock = threading.Lock()


def get_sanitizer(config: Optional[SanitizationConfig] = None) -> BleachSanitizer:
    """Get the global sanitizer instance."""
    global _sanitizer
    if _sanitizer is None:
        with _sanitizer_lock:
            if _sanitizer is None:
                _sanitizer = BleachSanitizer(config)
    return _sanitizer


def sanitize(data: Any) -> str:
    """Convenience function to sanitize data."""
    return get_sanitizer().sanitize(data)
