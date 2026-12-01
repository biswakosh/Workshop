"""
Term Data Block Bindings Source (`ws_includes/block_bindings/term_data.py`).
Python equivalent of `wp-includes/block-bindings/term-data.php`.
"""

from typing import Any
from ws_includes.taxonomy import get_term


def get_term_data_value(source_args: dict[str, Any], block_instance: Any, attribute_name: str = "") -> Any:
    field = source_args.get("field")
    if not field:
        return None
    ctx = getattr(block_instance, "context", None)
    if ctx is None and isinstance(block_instance, dict):
        ctx = block_instance.get("context", {})
    term_id = (ctx or {}).get("termId")
    taxonomy = (ctx or {}).get("taxonomy", "category")
    if not term_id:
        return None
    term = get_term(int(term_id), str(taxonomy))
    if not term:
        return None
    if field == "link":
        return f"/{term.get('taxonomy', 'category')}/{term.get('slug', '')}/"
    return term.get(field)


def register_block_bindings_term_data_source() -> None:
    from ws_includes.block_bindings import register_block_bindings_source

    register_block_bindings_source(
        "core/term-data",
        {
            "label": "Term Data",
            "get_value_callback": get_term_data_value,
            "uses_context": ["termId", "taxonomy"],
        },
    )
