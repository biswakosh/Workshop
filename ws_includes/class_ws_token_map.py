"""
Workshop Token Map (`ws_includes/class_ws_token_map.py`).
Python equivalent of `wp-includes/class-wp-token-map.php`.
"""


class WS_Token_Map:
    """Fast token lookup map used by the HTML API for entity/character decoding."""

    def __init__(self, mappings: dict[str, str] | None = None) -> None:
        self.mappings = dict(mappings or {})

    @classmethod
    def from_array(cls, mappings: dict[str, str]) -> "WS_Token_Map":
        return cls(mappings)

    def contains(self, token: str) -> bool:
        return token in self.mappings

    def read_token(self, text: str, at_offset: int) -> str | None:
        for k, v in self.mappings.items():
            if text.startswith(k, at_offset):
                return v
        return None


WP_Token_Map = WS_Token_Map
