"""
Workshop Taxonomy Object (`ws_includes/class_ws_taxonomy.py`).
Python equivalent of `wp-includes/class-wp-taxonomy.php`.
"""

from typing import Any


class WS_Taxonomy:
    """Core class used for interacting with taxonomies."""

    def __init__(self, taxonomy: str, object_type: list[str] | str = "post", args: dict[str, Any] | None = None) -> None:
        args = args or {}
        self.name = taxonomy
        self.object_type = [object_type] if isinstance(object_type, str) else list(object_type)
        self.label = str(args.get("label", taxonomy.title()))
        self.labels = args.get("labels", {"name": self.label, "singular_name": str(args.get("singular", taxonomy.title()))})
        self.description = str(args.get("description", ""))
        self.public = bool(args.get("public", True))
        self.hierarchical = bool(args.get("hierarchical", taxonomy == "category"))
        self.show_ui = bool(args.get("show_ui", True))
        self.show_in_rest = bool(args.get("show_in_rest", True))
        self.rewrite = args.get("rewrite", {"slug": taxonomy})


WP_Taxonomy = WS_Taxonomy
