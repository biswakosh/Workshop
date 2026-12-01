"""Font Collection (`ws_includes/fonts/class_ws_font_collection.py`)."""
from typing import Any


class WS_Font_Collection:
    """Represents a curated font collection for the Font Library."""

    def __init__(self, slug: str, data: dict[str, Any] | None = None) -> None:
        self.slug = slug
        self.data = dict(data or {})
        self.name = str(self.data.get("name", slug.title()))
        self.font_families = list(self.data.get("font_families", []))

    def get_data(self) -> dict[str, Any]:
        return {"slug": self.slug, "name": self.name, "font_families": self.font_families, **self.data}


WP_Font_Collection = WS_Font_Collection
