"""Unit tests for Tokenizer."""

import pytest

from nexus.utils.tokenizer import (
    Tokenizer,
    TokenizerType,
    TokenCountResult,
    get_tokenizer,
    count_tokens,
)


class TestTokenCountResult:
    """Tests for TokenCountResult."""

    def test_defaults(self):
        """Test default values."""
        result = TokenCountResult(
            token_count=10,
            tokenizer_type=TokenizerType.FALLBACK,
            model="test",
        )
        assert result.token_count == 10
        assert result.tokenizer_type == TokenizerType.FALLBACK
        assert result.model == "test"
        assert result.characters == 0
        assert result.words == 0

    def test_to_dict(self):
        """Test converting to dict."""
        result = TokenCountResult(
            token_count=10,
            tokenizer_type=TokenizerType.TIKTOKEN,
            model="gpt-4",
            encoding_name="cl100k_base",
            characters=50,
            words=10,
        )
        data = result.to_dict()
        assert data["token_count"] == 10
        assert data["tokenizer_type"] == "tiktoken"
        assert data["model"] == "gpt-4"
        assert data["characters"] == 50
        assert data["words"] == 10


class TestTokenizer:
    """Tests for Tokenizer."""

    def test_init(self):
        """Test initialization."""
        tokenizer = Tokenizer()
        assert tokenizer._default_model == "gpt-4"

    def test_init_custom_model(self):
        """Test initialization with custom model."""
        tokenizer = Tokenizer(default_model="gpt-3.5-turbo")
        assert tokenizer._default_model == "gpt-3.5-turbo"

    def test_count_tokens_empty(self):
        """Test counting empty text."""
        tokenizer = Tokenizer()
        result = tokenizer.count_tokens("")
        assert result.token_count == 0

    def test_count_tokens_simple(self):
        """Test counting simple text."""
        tokenizer = Tokenizer()
        result = tokenizer.count_tokens("Hello world")
        assert result.token_count > 0
        assert result.characters == 11
        assert result.words == 2

    def test_count_tokens_with_model(self):
        """Test counting with specific model."""
        tokenizer = Tokenizer()
        result = tokenizer.count_tokens("Hello world", model="gpt-4")
        assert result.token_count > 0
        assert result.model == "gpt-4"

    def test_count_tokens_fallback(self):
        """Test fallback token counting."""
        tokenizer = Tokenizer()
        result = tokenizer.count_tokens("Hello world", model="unknown-model")
        assert result.token_count > 0
        assert result.characters == 11

    def test_count_tokens_multiline(self):
        """Test counting multiline text."""
        tokenizer = Tokenizer()
        text = "Line 1\nLine 2\nLine 3"
        result = tokenizer.count_tokens(text)
        assert result.token_count > 0
        assert result.characters == len(text)

    def test_count_tokens_special_chars(self):
        """Test counting text with special characters."""
        tokenizer = Tokenizer()
        text = "Hello @world! #test $value"
        result = tokenizer.count_tokens(text)
        assert result.token_count > 0

    def test_count_messages_tokens_empty(self):
        """Test counting empty messages."""
        tokenizer = Tokenizer()
        result = tokenizer.count_messages_tokens([])
        assert result.token_count > 0  # Has some overhead

    def test_count_messages_tokens_single(self):
        """Test counting single message."""
        tokenizer = Tokenizer()
        messages = [{"role": "user", "content": "Hello world"}]
        result = tokenizer.count_messages_tokens(messages)
        assert result.token_count > 0
        assert result.details["message_count"] == 1

    def test_count_messages_tokens_multiple(self):
        """Test counting multiple messages."""
        tokenizer = Tokenizer()
        messages = [
            {"role": "system", "content": "You are a helpful assistant."},
            {"role": "user", "content": "Hello!"},
            {"role": "assistant", "content": "Hi there!"},
        ]
        result = tokenizer.count_messages_tokens(messages)
        assert result.token_count > 0
        assert result.details["message_count"] == 3

    def test_truncate_to_tokens_no_truncate(self):
        """Test truncation when text is short enough."""
        tokenizer = Tokenizer()
        text = "Hello world"
        result = tokenizer.truncate_to_tokens(text, max_tokens=100)
        assert result == text

    def test_truncate_to_tokens_truncate(self):
        """Test truncation when text is too long."""
        tokenizer = Tokenizer()
        text = "This is a longer piece of text that should be truncated"
        result = tokenizer.truncate_to_tokens(text, max_tokens=5)
        assert len(result) < len(text)

    def test_truncate_to_tokens_empty(self):
        """Test truncating empty text."""
        tokenizer = Tokenizer()
        result = tokenizer.truncate_to_tokens("", max_tokens=10)
        assert result == ""

    def test_get_stats(self):
        """Test getting statistics."""
        tokenizer = Tokenizer()
        tokenizer.count_tokens("Hello world")
        tokenizer.count_tokens("Another text")

        stats = tokenizer.get_stats()
        assert stats["texts_processed"] == 2
        assert "tiktoken_available" in stats

    def test_model_encodings_mapping(self):
        """Test model encodings mapping exists."""
        tokenizer = Tokenizer()
        assert "gpt-4" in tokenizer.MODEL_ENCODINGS
        assert "gpt-3.5-turbo" in tokenizer.MODEL_ENCODINGS
        assert "claude-3-opus" in tokenizer.MODEL_ENCODINGS

    def test_fallback_count_empty(self):
        """Test fallback counting empty text."""
        tokenizer = Tokenizer()
        result = tokenizer._fallback_count("")
        assert result == 0

    def test_fallback_count_simple(self):
        """Test fallback counting simple text."""
        tokenizer = Tokenizer()
        result = tokenizer._fallback_count("Hello world")
        assert result > 0

    def test_fallback_count_special_chars(self):
        """Test fallback counting with special characters."""
        tokenizer = Tokenizer()
        result1 = tokenizer._fallback_count("Hello world")
        result2 = tokenizer._fallback_count("Hello @world!")
        assert result2 > result1  # More special chars = more tokens


class TestGetTokenizer:
    """Tests for get_tokenizer function."""

    def test_singleton(self):
        """Test that get_tokenizer returns singleton."""
        tokenizer1 = get_tokenizer()
        tokenizer2 = get_tokenizer()
        assert tokenizer1 is tokenizer2

    def test_default_model(self):
        """Test default model."""
        tokenizer = get_tokenizer()
        assert tokenizer._default_model == "gpt-4"


class TestCountTokensFunction:
    """Tests for count_tokens convenience function."""

    def test_count_tokens(self):
        """Test count_tokens function."""
        count = count_tokens("Hello world")
        assert count > 0

    def test_count_tokens_empty(self):
        """Test count_tokens with empty string."""
        count = count_tokens("")
        assert count == 0

    def test_count_tokens_with_model(self):
        """Test count_tokens with model."""
        count = count_tokens("Hello world", model="gpt-4")
        assert count > 0


class TestTokenizerType:
    """Tests for TokenizerType enum."""

    def test_values(self):
        """Test enum values."""
        assert TokenizerType.TIKTOKEN.value == "tiktoken"
        assert TokenizerType.FALLBACK.value == "fallback"


class TestThreadSafety:
    """Tests for thread safety."""

    def test_concurrent_count(self):
        """Test concurrent token counting."""
        import threading

        tokenizer = Tokenizer()
        results = []
        errors = []

        def count_text(text):
            try:
                result = tokenizer.count_tokens(text)
                results.append(result.token_count)
            except Exception as e:
                errors.append(str(e))

        threads = [threading.Thread(target=count_text, args=(f"Text {i}",)) for i in range(10)]

        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0
        assert len(results) == 10

    def test_concurrent_get_tokenizer(self):
        """Test concurrent get_tokenizer calls."""
        import threading

        tokenizers = []
        errors = []

        def get_tok():
            try:
                tok = get_tokenizer()
                tokenizers.append(tok)
            except Exception as e:
                errors.append(str(e))

        threads = [threading.Thread(target=get_tok) for _ in range(10)]

        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0
        # All should be the same instance
        assert all(t is tokenizers[0] for t in tokenizers)
