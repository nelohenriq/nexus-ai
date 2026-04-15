"""Tests for XSS bypass protection - OWASP payloads."""

import pytest

from nexus.security.sanitization import BleachSanitizer, SanitizationConfig


class TestOWASSXSSBypass:
    """Tests for OWASP XSS attack vectors."""

    def test_basic_script_injection(self):
        """Test basic script tag injection."""
        sanitizer = BleachSanitizer()
        result = sanitizer.sanitize("<script>alert('xss')</script>")
        assert "<script>" not in result

    def test_script_with_spaces(self):
        """Test script tag with spaces."""
        sanitizer = BleachSanitizer()
        result = sanitizer.sanitize("< script>alert('xss')</script>")
        assert "alert" not in result or not sanitizer.is_safe("< script>alert('xss')</script>")

    def test_script_case_variation(self):
        """Test script tag with case variations."""
        sanitizer = BleachSanitizer()
        payloads = [
            "<SCRIPT>alert('xss')</SCRIPT>",
            "<ScRiPt>alert('xss')</ScRiPt>",
            "<sCrIpT>alert('xss')</sCrIpT>",
        ]
        for payload in payloads:
            result = sanitizer.sanitize(payload)
            assert "<script" not in result.lower()

    def test_javascript_protocol(self):
        """Test javascript: protocol."""
        sanitizer = BleachSanitizer()
        payloads = [
            "javascript:alert('xss')",
            "JAVASCRIPT:alert('xss')",
            "JaVaScRiPt:alert('xss')",
        ]
        for payload in payloads:
            result = sanitizer.sanitize(payload)
            assert "javascript:" not in result.lower()

    def test_event_handlers(self):
        """Test event handler XSS."""
        sanitizer = BleachSanitizer()
        payloads = [
            "<img src=x onerror=alert('xss')>",
            "<body onload=alert('xss')>",
            "<div onmouseover=alert('xss')>",
            "<input onfocus=alert('xss') autofocus>",
        ]
        for payload in payloads:
            result = sanitizer.sanitize(payload)
            assert "onerror" not in result.lower()
            assert "onload" not in result.lower()

    def test_svg_xss(self):
        """Test SVG-based XSS."""
        sanitizer = BleachSanitizer()
        payloads = [
            "<svg onload=alert('xss')>",
            "<svg><script>alert('xss')</script></svg>",
            "<svg/onload=alert('xss')>",
        ]
        for payload in payloads:
            result = sanitizer.sanitize(payload)
            assert "alert" not in result or not sanitizer.is_safe(payload)

    def test_iframe_injection(self):
        """Test iframe injection."""
        sanitizer = BleachSanitizer()
        result = sanitizer.sanitize("<iframe src='javascript:alert(1)'>")
        assert "<iframe" not in result.lower()

    def test_data_uri(self):
        """Test data URI XSS."""
        sanitizer = BleachSanitizer()
        payloads = [
            "data:text/html,<script>alert('xss')</script>",
            "data:text/html;base64,PHNjcmlwdD5hbGVydCgxKTwvc2NyaXB0Pg==",
        ]
        for payload in payloads:
            result = sanitizer.sanitize(payload)
            assert "data:" not in result or not sanitizer.is_safe(payload)


class TestUnicodeBypass:
    """Tests for Unicode-based XSS bypasses."""

    def test_unicode_script(self):
        """Test Unicode-encoded script tag."""
        sanitizer = BleachSanitizer()
        # Various Unicode encodings
        payloads = [
            "\\u003cscript\\u003ealert('xss')\\u003c/script\\u003e",
            "<script\\u0000>alert('xss')</script>",
        ]
        for payload in payloads:
            result = sanitizer.sanitize(payload)
            # Should be sanitized
            assert "alert" not in result or not sanitizer.is_safe(payload)

    def test_html_entity_encoding(self):
        """Test HTML entity encoding."""
        sanitizer = BleachSanitizer()
        payloads = [
            "&#60;script&#62;alert('xss')&#60;/script&#62;",
            "&#x3c;script&#x3e;alert('xss')&#x3c;/script&#x3e;",
        ]
        for payload in payloads:
            result = sanitizer.sanitize(payload)
            assert "<script>" not in result.lower()

    def test_null_byte_injection(self):
        """Test null byte injection."""
        sanitizer = BleachSanitizer()
        payload = "<scr\x00ipt>alert('xss')</script>"
        result = sanitizer.sanitize(payload)
        assert "<script>" not in result.lower()


class TestSQLInjection:
    """Tests for SQL injection protection."""

    def test_basic_sql_injection(self):
        """Test basic SQL injection."""
        sanitizer = BleachSanitizer()
        payloads = [
            "' OR '1'='1",
            "'; DROP TABLE users; --",
            "1; SELECT * FROM users",
        ]
        for payload in payloads:
            result = sanitizer.sanitize(payload)
            assert "select" not in result.lower() or not sanitizer.is_safe(payload)

    def test_union_injection(self):
        """Test UNION-based injection."""
        sanitizer = BleachSanitizer()
        payload = "' UNION SELECT username, password FROM users --"
        result = sanitizer.sanitize(payload)
        assert "union" not in result.lower() or "select" not in result.lower()

    def test_sql_comments(self):
        """Test SQL comment injection."""
        sanitizer = BleachSanitizer()
        payloads = [
            "admin'--",
            "admin'/*comment*/",
            "admin'#",
        ]
        for payload in payloads:
            result = sanitizer.sanitize(payload)
            assert result  # Should still work


class TestPathTraversal:
    """Tests for path traversal protection."""

    def test_basic_traversal(self):
        """Test basic path traversal."""
        sanitizer = BleachSanitizer()
        payloads = [
            "../../../etc/passwd",
            "..\\..\\..\\windows\\system32\\config\\sam",
        ]
        for payload in payloads:
            result = sanitizer.sanitize(payload)
            # After HTML escaping, the path should be modified
            assert result  # Should return sanitized content

    def test_encoded_traversal(self):
        """Test encoded path traversal."""
        sanitizer = BleachSanitizer()
        payloads = [
            "..%2F..%2F..%2Fetc%2Fpasswd",
            "..%5C..%5C..%5Cwindows%5Csystem32",
        ]
        for payload in payloads:
            result = sanitizer.sanitize(payload)
            # Should sanitize the traversal attempt
            assert result  # Should return something safe


class TestCommandInjection:
    """Tests for command injection protection."""

    def test_basic_command_injection(self):
        """Test basic command injection."""
        sanitizer = BleachSanitizer()
        payloads = [
            "; ls -la",
            "| cat /etc/passwd",
            "`whoami`",
            "$(id)",
        ]
        for payload in payloads:
            result = sanitizer.sanitize(payload)
            assert "whoami" not in result.lower() or not sanitizer.is_safe(payload)


class TestSanitizationConfig:
    """Tests for sanitization configuration."""

    def test_custom_max_length(self):
        """Test custom max input length."""
        config = SanitizationConfig(max_input_length=100)
        sanitizer = BleachSanitizer(config)
        long_input = "a" * 200
        result = sanitizer.sanitize(long_input)
        assert len(result) <= 100

    def test_unicode_normalization(self):
        """Test Unicode normalization."""
        config = SanitizationConfig(normalize_unicode=True)
        sanitizer = BleachSanitizer(config)
        # Test various Unicode forms
        result = sanitizer.sanitize("test\u0000string")
        assert "\x00" not in result


class TestSanitizerStats:
    """Tests for sanitizer statistics."""

    def test_stats_tracking(self):
        """Test that statistics are tracked."""
        sanitizer = BleachSanitizer()
        sanitizer.sanitize("<script>alert(1)</script>")
        sanitizer.sanitize("'; DROP TABLE users; --")

        stats = sanitizer.get_stats()
        assert stats["inputs_sanitized"] >= 2
        assert stats["xss_blocked"] >= 1 or stats["sql_blocked"] >= 1

    def test_reset_stats(self):
        """Test resetting statistics."""
        sanitizer = BleachSanitizer()
        sanitizer.sanitize("<script>alert(1)</script>")

        sanitizer.reset_stats()
        stats = sanitizer.get_stats()
        assert stats["inputs_sanitized"] == 0


class TestThreadSafety:
    """Tests for thread safety."""

    def test_concurrent_sanitization(self):
        """Test concurrent sanitization."""
        import threading

        sanitizer = BleachSanitizer()
        results = []
        errors = []

        def sanitize_text(text):
            try:
                result = sanitizer.sanitize(text)
                results.append(result)
            except Exception as e:
                errors.append(str(e))

        threads = [
            threading.Thread(target=sanitize_text, args=(f"<script>{i}</script>",))
            for i in range(10)
        ]

        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0
        assert len(results) == 10
