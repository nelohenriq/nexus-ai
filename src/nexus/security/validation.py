"""Input validation for security."""

import re
from typing import Any, Dict


class InputValidator:
    """Validate inputs for security issues."""

    def __init__(self):
        self._xss_pattern = re.compile(r"<script|</script>", re.IGNORECASE)
        self._sql_pattern = re.compile(
            r"(\b(SELECT|INSERT|UPDATE|DELETE|DROP|UNION)\b)", re.IGNORECASE
        )
        self._path_traversal = re.compile(r"(\.\.[/\\])")

    def validate(self, data: Any) -> bool:
        """Validate input data."""
        if isinstance(data, dict):
            for key, value in data.items():
                if not self.validate(value):
                    return False
            return True
        elif isinstance(data, str):
            return self._validate_string(data)
        return True

    def _validate_string(self, text: str) -> bool:
        """Validate a string for malicious content."""
        if self._xss_pattern.search(text):
            return False
        if self._sql_pattern.search(text):
            return False
        if self._path_traversal.search(text):
            return False
        return True
