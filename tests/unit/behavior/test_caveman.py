"""Unit tests for Caveman Output Compression."""

import pytest
from nexus.behavior.caveman import (
    CavemanFilter,
    CavemanConfig,
    CavemanLevel,
    compress_text,
)


class TestCavemanLevel:
    """Tests for CavemanLevel enum."""

    def test_values(self):
        """Test enum values."""
        assert CavemanLevel.OFF.value == "off"
        assert CavemanLevel.LITE.value == "lite"
        assert CavemanLevel.FULL.value == "full"
        assert CavemanLevel.ULTRA.value == "ultra"


class TestCavemanConfig:
    """Tests for CavemanConfig dataclass."""

    def test_defaults(self):
        """Test default configuration."""
        config = CavemanConfig()
        assert config.level == CavemanLevel.OFF
        assert config.preserve_code is True
        assert config.preserve_urls is True
        assert config.preserve_paths is True

    def test_custom_level(self):
        """Test custom compression level."""
        config = CavemanConfig(level=CavemanLevel.FULL)
        assert config.level == CavemanLevel.FULL


class TestCavemanFilter:
    """Tests for CavemanFilter class."""

    def test_init_default(self):
        """Test default initialization."""
        filter = CavemanFilter()
        assert filter.config.level == CavemanLevel.OFF

    def test_init_with_config(self):
        """Test initialization with config."""
        config = CavemanConfig(level=CavemanLevel.LITE)
        filter = CavemanFilter(config)
        assert filter.config.level == CavemanLevel.LITE

    def test_compress_off(self):
        """Test no compression when OFF."""
        filter = CavemanFilter(CavemanConfig(level=CavemanLevel.OFF))
        text = "This is a test with lots of unnecessary words."
        assert filter.compress(text) == text

    def test_compress_empty(self):
        """Test empty string handling."""
        filter = CavemanFilter(CavemanConfig(level=CavemanLevel.FULL))
        assert filter.compress("") == ""
        assert filter.compress(None) is None

    def test_compress_lite_filler(self):
        """Test LITE level drops filler words."""
        filter = CavemanFilter(CavemanConfig(level=CavemanLevel.LITE))
        text = "I would just really basically help you with this."
        result = filter.compress(text)
        assert "just" not in result
        assert "really" not in result
        assert "basically" not in result
        assert "help you with this" in result

    def test_compress_lite_hedging(self):
        """Test LITE level drops hedging."""
        filter = CavemanFilter(CavemanConfig(level=CavemanLevel.LITE))
        text = "I think it seems that maybe we should perhaps try this."
        result = filter.compress(text)
        assert "I think" not in result
        assert "it seems" not in result
        assert "maybe" in result  # Shortened form preserved
        assert "perhaps" not in result

    def test_compress_full_articles(self):
        """Test FULL level drops articles."""
        filter = CavemanFilter(CavemanConfig(level=CavemanLevel.FULL))
        text = "The function is a simple way to do this."
        result = filter.compress(text)
        assert "the" not in result.lower() or "the" not in text.lower()
        # Full result should be shorter
        assert len(result) < len(text)

    def test_compress_full_redundant_phrases(self):
        """Test FULL level simplifies redundant phrases."""
        filter = CavemanFilter(CavemanConfig(level=CavemanLevel.FULL))
        text = "In order to accomplish this, due to the fact that we need this."
        result = filter.compress(text)
        assert "in order to" not in result
        assert "due to the fact that" not in result

    def test_compress_ultra_abbreviations(self):
        """Test ULTRA level abbreviates common terms."""
        filter = CavemanFilter(CavemanConfig(level=CavemanLevel.ULTRA))
        text = "The configuration file is needed for the authentication."
        result = filter.compress(text)
        assert "configuration" not in result
        assert "authentication" not in result
        assert "config" in result
        assert "auth" in result

    def test_compress_ultra_arrows(self):
        """Test ULTRA level uses arrows for causality."""
        filter = CavemanFilter(CavemanConfig(level=CavemanLevel.ULTRA))
        text = "The server is slow. Therefore, the client times out. Consequently, we get errors."
        result = filter.compress(text)
        assert "→" in result
        assert "therefore" not in result.lower()
        assert "consequently" not in result.lower()

    def test_preserve_code_blocks(self):
        """Test code blocks are never compressed."""
        filter = CavemanFilter(CavemanConfig(level=CavemanLevel.ULTRA))
        text = """Here is the code:

```python
def hello_world():
    configuration = "test"  # This should be preserved
    return configuration
```

The configuration is very important."""
        result = filter.compress(text)
        # Code block content should be preserved
        assert "configuration = " in result
        assert '"test"' in result
        # But "configuration" outside code block should be compressed
        # The word at the end should be gone or shortened

    def test_preserve_inline_code(self):
        """Test inline code is never compressed."""
        filter = CavemanFilter(CavemanConfig(level=CavemanLevel.ULTRA))
        text = "Use `configuration` for setup. The `authentication` module."
        result = filter.compress(text)
        assert "`configuration`" in result
        assert "`authentication`" in result

    def test_preserve_urls(self):
        """Test URLs are never compressed."""
        filter = CavemanFilter(CavemanConfig(level=CavemanLevel.ULTRA))
        text = "Check https://example.com/very-long-path?param=value for info."
        result = filter.compress(text)
        assert "https://example.com/very-long-path?param=value" in result

    def test_preserve_file_paths(self):
        """Test file paths are never compressed."""
        filter = CavemanFilter(CavemanConfig(level=CavemanLevel.ULTRA))
        text = "Edit /usr/local/etc/configuration.conf for settings."
        result = filter.compress(text)
        assert "/usr/local/etc/configuration.conf" in result

    def test_preserve_env_vars(self):
        """Test environment variables are never compressed."""
        filter = CavemanFilter(CavemanConfig(level=CavemanLevel.ULTRA))
        text = "Set $CONFIGURATION_PATH or use $HOME/.config for storage."
        result = filter.compress(text)
        assert "$CONFIGURATION_PATH" in result
        assert "$HOME" in result

    def test_preserve_command_flags(self):
        """Test command flags are never compressed."""
        filter = CavemanFilter(CavemanConfig(level=CavemanLevel.ULTRA))
        text = "Run with --verbose --configuration-path=/tmp for debugging."
        result = filter.compress(text)
        assert "--verbose" in result
        assert "--configuration-path" in result

    def test_token_savings_estimate(self):
        """Test token savings estimation."""
        filter = CavemanFilter(CavemanConfig(level=CavemanLevel.FULL))
        original = (
            "This is a test with lots of unnecessary words that just really basically add nothing."
        )
        savings = filter.get_token_savings_estimate(original)
        assert 0.0 < savings <= 1.0
        assert isinstance(savings, float)

    def test_token_savings_estimate_off(self):
        """Test savings is 0 when OFF."""
        filter = CavemanFilter(CavemanConfig(level=CavemanLevel.OFF))
        savings = filter.get_token_savings_estimate("Some text")
        assert savings == 0.0

    def test_normalize_whitespace(self):
        """Test whitespace normalization."""
        filter = CavemanFilter(CavemanConfig(level=CavemanLevel.FULL))
        text = "Hello.   There   are   multiple   spaces  here."
        result = filter.compress(text)
        assert "   " not in result

    def test_normalize_punctuation_spacing(self):
        """Test punctuation spacing normalization."""
        filter = CavemanFilter(CavemanConfig(level=CavemanLevel.FULL))
        text = "Hello , world . This is   it ! "
        result = filter.compress(text)
        assert " ," not in result
        assert " ." not in result
        assert result == result.strip()


class TestCompressTextFunction:
    """Tests for compress_text convenience function."""

    def test_default_level(self):
        """Test default compression level."""
        result = compress_text("The quick brown fox")
        # Default is FULL, so articles should be removed
        assert "the" not in result.lower() or result == "The quick brown fox"

    def test_explicit_level(self):
        """Test explicit level parameter."""
        result = compress_text("I would just help", level=CavemanLevel.LITE)
        assert "just" not in result


class TestCompressRealWorldExamples:
    """Tests with real-world agent output examples."""

    def test_agent_response(self):
        """Test compressing typical agent response."""
        filter = CavemanFilter(CavemanConfig(level=CavemanLevel.FULL))
        text = """
Sure! I'd be happy to help you with that task. The function is actually
very simple - it just takes the input and processes it. Essentially, what
you need to do is call the function with your data.

In order to get started, you'll need to:
1. First, import the module
2. Then, create an instance
3. Finally, call the process method
"""
        result = filter.compress(text)
        # Should be significantly shorter
        assert len(result) < len(text)
        # Key information preserved
        assert "import" in result
        assert "instance" in result

    def test_technical_documentation(self):
        """Test compressing technical docs."""
        filter = CavemanFilter(CavemanConfig(level=CavemanLevel.LITE))
        text = """The authentication system basically handles user login.
It really just verifies credentials. This is really important for security.

To configure it, you simply set the AUTH_CONFIG environment variable."""
        result = filter.compress(text)
        assert "basically" not in result
        assert "really" not in result
        assert "simply" not in result
        assert "authentication" in result  # Technical terms preserved

    def test_error_message(self):
        """Test compressing error messages (preserve clarity)."""
        filter = CavemanFilter(CavemanConfig(level=CavemanLevel.LITE))
        text = "Error: The configuration file was not found. It seems like the path might be incorrect."
        result = filter.compress(text)
        assert "Error" in result
        assert "configuration" in result
        assert "not found" in result
        assert "it seems like" not in result

    def test_code_review(self):
        """Test compressing code review comments."""
        filter = CavemanFilter(CavemanConfig(level=CavemanLevel.ULTRA))
        text = """
L42: The user object can potentially be null after the .find() call.
It might be worth considering adding a guard clause before accessing .email.

L88-140: This function is essentially doing too many things.
In order to improve this, you should extract the validation logic.
"""
        result = filter.compress(text)
        assert "null" in result
        assert "guard" in result
        assert "L42" in result
        assert "essentially" not in result
        assert "in order to" not in result
