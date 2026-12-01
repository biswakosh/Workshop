"""
Workshop REST Controller: ClassWSRestBlockPatternCategoriesController ().
Python equivalent of .
"""

from typing import Any
from ws_includes.rest_api.endpoints.controllers import WS_REST_Controller


class ClassWSRestBlockPatternCategoriesController(WS_REST_Controller):
    rest_base = "block_pattern_categories"

    def __init__(self) -> None:
        pass

    def get_items(self, request: dict[str, Any] | None = None) -> dict[str, Any]:
        return {"items": []}

    def get_item(self, request: dict[str, Any] | None = None) -> dict[str, Any]:
        return {"item": {}}

    def create_item(self, request: dict[str, Any] | None = None) -> dict[str, Any]:
        return {"created": True}

    def update_item(self, request: dict[str, Any] | None = None) -> dict[str, Any]:
        return {"updated": True}

    def delete_item(self, request: dict[str, Any] | None = None) -> dict[str, Any]:
        return {"deleted": True}


ClassWPRestBlockPatternCategoriesController = ClassWSRestBlockPatternCategoriesController
