"""Output filtering for security."""

import re
from dataclasses import dataclass
from typing import List


@dataclass
class FilterResult:
    """Result of filtering."""

    original: str
    redacted: str
    matches: List[str]


class OutputFilter:
    """Filter sensitive information from output."""

    def __init__(self):
        self._email_pattern = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b")
        self._phone_pattern = re.compile(r"\b\d{3}[-.\s]?\d{3}[-.\s]?\d{4}\b")
        self._ssn_pattern = re.compile(r"\b\d{3}[-]?\d{2}[-]?\d{4}\b")
        self._api_key_pattern = re.compile(
            r'\b(?:api[_-]?key|token|secret)[=:\s]+["\']?([a-zA-Z0-9_-]{16,})["\']?', re.IGNORECASE
        )

    def filter(self, text: str) -> FilterResult:
        """Filter sensitive information from text."""
        matches = []

        email_matches = self._email_pattern.findall(text)
        for _ in email_matches:
            matches.append("[EMAIL]")

        phone_matches = self._phone_pattern.findall(text)
        for _ in phone_matches:
            matches.append("[PHONE_US]")

        ssn_matches = self._ssn_pattern.findall(text)
        for _ in ssn_matches:
            matches.append("[SSN]")

        redacted = self._email_pattern.sub("[EMAIL]", text)
        redacted = self._phone_pattern.sub("[PHONE_US]", redacted)
        redacted = self._ssn_pattern.sub("[SSN]", redacted)
        redacted = self._api_key_pattern.sub("[API_KEY]", redacted)

        return FilterResult(original=text, redacted=redacted, matches=matches)
