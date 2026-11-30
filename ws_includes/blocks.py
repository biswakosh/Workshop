"""
Workshop Gutenberg Block Parsing & Rendering APIs (`ws_includes/blocks.py`).
Python equivalent of WordPress `wp-includes/blocks.php`.
"""

import json
import re
from typing import Any, Callable

_registered_blocks: dict[str, dict[str, Any]] = {}


def register_block_type(block_name: str, args: dict[str, Any] | None = None) -> dict[str, Any]:
    """Register a block type."""
    data = {"name": block_name, "render_callback": None}
    if args:
        data.update(args)
    _registered_blocks[block_name] = data
    return data


def unregister_block_type(block_name: str) -> None:
    """Unregister a block type."""
    if block_name in _registered_blocks:
        del _registered_blocks[block_name]


def parse_blocks(content: str) -> list[dict[str, Any]]:
    """Parse block comments into an array of block structures."""
    if not content:
        return []
    # Pattern: <!-- wp:(core\/[a-z0-9\-]+|[a-z0-9\-]+\/[a-z0-9\-]+|[a-z0-9\-]+)\s*(\{.*?\})?\s*-->([\s\S]*?)<!-- \/wp:\1 -->
    # or self-closing <!-- wp:... /-->
    blocks: list[dict[str, Any]] = []
    pattern = re.compile(r"<!--\s+wp:([a-zA-Z0-9\-\/]+)\s*(\{.*?\})?\s*(?:/-->|-->([\s\S]*?)<!--\s+/wp:\1\s*-->)")
    pos = 0
    for match in pattern.finditer(content):
        # Leading plain text before block
        if match.start() > pos:
            free = content[pos:match.start()].strip()
            if free:
                blocks.append({"blockName": None, "attrs": {}, "innerBlocks": [], "innerHTML": free, "innerContent": [free]})
        block_name = match.group(1)
        if not block_name.startswith("core/") and "/" not in block_name:
            block_name = f"core/{block_name}"
        raw_attrs = match.group(2)
        attrs = {}
        if raw_attrs:
            try:
                attrs = json.loads(raw_attrs)
            except Exception:
                attrs = {}
        inner_html = match.group(3) or ""
        blocks.append({
            "blockName": block_name,
            "attrs": attrs,
            "innerBlocks": [],
            "innerHTML": inner_html,
            "innerContent": [inner_html],
        })
        pos = match.end()

    # Trailing content
    if pos < len(content):
        trailing = content[pos:].strip()
        if trailing:
            blocks.append({"blockName": None, "attrs": {}, "innerBlocks": [], "innerHTML": trailing, "innerContent": [trailing]})
    return blocks


def render_block(parsed_block: dict[str, Any]) -> str:
    """Render a single parsed block."""
    block_name = parsed_block.get("blockName")
    if not block_name:
        return str(parsed_block.get("innerHTML", ""))

    reg = _registered_blocks.get(block_name)
    if reg and callable(reg.get("render_callback")):
        return str(reg["render_callback"](parsed_block.get("attrs", {}), parsed_block.get("innerHTML", "")))

    return str(parsed_block.get("innerHTML", ""))


def do_blocks(content: str) -> str:
    """Parse and render all blocks within HTML content."""
    blocks = parse_blocks(content)
    return "".join(render_block(b) for b in blocks)


def serialize_blocks(blocks: list[dict[str, Any]]) -> str:
    """Serialize an array of block structures into a block markup string."""
    pieces = []
    for b in blocks:
        name = b.get("blockName")
        if not name:
            pieces.append(b.get("innerHTML", ""))
            continue
        short_name = name.replace("core/", "")
        attrs = b.get("attrs", {})
        attr_str = f" {json.dumps(attrs)}" if attrs else ""
        inner = b.get("innerHTML", "")
        if inner:
            pieces.append(f"<!-- wp:{short_name}{attr_str} -->\n{inner}\n<!-- /wp:{short_name} -->")
        else:
            pieces.append(f"<!-- wp:{short_name}{attr_str} /-->")
    return "\n\n".join(pieces)
