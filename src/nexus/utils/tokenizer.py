"""Tokenizer - Accurate token counting with tiktoken.

This module provides:
- Token counting with tiktoken
- Model-specific encodings
- Fallback for unknown models
- Thread-safe operations
"""

import threading
import logging
from typing import Dict, Optional, Any, List
from dataclasses import dataclass, field
from enum import Enum

logger = logging.getLogger(__name__)

# Try to import tiktoken, fall back gracefully
try:
    import tiktoken

    TIKTOKEN_AVAILABLE = True
except ImportError:
    TIKTOKEN_AVAILABLE = False
    logger.warning("tiktoken not available, using fallback tokenizer")


class TokenizerType(Enum):
    """Type of tokenizer."""

    TIKTOKEN = "tiktoken"
    FALLBACK = "fallback"


@dataclass(slots=True)
class TokenCountResult:
    """Result of token counting."""

    token_count: int
    tokenizer_type: TokenizerType
    model: str
    encoding_name: str = ""
    characters: int = 0
    words: int = 0
    details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "token_count": self.token_count,
            "tokenizer_type": self.tokenizer_type.value,
            "model": self.model,
            "encoding_name": self.encoding_name,
            "characters": self.characters,
            "words": self.words,
            "details": self.details,
        }


class Tokenizer:
    """Accurate token counter with tiktoken integration.

    Features:
    - Model-specific encodings
    - Fallback for unknown models
    - Thread-safe operations
    - Caching for performance
    """

    # Mapping of model names to tiktoken encodings
    MODEL_ENCODINGS = {
        # OpenAI GPT-4 models
        "gpt-4": "cl100k_base",
        "gpt-4-turbo": "cl100k_base",
        "gpt-4-turbo-preview": "cl100k_base",
        "gpt-4o": "cl100k_base",
        "gpt-4o-mini": "cl100k_base",
        # OpenAI GPT-3.5 models
        "gpt-3.5-turbo": "cl100k_base",
        "gpt-3.5-turbo-instruct": "cl100k_base",
        # OpenAI legacy models
        "gpt-4-32k": "cl100k_base",
        "text-davinci-003": "p50k_base",
        "text-davinci-002": "p50k_base",
        "text-davinci-001": "r50k_base",
        "davinci": "r50k_base",
        "curie": "r50k_base",
        "babbage": "r50k_base",
        "ada": "r50k_base",
        # Anthropic models (use cl100k_base as approximation)
        "claude-3-opus": "cl100k_base",
        "claude-3-sonnet": "cl100k_base",
        "claude-3-haiku": "cl100k_base",
        "claude-3-5-sonnet": "cl100k_base",
        "claude-2": "cl100k_base",
        "claude-2.1": "cl100k_base",
        "claude-instant-1": "cl100k_base",
        # Other providers (use cl100k_base as approximation)
        "llama-2": "cl100k_base",
        "llama-3": "cl100k_base",
        "mistral": "cl100k_base",
        "mixtral": "cl100k_base",
        "gemini-pro": "cl100k_base",
        "gemini-1.5-pro": "cl100k_base",
    }

    # Default encoding for unknown models
    DEFAULT_ENCODING = "cl100k_base"

    def __init__(self, default_model: str = "gpt-4"):
        """Initialize the tokenizer.

        Args:
            default_model: Default model to use for tokenization
        """
        self._default_model = default_model
        self._encodings: Dict[str, Any] = {}
        self._lock = threading.RLock()
        self._stats = {
            "tokens_counted": 0,
            "texts_processed": 0,
            "cache_hits": 0,
            "fallback_uses": 0,
        }

    def _get_encoding(self, model: str) -> tuple:
        """Get the encoding for a model.

        Args:
            model: Model name

        Returns:
            Tuple of (encoding, tokenizer_type)
        """
        if not TIKTOKEN_AVAILABLE:
            return None, TokenizerType.FALLBACK

        with self._lock:
            encoding_name = self.MODEL_ENCODINGS.get(model, self.DEFAULT_ENCODING)

            if encoding_name in self._encodings:
                self._stats["cache_hits"] += 1
                return self._encodings[encoding_name], TokenizerType.TIKTOKEN

            try:
                encoding = tiktoken.get_encoding(encoding_name)
                self._encodings[encoding_name] = encoding
                return encoding, TokenizerType.TIKTOKEN
            except Exception as e:
                logger.warning(f"Failed to get encoding for {encoding_name}: {e}")
                return None, TokenizerType.FALLBACK

    def count_tokens(
        self,
        text: str,
        model: Optional[str] = None,
    ) -> TokenCountResult:
        """Count tokens in text.

        Args:
            text: Text to count tokens for
            model: Model to use for tokenization (uses default if None)

        Returns:
            TokenCountResult with token count and details
        """
        if not text:
            return TokenCountResult(
                token_count=0,
                tokenizer_type=TokenizerType.FALLBACK,
                model=model or self._default_model,
                characters=0,
                words=0,
            )

        model = model or self._default_model
        encoding, tokenizer_type = self._get_encoding(model)

        characters = len(text)
        words = len(text.split())

        with self._lock:
            self._stats["texts_processed"] += 1

        if tokenizer_type == TokenizerType.TIKTOKEN and encoding is not None:
            tokens = encoding.encode(text)
            token_count = len(tokens)
            with self._lock:
                self._stats["tokens_counted"] += token_count

            return TokenCountResult(
                token_count=token_count,
                tokenizer_type=TokenizerType.TIKTOKEN,
                model=model,
                encoding_name=self.MODEL_ENCODINGS.get(model, self.DEFAULT_ENCODING),
                characters=characters,
                words=words,
                details={
                    "tokens": tokens[:100] if len(tokens) <= 100 else None,
                },
            )
        else:
            # Fallback: estimate tokens based on words
            # Average ratio for English: ~1.3 tokens per word
            # This is a rough approximation
            estimated_tokens = self._fallback_count(text)
            with self._lock:
                self._stats["tokens_counted"] += estimated_tokens
                self._stats["fallback_uses"] += 1

            return TokenCountResult(
                token_count=estimated_tokens,
                tokenizer_type=TokenizerType.FALLBACK,
                model=model,
                encoding_name="fallback",
                characters=characters,
                words=words,
                details={"estimated": True},
            )

    def _fallback_count(self, text: str) -> int:
        """Fallback token counting when tiktoken is unavailable.

        Uses a simple heuristic:
        - Count words
        - Add ~30% for punctuation and special tokens
        - Account for longer words

        Args:
            text: Text to count

        Returns:
            Estimated token count
        """
        if not text:
            return 0

        # Split by whitespace
        words = text.split()
        word_count = len(words)

        # Base estimate: 1.3 tokens per word
        base_estimate = int(word_count * 1.3)

        # Account for special characters
        special_chars = sum(1 for c in text if c in "{}[]()<>@#$%^&*")

        # Account for newlines (each newline is typically 1-2 tokens)
        newlines = text.count("\n")

        # Account for punctuation
        punctuation = sum(1 for c in text if c in ".,!?;:'\"")

        # Total estimate
        estimate = base_estimate + special_chars + newlines + (punctuation // 2)

        return max(estimate, 1)

    def count_messages_tokens(
        self,
        messages: List[Dict[str, Any]],
        model: Optional[str] = None,
    ) -> TokenCountResult:
        """Count tokens in a list of chat messages.

        Args:
            messages: List of message dictionaries with 'role' and 'content'
            model: Model to use for tokenization

        Returns:
            TokenCountResult with total token count
        """
        total_tokens = 0
        total_chars = 0
        total_words = 0

        model = model or self._default_model
        encoding, tokenizer_type = self._get_encoding(model)

        for message in messages:
            role = message.get("role", "")
            content = message.get("content", "")

            # Role tokens (typically 1-4 tokens per role)
            role_tokens = len(role.split()) + 2  # role + separators

            # Content tokens
            if content:
                if tokenizer_type == TokenizerType.TIKTOKEN and encoding is not None:
                    content_tokens = len(encoding.encode(content))
                else:
                    content_tokens = self._fallback_count(content)
            else:
                content_tokens = 0

            total_tokens += role_tokens + content_tokens + 4  # message overhead
            total_chars += len(role) + len(content)
            total_words += len(role.split()) + len(content.split())

        # Add message formatting overhead (varies by model)
        total_tokens += 3  # Every reply is primed with <im_start>assistant

        with self._lock:
            self._stats["tokens_counted"] += total_tokens

        return TokenCountResult(
            token_count=total_tokens,
            tokenizer_type=tokenizer_type,
            model=model,
            encoding_name=self.MODEL_ENCODINGS.get(model, self.DEFAULT_ENCODING),
            characters=total_chars,
            words=total_words,
            details={"message_count": len(messages)},
        )

    def truncate_to_tokens(
        self,
        text: str,
        max_tokens: int,
        model: Optional[str] = None,
    ) -> str:
        """Truncate text to fit within max tokens.

        Args:
            text: Text to truncate
            max_tokens: Maximum number of tokens
            model: Model to use for tokenization

        Returns:
            Truncated text
        """
        if not text:
            return text

        model = model or self._default_model
        encoding, tokenizer_type = self._get_encoding(model)

        if tokenizer_type == TokenizerType.TIKTOKEN and encoding is not None:
            tokens = encoding.encode(text)
            if len(tokens) <= max_tokens:
                return text
            truncated_tokens = tokens[:max_tokens]
            return encoding.decode(truncated_tokens)
        else:
            # Fallback: estimate based on words
            words = text.split()
            # Estimate words per token ratio (~0.77 words per token)
            estimated_words_per_token = 0.77
            target_words = int(max_tokens * estimated_words_per_token)
            return " ".join(words[:target_words])

    def get_stats(self) -> Dict[str, Any]:
        """Get tokenizer statistics.

        Returns:
            Statistics dictionary
        """
        with self._lock:
            return {
                **self._stats,
                "tiktoken_available": TIKTOKEN_AVAILABLE,
                "cached_encodings": len(self._encodings),
            }


# Global tokenizer instance
_tokenizer: Optional[Tokenizer] = None
_tokenizer_lock = threading.Lock()


def get_tokenizer(default_model: str = "gpt-4") -> Tokenizer:
    """Get the global tokenizer instance.

    Args:
        default_model: Default model to use

    Returns:
        Tokenizer instance
    """
    global _tokenizer
    if _tokenizer is None:
        with _tokenizer_lock:
            if _tokenizer is None:
                _tokenizer = Tokenizer(default_model=default_model)
    return _tokenizer


def count_tokens(
    text: str,
    model: Optional[str] = None,
) -> int:
    """Convenience function to count tokens.

    Args:
        text: Text to count tokens for
        model: Model to use for tokenization

    Returns:
        Number of tokens
    """
    return get_tokenizer().count_tokens(text, model).token_count
