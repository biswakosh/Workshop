"""
Workshop Theme Engine (`ws_compat/theme_engine.py`).
Supports Native Workshop Themes, WordPress Block Themes (FSE: theme.json + templates/*.html + patterns/*.php),
and WordPress Classic PHP Themes (*.php).
"""

import io
import json
import re
import shutil
import zipfile
from pathlib import Path
from typing import Any, Optional

import ws_config
from ws_compat.php_bridge import (
    evaluate_wp_pattern_php,
    parse_theme_headers,
    render_classic_php_theme,
)
from ws_includes.db import get_option
from ws_includes.formatting import esc_attr, esc_html, esc_url, format_date
from ws_includes.hooks import (
    apply_filters,
    do_action,
    do_shortcode,
    render_enqueued_footer_assets,
    render_enqueued_head_assets,
)
from ws_includes.query import WS_Query, get_comments_for_post, get_terms
from ws_admin.views_public_html import get_public_html_settings, list_public_html_projects


def _render_public_html_showcase_html() -> str:
    cfg = get_public_html_settings()
    if not cfg.get("show_on_homepage", True):
        return ""
    projects = list_public_html_projects()
    if not projects:
        return '<div class="ws-card" style="text-align:center;padding:2rem;"><p class="ws-muted">No software or app projects uploaded in public_html yet. Visit <a href="/ws-admin/public-html">Admin → Public html</a> to upload and host your apps.</p></div>'

    cards = ""
    for p in projects:
        badge = '<span style="background:#e0f2fe;color:#0369a1;padding:2px 8px;border-radius:4px;font-size:11px;font-weight:600;">Folder</span>' if p["is_dir"] else ('<span style="background:#fef3c7;color:#b45309;padding:2px 8px;border-radius:4px;font-size:11px;font-weight:600;">Archive</span>' if p["is_zip"] else '<span style="background:#f1f5f9;color:#475569;padding:2px 8px;border-radius:4px;font-size:11px;font-weight:600;">File</span>')
        cards += f"""
        <div class="ws-card" style="display:flex;flex-direction:column;justify-content:space-between;gap:12px;background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:20px;">
          <div>
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
              {badge}
              <span class="ws-muted tabular-nums" style="font-size:12px;">{p['size_kb']} KB</span>
            </div>
            <h3 style="margin:0 0 6px;font-size:18px;font-weight:700;"><a href="{esc_url(p['url'])}" target="_blank" style="color:#0f172a;text-decoration:none;">{esc_html(p['name'])} ↗</a></h3>
            <p class="ws-muted" style="margin:0;font-size:13.5px;line-height:1.5;">Hosted inside public_html. Ready to execute and run live in browser.</p>
          </div>
          <div style="display:flex;gap:8px;margin-top:8px;">
            <a href="{esc_url(p['url'])}" target="_blank" class="ws-btn ws-btn-primary ws-btn-sm" style="flex:1;text-align:center;box-sizing:border-box;background:#0f172a;color:#fff;padding:8px 12px;border-radius:6px;text-decoration:none;font-weight:600;">Launch Project ↗</a>
            <a href="/ws-admin/public-html" class="ws-btn ws-btn-sm" style="background:#f1f5f9;color:#0f172a;padding:8px 12px;border-radius:6px;text-decoration:none;font-weight:600;border:1px solid #cbd5e1;">Manage</a>
          </div>
        </div>
        """
    return f"""
    <div style="margin:2.5rem 0;">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:16px;">
        <div>
          <h2 style="margin:0;font-size:1.5rem;font-weight:800;letter-spacing:-0.02em;">public_html — Hosted Software &amp; Apps</h2>
          <p class="ws-muted" style="margin:4px 0 0;font-size:0.95rem;">Projects and software hosted in your public_html workspace directory.</p>
        </div>
        <a href="/ws-admin/public-html" class="ws-btn ws-btn-primary" style="background:#0284c7;color:#fff;padding:8px 16px;border-radius:6px;text-decoration:none;font-weight:600;font-size:13.5px;">+ Upload Project</a>
      </div>
      <div style="display:grid;grid-template-columns:repeat(auto-fill, minmax(280px, 1fr));gap:18px;">
        {cards}
      </div>
    </div>
    """


def _themes_root() -> Path:
    ws_config.WS_THEMES_DIR.mkdir(parents=True, exist_ok=True)
    return ws_config.WS_THEMES_DIR


def list_themes() -> list[dict[str, Any]]:
    active_slug = get_option("stylesheet", ws_config.WS_DEFAULT_THEME)
    themes: list[dict[str, Any]] = []
    root = _themes_root()

    for entry in sorted(root.iterdir(), key=lambda p: p.name.lower()):
        if not entry.is_dir():
            continue
        style_css = entry / "style.css"
        theme_json = entry / "theme.json"
        if not style_css.exists() and not theme_json.exists() and not (entry / "index.php").exists():
            continue
        has_templates = (entry / "templates").is_dir() or (entry / "index.php").exists() or (entry / "template.py").exists()
        if not has_templates:
            continue

        meta = parse_theme_headers(style_css) if style_css.exists() else {}
        if (entry / "template.py").exists():
            engine_type = "Workshop Native"
        elif theme_json.exists() and (entry / "templates").is_dir():
            engine_type = "Block Theme (FSE)"
        else:
            engine_type = "Classic PHP Theme"

        screenshot = ""
        for ext in ("png", "jpg", "jpeg", "webp"):
            if (entry / f"screenshot.{ext}").exists():
                screenshot = f"/ws-content/themes/{entry.name}/screenshot.{ext}"
                break

        styles_dir = entry / "styles"
        variations = []
        if styles_dir.is_dir():
            for sf in sorted(styles_dir.glob("*.json")):
                variations.append(sf.stem)

        themes.append(
            {
                "slug": entry.name,
                "name": meta.get("name") or entry.name.replace("-", " ").title(),
                "version": meta.get("version", "1.0.0"),
                "author": meta.get("author", "Workshop Community"),
                "description": meta.get("description", ""),
                "tags": meta.get("tags", ""),
                "engine": engine_type,
                "active": entry.name == active_slug,
                "screenshot": screenshot,
                "variations": variations,
            }
        )
    return themes


def get_theme_fonts(theme_slug: str) -> list[dict[str, Any]]:
    """Inspect font families declared in theme.json or stored in ws-content/fonts."""
    theme_dir = _themes_root() / theme_slug
    fonts: list[dict[str, Any]] = []
    tj = theme_dir / "theme.json"
    if tj.exists():
        try:
            data = json.loads(tj.read_text(encoding="utf-8", errors="ignore"))
            for ff in data.get("settings", {}).get("typography", {}).get("fontFamilies", []):
                fonts.append(
                    {
                        "name": ff.get("name", ff.get("slug", "Font")),
                        "slug": ff.get("slug", ""),
                        "fontFamily": ff.get("fontFamily", ""),
                        "faces": len(ff.get("fontFace", [])),
                        "source": f"Theme ({theme_slug})",
                    }
                )
        except Exception:
            pass
    custom_fonts_dir = ws_config.WS_CONTENT_DIR / "fonts"
    if custom_fonts_dir.is_dir():
        for fpath in sorted(custom_fonts_dir.iterdir()):
            if fpath.suffix.lower() in (".woff2", ".woff", ".ttf", ".otf"):
                fonts.append(
                    {
                        "name": fpath.stem.replace("-", " ").title(),
                        "slug": fpath.stem,
                        "fontFamily": f"'{fpath.stem}', sans-serif",
                        "faces": 1,
                        "source": f"Uploaded ({fpath.name})",
                    }
                )
    return fonts


def install_theme_zip(raw_bytes: bytes) -> tuple[bool, str]:
    """Extract and validate an uploaded WordPress or Workshop theme .zip package."""
    try:
        zf = zipfile.ZipFile(io.BytesIO(raw_bytes))
    except zipfile.BadZipFile:
        return False, "Invalid ZIP archive."

    names = [n for n in zf.namelist() if not n.startswith("__MACOSX")]
    if not names:
        return False, "ZIP archive is empty."

    top_dirs = {n.split("/")[0] for n in names if "/" in n}
    if len(top_dirs) != 1:
        return False, "Theme ZIP must contain a single top-level theme folder."

    slug = re.sub(r"[^a-zA-Z0-9_-]", "", next(iter(top_dirs)))
    if not slug:
        return False, "Invalid theme folder name."

    has_style = any(n.endswith("style.css") or n.endswith("theme.json") for n in names)
    if not has_style:
        return False, "No style.css or theme.json found inside theme archive."

    dest = _themes_root() / slug
    if dest.exists():
        shutil.rmtree(dest)

    for info in zf.infolist():
        if info.filename.startswith("__MACOSX") or info.is_dir():
            continue
        rel = Path(info.filename)
        if rel.is_absolute() or ".." in rel.parts:
            continue
        target = _themes_root() / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        with zf.open(info) as src, open(target, "wb") as out:
            shutil.copyfileobj(src, out)

    return True, f"Theme '{slug}' installed successfully and is ready to activate."


def delete_theme(slug: str) -> tuple[bool, str]:
    """Delete an installed theme directory if it is not the active theme."""
    cleaned = str(slug or "").strip()
    if not cleaned or not re.fullmatch(r"[a-zA-Z0-9_-]+", cleaned):
        return False, "Invalid theme slug."

    active_slug = str(get_option("stylesheet", ws_config.WS_DEFAULT_THEME))
    if cleaned == active_slug:
        return False, f"Cannot delete active theme '{cleaned}'. Activate another theme first."

    root = _themes_root().resolve()
    target = (root / cleaned).resolve()
    if target.parent != root or not target.is_dir():
        return False, f"Theme '{cleaned}' was not found."

    shutil.rmtree(target)
    return True, f"Theme '{cleaned}' deleted permanently."


def _compile_theme_json_css(theme_dir: Path, theme_slug: str) -> str:
    """Compile WordPress theme.json (+ optional variation + custom background/fonts) into CSS."""
    tj_path = theme_dir / "theme.json"
    data: dict[str, Any] = {}
    if tj_path.exists():
        try:
            data = json.loads(tj_path.read_text(encoding="utf-8", errors="ignore"))
        except Exception:
            data = {}

    variation = get_option("ws_theme_variation", "default")
    if variation and variation != "default":
        var_file = theme_dir / "styles" / f"{variation}.json"
        if not var_file.exists():
            var_file = theme_dir / "styles" / "colors" / f"{variation}.json"
        if var_file.exists():
            try:
                vdata = json.loads(var_file.read_text(encoding="utf-8", errors="ignore"))
                if "settings" in vdata:
                    data.setdefault("settings", {}).update(vdata["settings"])
                if "styles" in vdata:
                    data.setdefault("styles", {}).update(vdata["styles"])
            except Exception:
                pass

    settings = data.get("settings", {})
    styles = data.get("styles", {})
    css_vars: list[str] = []
    font_faces: list[str] = []

    for c in settings.get("color", {}).get("palette", []):
        slug = c.get("slug")
        val = c.get("color")
        if slug and val:
            css_vars.append(f"--wp--preset--color--{slug}: {val};")

    for s in settings.get("spacing", {}).get("spacingSizes", []):
        slug = s.get("slug")
        val = s.get("size")
        if slug and val:
            css_vars.append(f"--wp--preset--spacing--{slug}: {val};")

    for fs in settings.get("typography", {}).get("fontSizes", []):
        slug = fs.get("slug")
        val = fs.get("size")
        if slug and val:
            css_vars.append(f"--wp--preset--font-size--{slug}: {val};")

    for ff in settings.get("typography", {}).get("fontFamilies", []):
        slug = ff.get("slug")
        fam = ff.get("fontFamily")
        if slug and fam:
            css_vars.append(f"--wp--preset--font-family--{slug}: {fam};")
        for face in ff.get("fontFace", []):
            srcs = face.get("src", [])
            if isinstance(srcs, str):
                srcs = [srcs]
            urls = []
            for src in srcs:
                resolved = src.replace("file:.", f"/ws-content/themes/{theme_slug}")
                urls.append(f"url('{resolved}') format('woff2')")
            if urls:
                font_faces.append(
                    f"""@font-face {{
                        font-family: '{face.get("fontFamily", slug)}';
                        font-weight: {face.get("fontWeight", "400")};
                        font-style: {face.get("fontStyle", "normal")};
                        font-display: swap;
                        src: {', '.join(urls)};
                    }}"""
                )

    layout = settings.get("layout", {})
    content_size = layout.get("contentSize", "720px")
    wide_size = layout.get("wideSize", "1240px")
    accent = get_option("ws_custom_accent", "#b45309")
    custom_bg = str(get_option("ws_custom_background_color", "")).strip()
    custom_bg_img = str(get_option("ws_custom_background_image", "")).strip()

    bg_color = custom_bg or styles.get("color", {}).get("background", "#ffffff")
    if isinstance(bg_color, str) and bg_color.startswith("var:preset|color|"):
        bg_color = f"var(--wp--preset--color--{bg_color.split('|')[-1]})"
    text_color = styles.get("color", {}).get("text", "#111827")
    if isinstance(text_color, str) and text_color.startswith("var:preset|color|"):
        text_color = f"var(--wp--preset--color--{text_color.split('|')[-1]})"

    body_font = styles.get("typography", {}).get("fontFamily", "'DM Sans', system-ui, -apple-system, sans-serif")
    if isinstance(body_font, str) and body_font.startswith("var:preset|font-family|"):
        body_font = f"var(--wp--preset--font-family--{body_font.split('|')[-1]})"

    bg_img_rule = f"background-image: url('{esc_url(custom_bg_img)}'); background-size: cover; background-attachment: fixed;" if custom_bg_img else ""

    return "\n".join(font_faces) + f"""
    :root {{
        --wp--style--global--content-size: {content_size};
        --wp--style--global--wide-size: {wide_size};
        --ws-accent: {accent};
        --wp--preset--spacing--10: 0.5rem;
        --wp--preset--spacing--20: 0.75rem;
        --wp--preset--spacing--30: 1.25rem;
        --wp--preset--spacing--40: 1.75rem;
        --wp--preset--spacing--50: 2.5rem;
        --wp--preset--spacing--60: 3.5rem;
        --wp--preset--spacing--70: 4.5rem;
        --wp--preset--spacing--80: 6rem;
        --wp--preset--font-size--small: 0.875rem;
        --wp--preset--font-size--medium: 1.05rem;
        --wp--preset--font-size--large: 1.35rem;
        --wp--preset--font-size--x-large: 2rem;
        --wp--preset--font-size--xx-large: 2.75rem;
        {' '.join(css_vars)}
    }}
    *, *::before, *::after {{ box-sizing: border-box; }}
    body {{
        margin: 0;
        background: {bg_color};
        {bg_img_rule}
        color: {text_color};
        font-family: {body_font};
        line-height: 1.68;
        font-size: 16px;
        -webkit-font-smoothing: antialiased;
    }}
    a {{ color: inherit; text-decoration-thickness: 1px; text-underline-offset: 0.16em; }}
    a:hover {{ color: var(--ws-accent); }}
    img {{ max-width: 100%; height: auto; display: block; }}
    .wp-site-blocks {{ min-height: 100vh; display: flex; flex-direction: column; }}
    .wp-site-blocks > main, .wp-block-group {{ max-width: 100%; }}
    .wp-block-group, .wp-block-post-content {{ width: 100%; }}
    main.wp-block-group {{ flex: 1; padding: 0 24px; }}
    main.wp-block-group > *, .alignwide {{ max-width: var(--wp--style--global--wide-size); margin-left: auto; margin-right: auto; }}
    .wp-block-group > p, .wp-block-post-content > p, .wp-block-post-content > h1, .wp-block-post-content > h2,
    .wp-block-post-content > h3, .wp-block-post-content > blockquote, .wp-block-post-content > ul,
    .wp-block-post-content > ol, .ws-narrow {{
        max-width: var(--wp--style--global--content-size);
        margin-left: auto;
        margin-right: auto;
    }}
    .alignfull {{ max-width: 100%; width: 100%; }}
    .wp-block-group.is-flex, .wp-block-navigation ul {{ display: flex; flex-wrap: wrap; align-items: center; gap: 1.25rem; list-style: none; padding: 0; margin: 0; }}
    .wp-block-site-title {{ margin: 0; font-size: 1.25rem; font-weight: 700; letter-spacing: -0.02em; }}
    .wp-block-site-title a {{ text-decoration: none; }}
    .wp-block-site-tagline {{ margin: 0.25rem 0 0; opacity: 0.72; font-size: 0.92rem; }}
    .wp-block-columns {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 2rem; }}
    .wp-block-buttons {{ display: flex; flex-wrap: wrap; gap: 0.75rem; }}
    .wp-block-button__link {{ display: inline-block; padding: 0.7rem 1.3rem; border-radius: 6px; background: var(--ws-accent); color: #fff; text-decoration: none; font-weight: 600; }}
    .wp-block-post-template {{ list-style: none; padding: 0; margin: 0; display: grid; gap: 3rem; }}
    .wp-block-post-featured-image {{ margin: 0 0 1.25rem; overflow: hidden; border-radius: 6px; }}
    .wp-block-post-featured-image img {{ width: 100%; max-height: 460px; object-fit: cover; }}
    .wp-block-post-title {{ margin: 0 0 0.75rem; font-size: clamp(1.6rem, 2.6vw, 2.35rem); line-height: 1.2; letter-spacing: -0.025em; }}
    .wp-block-post-title a {{ text-decoration: none; }}
    .wp-block-post-date {{ font-size: 0.875rem; opacity: 0.7; display: block; margin-top: 0.75rem; }}
    .wp-block-quote {{ border-left: 3px solid var(--ws-accent); padding: 0.25rem 0 0.25rem 1.25rem; margin: 1.75rem auto; font-style: italic; opacity: 0.9; }}
    .has-small-font-size {{ font-size: var(--wp--preset--font-size--small); }}
    .has-medium-font-size {{ font-size: var(--wp--preset--font-size--medium); }}
    .has-large-font-size {{ font-size: var(--wp--preset--font-size--large); }}
    .has-x-large-font-size {{ font-size: var(--wp--preset--font-size--x-large); }}
    .ws-header-wrap {{ border-bottom: 1px solid rgba(15,23,42,0.08); background: rgba(255,255,255,0.92); backdrop-filter: blur(8px); }}
    .ws-header-inner {{ max-width: var(--wp--style--global--wide-size); margin: 0 auto; padding: 18px 24px; display: flex; align-items: center; justify-content: space-between; gap: 24px; flex-wrap: wrap; }}
    .ws-custom-header-banner {{ max-width: var(--wp--style--global--wide-size); margin: 1.25rem auto 0; padding: 0 24px; }}
    .ws-custom-header-banner img {{ width: 100%; max-height: 260px; object-fit: cover; border-radius: 8px; }}
    .ws-footer-wrap {{ border-top: 1px solid rgba(15,23,42,0.08); margin-top: 4rem; padding: 3rem 24px; }}
    .ws-comments {{ max-width: var(--wp--style--global--content-size); margin: 3rem auto 0; padding-top: 2rem; border-top: 1px solid rgba(15,23,42,0.1); }}
    .ws-comment-item {{ padding: 1rem 0; border-bottom: 1px solid rgba(15,23,42,0.06); }}
    .ws-comment-form input, .ws-comment-form textarea {{ width: 100%; padding: 10px 12px; border: 1px solid rgba(15,23,42,0.18); border-radius: 6px; margin-bottom: 12px; font: inherit; }}
    .ws-comment-form button {{ background: #111827; color: #fff; border: none; padding: 10px 20px; border-radius: 6px; font-weight: 600; cursor: pointer; }}
    .ws-pagination {{ max-width: var(--wp--style--global--wide-size); margin: 2.5rem auto; display: flex; justify-content: space-between; align-items: center; gap: 12px; }}
    .ws-pagination a {{ padding: 8px 14px; border: 1px solid rgba(15,23,42,0.14); border-radius: 6px; text-decoration: none; font-size: 0.9rem; }}
    .ws-admin-bar {{ background: #0f172a; color: #e2e8f0; font-family: 'Plus Jakarta Sans', system-ui, sans-serif; font-size: 13px; padding: 0 18px; height: 36px; display: flex; align-items: center; justify-content: space-between; position: sticky; top: 0; z-index: 9999; }}
    .ws-admin-bar a {{ color: #e2e8f0; text-decoration: none; padding: 4px 10px; border-radius: 4px; }}
    .ws-admin-bar a:hover {{ background: rgba(255,255,255,0.12); color: #fff; }}
    .ws-plugin-badge {{ display: inline-flex; align-items: center; gap: 6px; padding: 4px 10px; border: 1px solid rgba(15,23,42,0.16); border-radius: 4px; font-size: 0.82rem; font-weight: 600; }}
    """


def _render_navigation_html() -> str:
    items = get_option("ws_nav_menu", [])
    if not isinstance(items, list) or not items:
        items = [{"label": "Home", "url": "/"}, {"label": "About", "url": "/about/"}]
    links = "".join(
        f'<li class="wp-block-navigation-item"><a class="wp-block-navigation-item__content" href="{esc_url(it.get("url", "/"))}">{esc_html(it.get("label", ""))}</a></li>'
        for it in items
    )
    return f'<nav class="wp-block-navigation" aria-label="Main navigation"><ul class="wp-block-navigation__container">{links}</ul></nav>'


def _render_comments_html(post: dict[str, Any]) -> str:
    comments = get_comments_for_post(post["ID"], approved_only=True)
    by_parent: dict[int, list[dict[str, Any]]] = {}
    for c in comments:
        by_parent.setdefault(int(c.get("comment_parent") or 0), []).append(c)

    def _render_thread(parent_id: int, depth: int = 0) -> str:
        html_out = ""
        for c in by_parent.get(parent_id, []):
            margin = min(depth * 24, 72)
            html_out += f"""
            <div class="ws-comment-item" style="margin-left:{margin}px;">
              <div style="font-weight:600;font-size:0.95rem;">{esc_html(c['comment_author'])} <span style="font-weight:400;opacity:0.6;font-size:0.82rem;">· {esc_html(format_date(c['comment_date']))}</span></div>
              <p style="margin:0.4rem 0 0;">{esc_html(c['comment_content'])}</p>
            </div>
            {_render_thread(c["comment_ID"], depth + 1)}
            """
        return html_out

    items_html = _render_thread(0)
    if not items_html:
        items_html = '<p style="opacity:0.65;font-size:0.95rem;">No comments yet. Start the conversation below.</p>'

    return f"""
    <section class="ws-comments" id="comments">
      <h3 style="margin-top:0;">Comments ({len(comments)})</h3>
      {items_html}
      <form class="ws-comment-form" method="post" action="/ws-comments-post" style="margin-top:1.75rem;">
        <input type="hidden" name="comment_post_ID" value="{post['ID']}" />
        <input type="hidden" name="redirect_to" value="{esc_attr(post['permalink'])}" />
        <h4 style="margin:0 0 0.75rem;">Leave a Reply</h4>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;">
          <input type="text" name="author" placeholder="Your name *" required />
          <input type="email" name="email" placeholder="Email address *" required />
        </div>
        <textarea name="comment" rows="4" placeholder="Write your comment..." required></textarea>
        <button type="submit">Post Comment</button>
      </form>
    </section>
    """


def _render_block_template(
    raw_html: str,
    theme_dir: Path,
    theme_slug: str,
    site_ctx: dict[str, Any],
    query: WS_Query,
    single_post: Optional[dict[str, Any]] = None,
    depth: int = 0,
) -> str:
    if depth > 6 or not raw_html:
        return raw_html

    # 1. Resolve <!-- wp:template-part {"slug":"..."} /-->
    def _tpl_part(m: re.Match) -> str:
        attrs = json.loads(m.group(1)) if m.group(1) else {}
        slug = attrs.get("slug", "")
        part_file = theme_dir / "parts" / f"{slug}.html"
        if part_file.exists():
            part_raw = part_file.read_text(encoding="utf-8", errors="ignore")
            inner = _render_block_template(part_raw, theme_dir, theme_slug, site_ctx, query, single_post, depth + 1)
            if slug == "header":
                hdr_img = str(get_option("ws_custom_header_image", "")).strip()
                banner = f'<div class="ws-custom-header-banner"><img src="{esc_url(hdr_img)}" alt="Header" /></div>' if hdr_img else ""
                return f'<header class="ws-header-wrap">{inner}</header>{banner}'
            if slug == "footer":
                return f'<footer class="ws-footer-wrap">{inner}</footer>'
            return inner
        return ""

    out = re.sub(r"<!--\s*wp:template-part\s+(\{.*?\})\s*/-->", _tpl_part, raw_html, flags=re.DOTALL)

    # 2. Resolve <!-- wp:pattern {"slug":"..."} /-->
    def _pattern(m: re.Match) -> str:
        attrs = json.loads(m.group(1)) if m.group(1) else {}
        slug = attrs.get("slug", "")
        short_slug = slug.split("/")[-1] if "/" in slug else slug
        pat_php = theme_dir / "patterns" / f"{short_slug}.php"
        pat_html = theme_dir / "patterns" / f"{short_slug}.html"
        if pat_php.exists():
            raw_pat = evaluate_wp_pattern_php(pat_php.read_text(encoding="utf-8", errors="ignore"), theme_slug, site_ctx)
            return _render_block_template(raw_pat, theme_dir, theme_slug, site_ctx, query, single_post, depth + 1)
        if pat_html.exists():
            raw_pat = pat_html.read_text(encoding="utf-8", errors="ignore")
            return _render_block_template(raw_pat, theme_dir, theme_slug, site_ctx, query, single_post, depth + 1)
        return ""

    out = re.sub(r"<!--\s*wp:pattern\s+(\{.*?\})\s*/-->", _pattern, out, flags=re.DOTALL)

    # 3. Resolve <!-- wp:post-template ... --> ... <!-- /wp:post-template -->
    def _post_template(m: re.Match) -> str:
        inner_tpl = m.group(1)
        if not query.posts:
            return ""
        items = []
        for post in query.posts:
            rendered_item = _render_single_post_tokens(inner_tpl, post, site_ctx, preview_mode=True)
            items.append(f'<li class="wp-block-post">{rendered_item}</li>')
        return f'<ul class="wp-block-post-template">{"".join(items)}</ul>'

    out = re.sub(
        r"<!--\s*wp:post-template(?:\s+\{.*?\})?\s*-->(.*?)<!--\s*/wp:post-template\s*-->",
        _post_template,
        out,
        flags=re.DOTALL,
    )

    # 4. Resolve <!-- wp:query-no-results --> ... <!-- /wp:query-no-results -->
    def _no_results(m: re.Match) -> str:
        return m.group(1) if not query.posts else ""

    out = re.sub(
        r"<!--\s*wp:query-no-results\s*-->(.*?)<!--\s*/wp:query-no-results\s*-->",
        _no_results,
        out,
        flags=re.DOTALL,
    )

    # 5. Resolve <!-- wp:query-pagination ... --> ... <!-- /wp:query-pagination -->
    def _pagination(_m: re.Match) -> str:
        if query.max_num_pages <= 1:
            return ""
        prev_link = f'<a href="?paged={query.current_page - 1}">← Previous</a>' if query.current_page > 1 else "<span></span>"
        next_link = f'<a href="?paged={query.current_page + 1}">Next →</a>' if query.current_page < query.max_num_pages else "<span></span>"
        return f'<div class="ws-pagination">{prev_link}<span style="opacity:0.7;font-size:0.9rem;">Page {query.current_page} of {query.max_num_pages}</span>{next_link}</div>'

    out = re.sub(
        r"<!--\s*wp:query-pagination(?:\s+\{.*?\})?\s*-->.*?<!--\s*/wp:query-pagination\s*-->",
        _pagination,
        out,
        flags=re.DOTALL,
    )

    # 6. Resolve single post/page tokens if present outside post-template
    if single_post:
        out = _render_single_post_tokens(out, single_post, site_ctx, preview_mode=False)

    # 7. Dynamic Widget Blocks (latest-posts, categories, tag-cloud, public-html-projects)
    out = re.sub(
        r"<!--\s*wp:latest-posts(?:\s+\{.*?\})?\s*/-->",
        lambda _m: '<ul class="wp-block-latest-posts">' + "".join(
            f'<li><a href="{esc_url(po["permalink"])}">{esc_html(po["post_title"])}</a></li>'
            for po in WS_Query(post_type="post", posts_per_page=5).posts
        ) + "</ul>",
        out,
    )
    out = re.sub(
        r"<!--\s*wp:public-html-projects(?:\s+\{.*?\})?\s*/-->",
        lambda _m: _render_public_html_showcase_html(),
        out,
    )
    out = re.sub(
        r"<!--\s*wp:categories(?:\s+\{.*?\})?\s*/-->",
        lambda _m: '<ul class="wp-block-categories">' + "".join(
            f'<li><a href="/category/{esc_url(c["slug"])}/">{esc_html(c["name"])}</a> ({c["count"]})</li>'
            for c in get_terms("category")
        ) + "</ul>",
        out,
    )
    out = re.sub(
        r"<!--\s*wp:tag-cloud(?:\s+\{.*?\})?\s*/-->",
        lambda _m: '<div class="wp-block-tag-cloud" style="display:flex;gap:8px;flex-wrap:wrap;">' + "".join(
            f'<a href="/tag/{esc_url(t["slug"])}/">{esc_html(t["name"])}</a>'
            for t in get_terms("post_tag")
        ) + "</div>",
        out,
    )

    # 8. Resolve site-level blocks
    site_title = esc_html(site_ctx.get("site_title", "Workshop"))
    tagline = esc_html(site_ctx.get("tagline", ""))
    logo_url = site_ctx.get("logo_url", "")

    out = re.sub(
        r"<!--\s*wp:site-title(?:\s+\{.*?\})?\s*/-->",
        f'<p class="wp-block-site-title"><a href="/">{site_title}</a></p>',
        out,
    )
    out = re.sub(
        r"<!--\s*wp:site-tagline(?:\s+\{.*?\})?\s*/-->",
        f'<p class="wp-block-site-tagline">{tagline}</p>',
        out,
    )
    out = re.sub(
        r"<!--\s*wp:site-logo(?:\s+\{.*?\})?\s*/-->",
        f'<a href="/" class="ws-site-logo"><img src="{esc_url(logo_url)}" alt="{site_title}" style="height:40px;width:40px;object-fit:contain;border-radius:6px;" /></a>' if logo_url else "",
        out,
    )
    out = re.sub(
        r"<!--\s*wp:navigation(?:\s+\{.*?\})?\s*(?:/-->|-->.*?<!--\s*/wp:navigation\s*-->)",
        lambda _m: _render_navigation_html(),
        out,
        flags=re.DOTALL,
    )
    out = re.sub(
        r"<!--\s*wp:search(?:\s+\{.*?\})?\s*/-->",
        '<form role="search" method="get" action="/" style="display:flex;gap:8px;max-width:440px;margin:1rem 0;"><input type="search" name="s" placeholder="Search Workshop…" style="flex:1;padding:10px 12px;border:1px solid #cbd5e1;border-radius:6px;" /><button type="submit" style="padding:10px 18px;background:#0f172a;color:#fff;border:none;border-radius:6px;cursor:pointer;">Search</button></form>',
        out,
    )

    return out


def _render_single_post_tokens(html_chunk: str, post: dict[str, Any], site_ctx: dict[str, Any], preview_mode: bool = False) -> str:
    title = esc_html(apply_filters("the_title", post["post_title"]))
    permalink = esc_url(post["permalink"])
    img = post.get("featured_image", "")
    raw_content = post.get("post_content", "")
    rendered_content = do_shortcode(str(apply_filters("the_content", raw_content)))
    excerpt = esc_html(post.get("excerpt_rendered", ""))
    date_str = esc_html(format_date(post.get("post_date", "")))
    author_name = esc_html(post.get("author_name", "Workshop Admin"))

    out = html_chunk
    def _title_repl(m: re.Match) -> str:
        attrs = json.loads(m.group(1)) if m.group(1) else {}
        lvl = int(attrs.get("level", 2 if preview_mode else 1))
        is_link = attrs.get("isLink", preview_mode)
        inner = f'<a href="{permalink}">{title}</a>' if is_link else title
        return f'<h{lvl} class="wp-block-post-title">{inner}</h{lvl}>'

    out = re.sub(r"<!--\s*wp:post-title(?:\s+(\{.*?\}))?\s*/-->", _title_repl, out)

    def _img_repl(m: re.Match) -> str:
        if not img:
            return ""
        attrs = json.loads(m.group(1)) if m.group(1) else {}
        is_link = attrs.get("isLink", preview_mode)
        tag = f'<img src="{esc_url(img)}" alt="{esc_attr(post["post_title"])}" />'
        inner = f'<a href="{permalink}">{tag}</a>' if is_link else tag
        return f'<figure class="wp-block-post-featured-image">{inner}</figure>'

    out = re.sub(r"<!--\s*wp:post-featured-image(?:\s+(\{.*?\}))?\s*/-->", _img_repl, out)

    out = re.sub(
        r"<!--\s*wp:post-content(?:\s+\{.*?\})?\s*/-->",
        lambda _m: f'<div class="wp-block-post-content">{f"<p>{excerpt}</p><p><a href={permalink}>Continue reading →</a></p>" if preview_mode and len(raw_content) > 650 else rendered_content}</div>',
        out,
    )
    out = re.sub(
        r"<!--\s*wp:post-excerpt(?:\s+\{.*?\})?\s*/-->",
        f'<div class="wp-block-post-excerpt"><p>{excerpt}</p></div>',
        out,
    )
    out = re.sub(
        r"<!--\s*wp:post-date(?:\s+\{.*?\})?\s*/-->",
        f'<time class="wp-block-post-date">{date_str}</time>',
        out,
    )
    out = re.sub(
        r"<!--\s*wp:post-author-name(?:\s+\{.*?\})?\s*/-->",
        f'<span class="wp-block-post-author-name">{author_name}</span>',
        out,
    )

    def _terms_repl(m: re.Match) -> str:
        attrs = json.loads(m.group(1)) if m.group(1) else {}
        tax = attrs.get("term", "category")
        terms = post.get("tags", []) if tax == "post_tag" else post.get("categories", [])
        if not terms:
            return ""
        links = " · ".join(
            f'<a href="/{"tag" if tax == "post_tag" else "category"}/{esc_url(t["slug"])}/">{esc_html(t["name"])}</a>'
            for t in terms
        )
        return f'<div class="wp-block-post-terms" style="font-size:0.875rem;opacity:0.75;">{links}</div>'

    out = re.sub(r"<!--\s*wp:post-terms(?:\s+(\{.*?\}))?\s*/-->", _terms_repl, out)
    out = re.sub(
        r"<!--\s*wp:comments(?:\s+\{.*?\})?\s*(?:/-->|-->.*?<!--\s*/wp:comments\s*-->)",
        lambda _m: _render_comments_html(post) if not preview_mode and post.get("comment_status", "open") == "open" else "",
        out,
        flags=re.DOTALL,
    )
    return out


def render_frontend_page(
    view_type: str,
    query: WS_Query,
    current_user: Optional[dict[str, Any]] = None,
    single_post: Optional[dict[str, Any]] = None,
    archive_title: str = "",
) -> str:
    """Render any public frontend view using the active Theme (Native, Block Theme, or Classic PHP Theme)."""
    theme_slug = get_option("stylesheet", ws_config.WS_DEFAULT_THEME)
    theme_dir = _themes_root() / theme_slug
    if not theme_dir.exists():
        theme_slug = ws_config.WS_DEFAULT_THEME
        theme_dir = _themes_root() / theme_slug

    site_title = str(get_option("blogname", "Workshop"))
    tagline = str(get_option("blogdescription", ""))
    logo_url = str(get_option("ws_site_logo", "/ws-content/uploads/workshop-logo.jpg"))

    page_title = site_title
    if single_post:
        page_title = f"{single_post['post_title']} — {site_title}"
    elif archive_title:
        page_title = f"{archive_title} — {site_title}"

    site_ctx = {
        "site_title": site_title,
        "tagline": tagline,
        "logo_url": logo_url,
        "page_title": page_title,
        "archive_title": archive_title,
    }

    do_action("ws_enqueue_scripts")

    admin_bar = ""
    if current_user:
        edit_link = f'<a href="/ws-admin/post?post={single_post["ID"]}">Edit {single_post["post_type"].title()}</a>' if single_post else ""
        admin_bar = f"""
        <div class="ws-admin-bar">
          <div style="display:flex;align-items:center;gap:8px;">
            <a href="/ws-admin/" style="font-weight:700;">Workshop</a>
            <a href="/ws-admin/">Dashboard</a>
            <a href="/ws-admin/post-new">+ New Post</a>
            {edit_link}
            <a href="/ws-admin/site-editor">Edit Site</a>
            <a href="/ws-admin/themes">Themes</a>
          </div>
          <div style="display:flex;align-items:center;gap:8px;">
            <span style="opacity:0.75;">{esc_html(current_user.get('display_name', 'Admin'))}</span>
            <a href="/ws-login?action=logout">Log Out</a>
          </div>
        </div>
        """

    # Classic PHP Theme path
    if not (theme_dir / "templates").is_dir() and (theme_dir / "index.php").exists():
        tpl_map = {"single": "single.php", "page": "page.php", "archive": "archive.php", "search": "search.php", "404": "404.php"}
        rendered = render_classic_php_theme(
            theme_dir,
            theme_slug,
            tpl_map.get(view_type, "index.php"),
            query.posts,
            site_ctx,
            single_post=single_post,
        )
        if admin_bar and "<body" in rendered:
            rendered = re.sub(r"(<body[^>]*>)", rf"\1\n{admin_bar}", rendered, count=1)
        return rendered

    # Block Theme (FSE) or Workshop Studio path
    tpl_candidates = {
        "home": ["home.html", "index.html"],
        "single": ["single.html", "index.html"],
        "page": ["page.html", "single.html", "index.html"],
        "archive": ["archive.html", "home.html", "index.html"],
        "search": ["search.html", "archive.html", "index.html"],
        "404": ["404.html", "index.html"],
    }.get(view_type, ["index.html"])

    tpl_path = next((theme_dir / "templates" / c for c in tpl_candidates if (theme_dir / "templates" / c).exists()), None)
    body_html = ""
    if tpl_path:
        raw_tpl = tpl_path.read_text(encoding="utf-8", errors="ignore")
        body_html = _render_block_template(raw_tpl, theme_dir, theme_slug, site_ctx, query, single_post)
        if archive_title and view_type in ("archive", "search"):
            body_html = body_html.replace(
                "<main",
                f'<div style="max-width:var(--wp--style--global--wide-size);margin:2rem auto 0;padding:0 24px;"><h1 style="margin:0;font-size:2rem;">{esc_html(archive_title)}</h1></div><main',
                1,
            )
    else:
        body_html = f"<main class='wp-block-group'><h1>{esc_html(site_title)}</h1><p>No template found in theme {esc_html(theme_slug)}.</p></main>"

    theme_css = _compile_theme_json_css(theme_dir, theme_slug)
    style_link = f'<link rel="stylesheet" href="/ws-content/themes/{esc_attr(theme_slug)}/style.css" />' if (theme_dir / "style.css").exists() else ""
    extra_head = "\n".join(str(x) for x in do_action("ws_head")) + "\n" + render_enqueued_head_assets()
    extra_footer = "\n".join(str(x) for x in do_action("ws_footer")) + "\n" + render_enqueued_footer_assets()

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{esc_html(page_title)}</title>
  <meta name="description" content="{esc_attr(tagline)}" />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=DM+Sans:ital,opsz,wght@0,9..40,400..700;1,9..40,400..600&family=JetBrains+Mono:wght@400;500&family=Plus+Jakarta+Sans:wght@500;600;700;800&display=swap" rel="stylesheet" />
  <style>{theme_css}</style>
  {style_link}
  {extra_head}
</head>
<body class="workshop-site theme-{esc_attr(theme_slug)}">
  {admin_bar}
  <div class="wp-site-blocks">
    {body_html}
  </div>
  {extra_footer}
  <script>
    (function() {{
      var sid = {repr(current_user.get("_session_id", "") if current_user else "")};
      if (sid) {{ try {{ sessionStorage.setItem("ws_sid", sid); }} catch (e) {{}} }}
      else {{ try {{ sid = sessionStorage.getItem("ws_sid") || ""; }} catch (e) {{}} }}
      if (!sid) return;
      document.querySelectorAll('a[href^="/ws-admin"], a[href^="/wp-admin"]').forEach(function(a) {{
        var href = a.getAttribute('href');
        if (!href || href.indexOf('ws_sid=') !== -1) return;
        a.setAttribute('href', href + (href.indexOf('?') === -1 ? '?' : '&') + 'ws_sid=' + encodeURIComponent(sid));
      }});
    }})();
  </script>
</body>
</html>"""
