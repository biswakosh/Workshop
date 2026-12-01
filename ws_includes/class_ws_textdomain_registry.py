"""
Workshop Textdomain Registry (`ws_includes/class_ws_textdomain_registry.py`).
Python equivalent of `wp-includes/class-wp-textdomain-registry.php`.
"""


class WS_Textdomain_Registry:
    """Tracks translation file directories per textdomain and locale."""

    def __init__(self) -> None:
        self._domains: dict[str, dict[str, str]] = {}

    def set(self, domain: str, locale: str, path: str) -> None:
        self._domains.setdefault(domain, {})[locale] = path

    def get(self, domain: str, locale: str) -> str | None:
        return self._domains.get(domain, {}).get(locale)


WP_Textdomain_Registry = WS_Textdomain_Registry
