"""
Workshop Auto-Embed Engine (`ws_includes/class_ws_embed.py`).
Python equivalent of `wp-includes/class-wp-embed.php`.
"""

import re
from ws_includes.embed import wp_oembed_get


class WS_Embed:
    """Processes URLs on separate lines in post content into oEmbed HTML."""

    def autoembed(self, content: str) -> str:
        def _repl(match: re.Match) -> str:
            url = match.group(1).strip()
            return wp_oembed_get(url) or url

        return re.sub(r"^(https?://[^\s<]+)$", _repl, content, flags=re.MULTILINE)


WP_Embed = WS_Embed
