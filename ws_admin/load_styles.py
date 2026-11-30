"""
Workshop Stylesheet Concatenator (`ws_admin/load_styles.py`).
Python equivalent of `wp-admin/load-styles.php`.
"""

import ws_config


def handle_load_styles(query: dict[str, str]) -> tuple[int, str, str, dict[str, str]]:
    raw = query.get("load", "common,admin-menu,dashboard,forms,list-tables,ws-admin")
    names = [n.strip().replace("wp-admin", "ws-admin") for n in raw.split(",") if n.strip()]
    css_dir = ws_config.BASE_DIR / "ws_admin" / "css"
    chunks: list[str] = ["/* Workshop Admin Bundled Styles */"]
    for name in names:
        safe = "".join(ch for ch in name if ch.isalnum() or ch in ("-", "_"))
        for candidate in (f"{safe}.min.css", f"{safe}.css"):
            fpath = css_dir / candidate
            if fpath.is_file():
                chunks.append(f"/* === {candidate} === */\n" + fpath.read_text(encoding="utf-8", errors="ignore"))
                break
    return 200, "text/css; charset=utf-8", "\n".join(chunks), {"Cache-Control": "public, max-age=3600"}
