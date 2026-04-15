"""Data Exfiltration Prevention - Prevent unauthorized data transmission."""

import re
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from enum import Enum


class ExfilType(Enum):
    """Types of data exfiltration."""

    API_KEY_LEAK = "api_key_leak"
    URL_EXTERNAL = "url_external"
    BASE64_DATA = "base64_data"
    CREDENTIAL_LEAK = "credential_leak"
    PRIVATE_IP = "private_ip"
    SENSITIVE_FILE = "sensitive_file"


@dataclass
class ExfilMatch:
    """A detected exfiltration attempt."""

    exfil_type: ExfilType
    match: str
    severity: float
    start: int
    end: int


class DataExfiltrationPrevention:
    """Prevent data exfiltration."""

    def __init__(self):
        self._external_url_pattern = re.compile(
            r"https?://(?!localhost|127\.0\.0\.1|0\.0\.0\.0)[^\s<>\"']+", re.I
        )
        self._api_key_pattern = re.compile(
            r"(?:api[_-]?key|token|secret|password|auth)[\s=:]+['\"]?[a-zA-Z0-9_\-]{16,}['\"]?",
            re.I,
        )
        self._base64_pattern = re.compile(
            r"(?:[A-Za-z0-9+/]{4}){10,}(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?"
        )
        self._private_ip_pattern = re.compile(
            r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|"
            r"172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}|"
            r"192\.168\.\d{1,3}\.\d{1,3})\b"
        )
        self._sensitive_file_pattern = re.compile(
            r"(?:\.env|\.pem|\.key|\.p12|\.pfx|credentials\.json|secrets\.json)", re.I
        )

    def detect(self, text: str) -> List[ExfilMatch]:
        """Detect potential exfiltration in text."""
        matches = []

        for match in self._api_key_pattern.finditer(text):
            matches.append(
                ExfilMatch(
                    exfil_type=ExfilType.API_KEY_LEAK,
                    match=match.group(),
                    severity=0.9,
                    start=match.start(),
                    end=match.end(),
                )
            )

        for match in self._external_url_pattern.finditer(text):
            matches.append(
                ExfilMatch(
                    exfil_type=ExfilType.URL_EXTERNAL,
                    match=match.group(),
                    severity=0.5,
                    start=match.start(),
                    end=match.end(),
                )
            )

        for match in self._base64_pattern.finditer(text):
            if len(match.group()) > 100:
                matches.append(
                    ExfilMatch(
                        exfil_type=ExfilType.BASE64_DATA,
                        match=match.group()[:50] + "...",
                        severity=0.7,
                        start=match.start(),
                        end=match.end(),
                    )
                )

        for match in self._private_ip_pattern.finditer(text):
            matches.append(
                ExfilMatch(
                    exfil_type=ExfilType.PRIVATE_IP,
                    match=match.group(),
                    severity=0.6,
                    start=match.start(),
                    end=match.end(),
                )
            )

        for match in self._sensitive_file_pattern.finditer(text):
            matches.append(
                ExfilMatch(
                    exfil_type=ExfilType.SENSITIVE_FILE,
                    match=match.group(),
                    severity=0.8,
                    start=match.start(),
                    end=match.end(),
                )
            )

        matches.sort(key=lambda m: m.start)
        return matches

    def check(self, text: str, threshold: float = 0.7) -> tuple[bool, List[ExfilMatch]]:
        """Check if text contains high-severity exfiltration risks.

        Returns:
            Tuple of (is_safe, detected_matches)
        """
        matches = self.detect(text)
        high_severity = [m for m in matches if m.severity >= threshold]

        return len(high_severity) == 0, high_severity

    def sanitize(self, text: str, replacement: str = "[REDACTED]") -> str:
        """Remove or replace exfiltration risks."""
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

    def get_risk_score(self, text: str) -> float:
        """Get overall risk score for text (0-1)."""
        matches = self.detect(text)

        if not matches:
            return 0.0

        return max(m.severity for m in matches)

    def get_stats(self, text: str) -> Dict[str, Any]:
        """Get statistics about exfiltration risks."""
        matches = self.detect(text)

        stats: Dict[str, Any] = {"total": len(matches)}
        by_type: Dict[str, int] = {}

        for match in matches:
            key = match.exfil_type.value
            by_type[key] = by_type.get(key, 0) + 1

        stats["by_type"] = by_type
        stats["risk_score"] = self.get_risk_score(text)

        return stats
