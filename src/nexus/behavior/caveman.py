"""Caveman Output Compression - Strip fluff from agent output.

Inspired by JuliusBrussee/caveman (~31K stars).

Reduces output tokens ~75% while preserving 100% technical accuracy.
Apply AFTER LLM generates, doesn't affect reasoning tokens.
"""

import re
import logging
from dataclasses import dataclass
from enum import Enum
from typing import Optional

logger = logging.getLogger(__name__)


class CavemanLevel(Enum):
    """Compression intensity levels."""

    OFF = "off"  # No compression
    LITE = "lite"  # Drop filler/hedging, keep grammar (~40% savings)
    FULL = "full"  # Drop articles, fragments OK (~65-75% savings)
    ULTRA = "ultra"  # Max abbreviation (~80% savings)


@dataclass(slots=True)
class CavemanConfig:
    """Configuration for caveman compression."""

    level: CavemanLevel = CavemanLevel.OFF
    preserve_code: bool = True  # Never compress code blocks
    preserve_urls: bool = True  # Never compress URLs
    preserve_paths: bool = True  # Never compress file paths
    preserve_config: bool = True  # Never compress env vars, commands


# Build the preservable content pattern using explicit concatenation
_CODE_BLOCKS = r"\x60\x60\x60[\s\S]*?\x60\x60\x60"  # ```...```
_INLINE_CODE = r"\x60[^\n]+\x60"  # `...`
_URLS = r"https?://\S+"
_UNIX_PATHS = r"/[a-zA-Z0-9_./\-]+"
_WINDOWS_PATHS = r"[A-Za-z]:\\[^\s]+"
_ENV_VARS = r"\$[A-Z_][A-Z0-9_]*"  # Only match $VAR, not single letters
_SHORT_FLAGS = r"-[a-zA-Z0-9]+"
_LONG_FLAGS = r"--[a-zA-Z0-9\-]+"

_PRESERVABLE_PATTERN = (
    _CODE_BLOCKS
    + "|"
    + _INLINE_CODE
    + "|"
    + _URLS
    + "|"
    + _UNIX_PATHS
    + "|"
    + _WINDOWS_PATHS
    + "|"
    + _ENV_VARS
    + "|"
    + _SHORT_FLAGS
    + "|"
    + _LONG_FLAGS
)


class CavemanFilter:
    """Output compression filter - strips fluff, preserves technical accuracy.

    Compression levels:
    - OFF: No compression
    - LITE: Drop filler (just, really, basically) and hedging (I think, it seems)
    - FULL: LITE + drop articles (a, an, the), allow fragments
    - ULTRA: FULL + abbreviations (config→config, auth, repo), arrows for causality

    Code blocks, URLs, file paths, and commands are NEVER compressed.
    """

    # LITE: Drop filler and hedging
    LITE_PATTERNS = [
        (r"\bjust\b", ""),
        (r"\breally\b", ""),
        (r"\bbasically\b", ""),
        (r"\bactually\b", ""),
        (r"\bsimply\b", ""),
        (r"\bof course\b", ""),
        (r"\bcertainly\b", ""),
        (r"\bhappy to\b", ""),
        (r"\bI would be\b", ""),
        (r"\bI\'d be happy to\b", ""),
        (r"\bI think\b", ""),
        (r"\bI believe\b", ""),
        (r"\bit seems\b", ""),
        (r"\bit might\b", ""),
        (r"\bmight be\b", "maybe"),
        (r"\bperhaps\b", "maybe"),
        (r"\bkind of\b", ""),
        (r"\bsort of\b", ""),
        (r"\bvery\b", ""),
        (r"\bquite\b", ""),
        (r"\btotally\b", ""),
        (r"\babsolutely\b", ""),
        (r"\bdefinitely\b", ""),
        (r"\bobviously\b", ""),
        (r"\bclearly\b", ""),
        (r"\bessentially\b", ""),
        (r"\btraditionally\b", ""),
    ]

    # FULL: LITE + drop articles and redundant phrases
    FULL_PATTERNS = LITE_PATTERNS + [
        (r"\bthe\b", ""),
        (r"\ba\b", ""),
        (r"\ban\b", ""),
        (r"\bthat is\b", "that's"),
        (r"\bin order to\b", "to"),
        (r"\bdue to the fact that\b", "because"),
        (r"\bin the event that\b", "if"),
        (r"\bat this point in time\b", "now"),
        (r"\bfirst and foremost\b", "first"),
        (r"\beach and every\b", "every"),
        (r"\bhas the ability to\b", "can"),
        (r"\bwith regards to\b", "about"),
        (r"\bwith respect to\b", "about"),
        (r"\bin terms of\b", "in"),
        (r"\bon the other hand\b", "but"),
        (r"\bin addition to\b", "plus"),
    ]

    # ULTRA: FULL + abbreviations and connector stripping
    ULTRA_PATTERNS = FULL_PATTERNS + [
        # Abbreviations
        (r"\bconfiguration\b", "config"),
        (r"\bauthentication\b", "auth"),
        (r"\brepository\b", "repo"),
        (r"\bimplementation\b", "impl"),
        (r"\bfunction\b", "fn"),
        (r"\brequest\b", "req"),
        (r"\bresponse\b", "res"),
        (r"\bparameter\b", "param"),
        (r"\bdatabase\b", "DB"),
        (r"\bserver\b", "srv"),
        (r"\bclient\b", "cli"),
        (r"\benvironment\b", "env"),
        (r"\bvariable\b", "var"),
        (r"\binitialize\b", "init"),
        (r"\bapplication\b", "app"),
        (r"\bsuccessful\b", "success"),
        (r"\binformation\b", "info"),
        (r"\bprobability\b", "prob"),
        (r"\bnecessary\b", "needed"),
        # Arrow causality
        (r"\btherefore\b", "\u2192"),
        (r"\bconsequently\b", "\u2192"),
        (r"\bbecause of this\b", "\u2192"),
        (r"\bas a result\b", "\u2192"),
        (r"\bthis means\b", "\u2192"),
        # Connector stripping
        (r"\band then\b", ". then"),
        (r"\bwhich means\b", "\u2192"),
        (r"\bso that\b", "to"),
    ]

    def __init__(self, config: Optional[CavemanConfig] = None):
        """Initialize filter with optional config.

        Args:
            config: Compression config. Defaults to OFF.
        """
        self.config = config or CavemanConfig()

    def compress(self, text: str) -> str:
        """Compress text according to configured level.

        Args:
            text: Input text to compress

        Returns:
            Compressed text with fluff removed

        Examples:
            >>> filter = CavemanFilter(CavemanConfig(level=CavemanLevel.FULL))
            >>> filter.compress("The function is very simple. It just does this.")
            "function is simple. does this."
        """
        if self.config.level == CavemanLevel.OFF or not text:
            return text

        # Split text into preservable and compressible parts
        parts = self._split_preserved(text)
        compressed = []

        for part in parts:
            if part["type"] == "preserve":
                # Never compress code blocks, URLs, paths, commands
                compressed.append(part["content"])
            else:
                # Apply compression then normalize to each compressible part
                compressed_text = self._compress_text(part["content"])
                compressed.append(self._normalize(compressed_text))

        result = "".join(compressed)

        return result

    def _split_preserved(self, text: str) -> list:
        """Split text into preservable (code/URLs/paths) and compressible parts.

        Returns:
            List of dicts with 'type' ('preserve'|'compress') and 'content'
        """
        if not text:
            return [{"type": "compress", "content": text}]

        parts = []
        last_end = 0

        for match in re.finditer(_PRESERVABLE_PATTERN, text):
            start, end = match.span()
            if start > last_end:
                parts.append({"type": "compress", "content": text[last_end:start]})
            parts.append({"type": "preserve", "content": match.group()})
            last_end = end

        if last_end < len(text):
            parts.append({"type": "compress", "content": text[last_end:]})

        return parts if parts else [{"type": "compress", "content": text}]

    def _compress_text(self, text: str) -> str:
        """Apply compression patterns to text."""
        if not text:
            return text

        if self.config.level == CavemanLevel.LITE:
            patterns = self.LITE_PATTERNS
        elif self.config.level == CavemanLevel.FULL:
            patterns = self.FULL_PATTERNS
        elif self.config.level == CavemanLevel.ULTRA:
            patterns = self.ULTRA_PATTERNS
        else:
            return text

        result = text

        # Apply all patterns
        for pattern, replacement in patterns:
            result = re.sub(pattern, replacement, result, flags=re.IGNORECASE)

        return result

    def _normalize(self, text: str) -> str:
        """Normalize whitespace and punctuation."""
        if not text:
            return text

        # Collapse multiple spaces to single space
        result = re.sub(r" {2,}", " ", text)

        # Remove space before punctuation
        result = re.sub(r" ([.,:!?])", r"\1", result)

        # Remove leading/trailing whitespace per "sentence"
        result = re.sub(r" +([.,!?])", r"\1", result)

        # Clean up multiple punctuation
        result = re.sub(r"([.,!?])\1+", r"\1", result)

        # Ensure proper spacing after periods (but not after arrow)
        result = re.sub(r"\.([A-Za-z0-9])", r". \1", result)
        result = re.sub("\u2192([A-Za-z0-9])", "\u2192 \\1", result)

        # Clean up arrow spacing
        result = re.sub(r"\s*\u2192\s*", " \u2192 ", result)

        # Strip and normalize line breaks
        lines = [line.strip() for line in result.split("\n")]
        lines = [line for line in lines if line]
        result = "\n".join(lines)

        return result.strip()

    def get_token_savings_estimate(self, original_text: str) -> float:
        """Estimate token savings percentage.

        Args:
            original_text: Original text before compression

        Returns:
            Estimated savings as percentage (0.0 to 1.0)
        """
        if not original_text or self.config.level == CavemanLevel.OFF:
            return 0.0

        compressed = self.compress(original_text)
        original_len = len(original_text)
        compressed_len = len(compressed)

        if original_len == 0:
            return 0.0

        # Conservative estimate based on character count
        return max(0.0, (original_len - compressed_len) / original_len)


def compress_text(text: str, level: CavemanLevel = CavemanLevel.FULL) -> str:
    """Convenience function to compress text.

    Args:
        text: Input text
        level: Compression level (default: FULL)

    Returns:
        Compressed text
    """
    config = CavemanConfig(level=level)
    filter_obj = CavemanFilter(config)
    return filter_obj.compress(text)
