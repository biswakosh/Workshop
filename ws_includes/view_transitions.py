"""
Workshop View Transitions Support (`ws_includes/view_transitions.py`).
Python equivalent of `wp-includes/view-transitions.php`.
"""


def ws_render_view_transitions_meta() -> str:
    """Emit standard View Transitions meta/style directive."""
    return "<style>@view-transition { navigation: auto; }</style>"


wp_render_view_transitions_meta = ws_render_view_transitions_meta
