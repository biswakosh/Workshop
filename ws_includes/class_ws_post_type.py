"""
Workshop Post Type Object (`ws_includes/class_ws_post_type.py`).
Python equivalent of `wp-includes/class-wp-post-type.php`.
"""

from typing import Any


class WS_Post_Type:
    """Core class used for interacting with post types."""

    def __init__(self, post_type: str, args: dict[str, Any] | None = None) -> None:
        args = args or {}
        self.name = post_type
        self.label = str(args.get("label", post_type.title() + "s"))
        self.labels = args.get("labels", {"name": self.label, "singular_name": str(args.get("singular", post_type.title()))})
        self.description = str(args.get("description", ""))
        self.public = bool(args.get("public", False))
        self.hierarchical = bool(args.get("hierarchical", False))
        self.show_ui = bool(args.get("show_ui", self.public))
        self.show_in_rest = bool(args.get("show_in_rest", True))
        self.supports = list(args.get("supports", ["title", "editor"]))
        self.taxonomies = list(args.get("taxonomies", []))
        self.has_archive = args.get("has_archive", False)
        self.rewrite = args.get("rewrite", {"slug": post_type})


WP_Post_Type = WS_Post_Type
