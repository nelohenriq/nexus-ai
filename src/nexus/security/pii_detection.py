"""PII Detection - Detect and redact personally identifiable information."""

import re
from typing import List, Dict, Any
from dataclasses import dataclass
from enum import Enum


class PIIType(Enum):
    """Types of PII."""

    EMAIL = "email"
    PHONE = "phone"
    SSN = "ssn"
    CREDIT_CARD = "credit_card"
    IP_ADDRESS = "ip_address"
    DATE_OF_BIRTH = "date_of_birth"
    ADDRESS = "address"
    NAME = "name"


@dataclass
class PIIMatch:
    """A detected PII match."""

    pii_type: PIIType
    value: str
    start: int
    end: int
    confidence: float


class PIIDetector:
    """Detect PII in text."""

    def __init__(self):
        self._patterns: Dict[PIIType, re.Pattern] = {
            PIIType.EMAIL: re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b"),
            PIIType.PHONE: re.compile(r"\b(?:\+?1[-.]?)?\(?\d{3}\)?[-.]?\d{3}[-.]?\d{4}\b"),
            PIIType.SSN: re.compile(r"\b\d{3}[-]?\d{2}[-]?\d{4}\b"),
            PIIType.CREDIT_CARD: re.compile(
                r"\b(?:4[0-9]{12,15}|5[1-5][0-9]{14}|3[47][0-9]{13})\b"
            ),
            PIIType.IP_ADDRESS: re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"),
        }

    def detect(self, text: str) -> List[PIIMatch]:
        """Detect PII in text."""
        matches = []

        for pii_type, pattern in self._patterns.items():
            for match in pattern.finditer(text):
                matches.append(
                    PIIMatch(
                        pii_type=pii_type,
                        value=match.group(),
                        start=match.start(),
                        end=match.end(),
                        confidence=0.9,
                    )
                )

        matches.sort(key=lambda m: m.start)
        return matches

    def redact(self, text: str, replacement: str = "[REDACTED]") -> str:
        """Redact PII from text."""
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

    def has_pii(self, text: str) -> bool:
        """Check if text contains PII."""
        return len(self.detect(text)) > 0

    def get_stats(self, text: str) -> Dict[str, int]:
        """Get statistics about PII in text."""
        matches = self.detect(text)
        stats: Dict[str, int] = {}

        for match in matches:
            key = match.pii_type.value
            stats[key] = stats.get(key, 0) + 1

        stats["total"] = len(matches)
        return stats
