"""
Workshop Regex Matches Mapper (`ws_includes/class_ws_matchesmapregex.py`).
Python equivalent of `wp-includes/class-wp-matchesmapregex.php`.
"""

import re


class WS_MatchesMapRegex:
    """Helper class to map `$matches[N]` placeholders against regex match groups."""

    def __init__(self, subject: str, matches: list[str]) -> None:
        self._subject = subject
        self._matches = matches
        self.output = self._map()

    def _map(self) -> str:
        def _repl(m: re.Match) -> str:
            idx = int(m.group(1))
            return self._matches[idx] if 0 <= idx < len(self._matches) else ""

        return re.sub(r"\$matches\[(\d+)\]", _repl, self._subject)

    @classmethod
    def apply(cls, subject: str, matches: list[str]) -> str:
        return cls(subject, matches).output


WP_MatchesMapRegex = WS_MatchesMapRegex
