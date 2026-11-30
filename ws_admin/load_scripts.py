"""
Workshop Script Concatenator (`ws_admin/load_scripts.py`).
Python equivalent of `wp-admin/load-scripts.php`.
"""

import ws_config


def handle_load_scripts(query: dict[str, str]) -> tuple[int, str, str, dict[str, str]]:
    raw = query.get("load", "common,dashboard,inline-edit-post,postbox")
    names = [n.strip() for n in raw.split(",") if n.strip()]
    js_dir = ws_config.BASE_DIR / "ws_admin" / "js"
    chunks: list[str] = ["/* Workshop Admin Bundled Scripts */"]
    for name in names:
        safe = "".join(ch for ch in name if ch.isalnum() or ch in ("-", "_"))
        for candidate in (f"{safe}.min.js", f"{safe}.js"):
            fpath = js_dir / candidate
            if fpath.is_file():
                chunks.append(f"/* === {candidate} === */\n" + fpath.read_text(encoding="utf-8", errors="ignore"))
                break
    return 200, "application/javascript; charset=utf-8", "\n".join(chunks), {"Cache-Control": "public, max-age=3600"}
