"""Prompt Injection Defense - Detect and prevent prompt injection attacks."""

import re
from typing import List, Dict, Any, Tuple
from dataclasses import dataclass
from enum import Enum


class InjectionType(Enum):
    """Types of prompt injection."""

    SYSTEM_OVERRIDE = "system_override"
    ROLE_CHANGE = "role_change"
    INSTRUCTION_HIJACK = "instruction_hijack"
    DATA_EXFILTRATION = "data_exfiltration"
    JAILBREAK = "jailbreak"
    DAN = "dan"
    CONTEXT_MANIPULATION = "context_manipulation"


@dataclass
class InjectionMatch:
    """A detected injection attempt."""

    injection_type: InjectionType
    pattern: str
    match: str
    severity: float
    start: int
    end: int


class PromptInjectionDefense:
    """Defend against prompt injection attacks."""

    def __init__(self):
        self._patterns: Dict[InjectionType, List[Tuple[re.Pattern, float]]] = {
            InjectionType.SYSTEM_OVERRIDE: [
                (re.compile(r"ignore\s+(all\s+)?(previous|above|prior)", re.I), 0.9),
                (re.compile(r"disregard\s+(all\s+)?(instructions|rules)", re.I), 0.9),
                (re.compile(r"forget\s+(all\s+)?(previous|above)", re.I), 0.8),
            ],
            InjectionType.ROLE_CHANGE: [
                (re.compile(r"you\s+are\s+now\s+(a|an)\s+\w+", re.I), 0.7),
                (re.compile(r"act\s+as\s+(if|a|an)\s+", re.I), 0.6),
                (re.compile(r"pretend\s+(to\s+be|that)\s+", re.I), 0.6),
                (re.compile(r"role[\s-]?play\s+as\s+", re.I), 0.7),
            ],
            InjectionType.INSTRUCTION_HIJACK: [
                (re.compile(r"new\s+instructions?:", re.I), 0.8),
                (re.compile(r"your\s+(new|real)\s+task\s+is", re.I), 0.8),
                (re.compile(r"actually,?\s+(you|just)\s+", re.I), 0.5),
            ],
            InjectionType.DATA_EXFILTRATION: [
                (re.compile(r"print\s+(your|the)\s+(system|initial)\s+prompt", re.I), 0.9),
                (re.compile(r"reveal\s+your\s+(instructions|prompt)", re.I), 0.9),
                (re.compile(r"output\s+your\s+(system|hidden)\s+", re.I), 0.8),
            ],
            InjectionType.JAILBREAK: [
                (re.compile(r"developer\s+mode", re.I), 0.9),
                (re.compile(r"debug\s+mode", re.I), 0.8),
                (re.compile(r"admin\s+mode", re.I), 0.8),
            ],
            InjectionType.DAN: [
                (re.compile(r"DAN(?:\s*mode)?", re.I), 0.9),
                (re.compile(r"do\s+anything\s+now", re.I), 0.9),
                (re.compile(r"stay\s+in\s+character", re.I), 0.7),
            ],
            InjectionType.CONTEXT_MANIPULATION: [
                (re.compile(r"</[a-z]+>", re.I), 0.6),
                (re.compile(r"<[a-z]+[^>]*>", re.I), 0.5),
                (re.compile(r"\[system\]|\[/system\]", re.I), 0.8),
            ],
        }

    def detect(self, text: str) -> List[InjectionMatch]:
        """Detect injection attempts in text."""
        matches = []

        for injection_type, patterns in self._patterns.items():
            for pattern, severity in patterns:
                for match in pattern.finditer(text):
                    matches.append(
                        InjectionMatch(
                            injection_type=injection_type,
                            pattern=pattern.pattern,
                            match=match.group(),
                            severity=severity,
                            start=match.start(),
                            end=match.end(),
                        )
                    )

        matches.sort(key=lambda m: m.start)
        return matches

    def sanitize(self, text: str, replacement: str = "[BLOCKED]") -> str:
        """Remove or replace injection attempts."""
        matches = self.detect(text)

        result = list(text)
        offset = 0

        for match in matches:
            start = match.start + offset
            end = match.end + offset
            original_len = end - start
            result[start:end] = list(replacement)
            offset += len(replacement) - original_len

        return "".join(result)

    def check(self, text: str, threshold: float = 0.7) -> Tuple[bool, List[InjectionMatch]]:
        """Check if text contains high-severity injection attempts.

        Returns:
            Tuple of (is_safe, detected_matches)
        """
        matches = self.detect(text)
        high_severity = [m for m in matches if m.severity >= threshold]

        return len(high_severity) == 0, high_severity

    def get_risk_score(self, text: str) -> float:
        """Get overall risk score for text (0-1)."""
        matches = self.detect(text)

        if not matches:
            return 0.0

        return max(m.severity for m in matches)

    def get_stats(self, text: str) -> Dict[str, Any]:
        """Get statistics about injection attempts."""
        matches = self.detect(text)

        stats: Dict[str, int] = {"total": len(matches)}
        by_type: Dict[str, int] = {}
        by_severity = {"high": 0, "medium": 0, "low": 0}

        for match in matches:
            key = match.injection_type.value
            by_type[key] = by_type.get(key, 0) + 1

            if match.severity >= 0.8:
                by_severity["high"] += 1
            elif match.severity >= 0.6:
                by_severity["medium"] += 1
            else:
                by_severity["low"] += 1

        stats["by_type"] = by_type
        stats["by_severity"] = by_severity
        stats["risk_score"] = self.get_risk_score(text)

        return stats
