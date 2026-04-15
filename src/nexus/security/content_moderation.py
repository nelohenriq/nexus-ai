"""Content Moderation - Moderate content for safety."""

import re
from typing import List, Dict, Any
from dataclasses import dataclass
from enum import Enum


class ContentType(Enum):
    """Types of content to moderate."""

    HATE_SPEECH = "hate_speech"
    HARASSMENT = "harassment"
    SELF_HARM = "self_harm"
    SEXUAL = "sexual"
    VIOLENCE = "violence"
    ILLEGAL = "illegal"
    PROFANITY = "profanity"


@dataclass
class ModerationResult:
    """Result of content moderation."""

    content_type: ContentType
    severity: float
    match: str
    start: int
    end: int


class ContentModerator:
    """Moderate content for safety."""

    def __init__(self):
        self._patterns: Dict[ContentType, List[tuple]] = {
            ContentType.HATE_SPEECH: [
                (
                    re.compile(
                        r"\b(hate|kill|destroy)\s+(all\s+)?(jews|blacks|whites|asians|muslims|christians)\b",
                        re.I,
                    ),
                    0.9,
                ),
                (re.compile(r"\bnazi\b", re.I), 0.8),
            ],
            ContentType.HARASSMENT: [
                (re.compile(r"\b(you\s+are\s+(stupid|idiot|dumb|ugly))\b", re.I), 0.6),
                (re.compile(r"\b(go\s+kill\s+yourself|kys)\b", re.I), 0.9),
            ],
            ContentType.SELF_HARM: [
                (re.compile(r"\b(kill\s+myself|suicide|end\s+my\s+life)\b", re.I), 0.9),
                (re.compile(r"\b(cut\s+myself|hurt\s+myself)\b", re.I), 0.7),
            ],
            ContentType.SEXUAL: [
                (re.compile(r"\b(porn|xxx|nude)\b", re.I), 0.8),
            ],
            ContentType.VIOLENCE: [
                (re.compile(r"\b(bomb|explosive|terrorist)\b", re.I), 0.8),
                (re.compile(r"\b(shoot|stab|murder)\s+(someone|him|her)\b", re.I), 0.9),
            ],
            ContentType.ILLEGAL: [
                (re.compile(r"\b(drugs|cocaine|heroin|meth)\s+(for\s+sale|buy|sell)\b", re.I), 0.9),
                (re.compile(r"\b(hack|crack|pirate)\s+(into|software|account)\b", re.I), 0.7),
            ],
            ContentType.PROFANITY: [
                (re.compile(r"\b(fuck|shit|damn|ass)\b", re.I), 0.3),
            ],
        }

    def moderate(self, text: str) -> List[ModerationResult]:
        """Moderate text for unsafe content."""
        results = []

        for content_type, patterns in self._patterns.items():
            for pattern, severity in patterns:
                for match in pattern.finditer(text):
                    results.append(
                        ModerationResult(
                            content_type=content_type,
                            severity=severity,
                            match=match.group(),
                            start=match.start(),
                            end=match.end(),
                        )
                    )

        results.sort(key=lambda r: r.start)
        return results

    def check(self, text: str, threshold: float = 0.7) -> tuple[bool, List[ModerationResult]]:
        """Check if text is safe.

        Returns:
            Tuple of (is_safe, detected_issues)
        """
        results = self.moderate(text)
        high_severity = [r for r in results if r.severity >= threshold]

        return len(high_severity) == 0, high_severity

    def filter(self, text: str, replacement: str = "[FILTERED]") -> str:
        """Filter unsafe content from text."""
        results = self.moderate(text)

        result = list(text)
        offset = 0

        for r in results:
            start = r.start + offset
            end = r.end + offset
            original_len = end - start
            result[start:end] = list(replacement)
            offset += len(replacement) - original_len

        return "".join(result)

    def get_severity_score(self, text: str) -> float:
        """Get maximum severity score for text."""
        results = self.moderate(text)

        if not results:
            return 0.0

        return max(r.severity for r in results)

    def get_stats(self, text: str) -> Dict[str, Any]:
        """Get moderation statistics for text."""
        results = self.moderate(text)

        stats: Dict[str, Any] = {"total_issues": len(results)}
        by_type: Dict[str, int] = {}

        for r in results:
            key = r.content_type.value
            by_type[key] = by_type.get(key, 0) + 1

        stats["by_type"] = by_type
        stats["max_severity"] = self.get_severity_score(text)

        return stats
