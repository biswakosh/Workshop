"""
Hello Workshop — Native Python Plugin for Workshop CMS.
Demonstrates Python-native hooks (`add_action`, `add_filter`, `add_shortcode`) inside Workshop.
"""

import random
from ws_includes.formatting import esc_html
from ws_includes.hooks import add_action, add_filter, add_shortcode

PLUGIN_META = {
    "name": "Hello Workshop",
    "version": "1.0.0",
    "author": "Workshop Core Team",
    "description": "Demonstrates native Python plugin hooks, shortcodes ([workshop_badge]), and editorial quotes in Workshop Admin.",
}

QUOTES = [
    "Craft clean systems; let the writer focus on the story.",
    "Open-source publishing in Python, open to the entire theme & plugin ecosystem.",
    "Simplicity is the highest form of architectural discipline.",
]


def register() -> None:
    add_action("admin_notices", lambda: random.choice(QUOTES))
    add_shortcode(
        "workshop_badge",
        lambda attrs, inner=None: (
            f'<span class="ws-plugin-badge">'
            f'{esc_html(attrs.get("text") or inner or "Workshop CMS")}'
            f"</span>"
        ),
    )
    add_filter("the_content", lambda content: content)
