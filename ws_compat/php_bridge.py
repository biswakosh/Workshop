"""
WordPress PHP Template & Plugin Bridge (`ws_compat/php_bridge.py`).
Safely parses WP headers, evaluates pattern & classic PHP template tags,
renders sidebars/comments/loops, and bridges WordPress PHP plugins to Workshop hooks.
"""

import re
from datetime import datetime
from pathlib import Path
from typing import Any

from ws_includes.db import get_option
from ws_includes.formatting import esc_attr, esc_html, esc_url, format_date
from ws_includes.hooks import (
    add_action,
    add_filter,
    add_menu_page,
    add_shortcode,
    apply_filters,
    do_action,
    do_shortcode,
    register_post_type,
    register_taxonomy,
    render_enqueued_footer_assets,
    render_enqueued_head_assets,
    ws_enqueue_script,
    ws_enqueue_style,
)
from ws_includes.query import WS_Query, get_comments_for_post, get_terms


def parse_wp_header(text: str, fields: tuple[str, ...]) -> dict[str, str]:
    """Parse WordPress docblock/CSS header metadata (Theme Name, Plugin Name, Version, Author, etc.)."""
    head = text[:8192]
    result: dict[str, str] = {}
    for field in fields:
        m = re.search(rf"^\s*\*?\s*{re.escape(field)}\s*:\s*(.+)$", head, re.IGNORECASE | re.MULTILINE)
        if m:
            val = m.group(1).strip().rstrip("*/").strip()
            result[field] = val
    return result


def parse_theme_headers(style_css_path: Path) -> dict[str, str]:
    if not style_css_path.exists():
        return {}
    text = style_css_path.read_text(encoding="utf-8", errors="ignore")
    fields = (
        "Theme Name",
        "Theme URI",
        "Author",
        "Author URI",
        "Description",
        "Version",
        "Requires at least",
        "Requires PHP",
        "License",
        "Text Domain",
        "Tags",
    )
    meta = parse_wp_header(text, fields)
    return {
        "name": meta.get("Theme Name", style_css_path.parent.name),
        "theme_uri": meta.get("Theme URI", ""),
        "author": meta.get("Author", "Community Author"),
        "author_uri": meta.get("Author URI", ""),
        "description": meta.get("Description", "WordPress-compatible theme running on Workshop CMS."),
        "version": meta.get("Version", "1.0.0"),
        "requires_wp": meta.get("Requires at least", "6.0"),
        "license": meta.get("License", "GPLv2 or later"),
        "text_domain": meta.get("Text Domain", style_css_path.parent.name),
        "tags": meta.get("Tags", ""),
    }


def parse_plugin_headers(plugin_file: Path) -> dict[str, str]:
    if not plugin_file.exists():
        return {}
    text = plugin_file.read_text(encoding="utf-8", errors="ignore")
    fields = (
        "Plugin Name",
        "Plugin URI",
        "Description",
        "Version",
        "Author",
        "Author URI",
        "License",
        "Text Domain",
    )
    meta = parse_wp_header(text, fields)
    return {
        "name": meta.get("Plugin Name", ""),
        "plugin_uri": meta.get("Plugin URI", ""),
        "description": meta.get("Description", ""),
        "version": meta.get("Version", "1.0"),
        "author": meta.get("Author", "Unknown"),
        "author_uri": meta.get("Author URI", ""),
        "license": meta.get("License", "GPLv2 or later"),
        "text_domain": meta.get("Text Domain", ""),
    }


def _extract_string_arg(expr: str) -> str:
    m = re.match(r"""^\s*(?:['"])(.*?)(?:['"])""", expr.strip(), re.DOTALL)
    return m.group(1) if m else expr.strip()


def render_widgets_html() -> str:
    """Render sidebar widgets configured in Appearance -> Widgets."""
    cfg = get_option("ws_widgets", {"show_search": True, "show_recent_posts": True, "show_categories": True, "custom_html": ""})
    if not isinstance(cfg, dict):
        cfg = {}
    blocks = []
    if cfg.get("show_search", True):
        blocks.append(
            '<section class="widget widget_search"><h3 class="widget-title">Search</h3>'
            '<form role="search" method="get" action="/" style="display:flex;gap:6px;">'
            '<input type="search" name="s" placeholder="Search…" style="flex:1;padding:8px 10px;border:1px solid #cbd5e1;border-radius:6px;" />'
            '<button type="submit" style="padding:8px 12px;border:none;border-radius:6px;background:#0f172a;color:#fff;cursor:pointer;">Go</button>'
            '</form></section>'
        )
    if cfg.get("show_recent_posts", True):
        recent = WS_Query(post_type="post", posts_per_page=5).posts
        lis = "".join(f'<li><a href="{esc_url(po["permalink"])}">{esc_html(po["post_title"])}</a></li>' for po in recent)
        blocks.append(f'<section class="widget widget_recent_entries"><h3 class="widget-title">Recent Posts</h3><ul>{lis}</ul></section>')
    if cfg.get("show_categories", True):
        cats = get_terms("category")
        lis = "".join(f'<li><a href="/category/{esc_url(c["slug"])}/">{esc_html(c["name"])}</a> ({c["count"]})</li>' for c in cats)
        blocks.append(f'<section class="widget widget_categories"><h3 class="widget-title">Categories</h3><ul>{lis}</ul></section>')
    if cfg.get("custom_html"):
        blocks.append(f'<section class="widget widget_custom_html">{cfg["custom_html"]}</section>')
    return "\n".join(blocks)


def _render_classic_comments(post: dict[str, Any]) -> str:
    comments = get_comments_for_post(post["ID"], approved_only=True)
    items = "".join(
        f'<div class="ws-comment-item" style="padding:12px 0;border-bottom:1px solid rgba(15,23,42,0.08);">'
        f'<strong>{esc_html(c["comment_author"])}</strong> '
        f'<span style="opacity:0.65;font-size:0.85em;">· {esc_html(format_date(c["comment_date"]))}</span>'
        f'<p style="margin:6px 0 0;">{esc_html(c["comment_content"])}</p></div>'
        for c in comments
    )
    if not items:
        items = "<p>No comments yet.</p>"
    return f"""
    <section id="comments" class="comments-area" style="margin-top:2.5rem;padding-top:1.5rem;border-top:1px solid rgba(15,23,42,0.12);">
      <h3>Comments ({len(comments)})</h3>
      {items}
      <form method="post" action="/ws-comments-post" style="margin-top:1.5rem;display:grid;gap:10px;max-width:560px;">
        <input type="hidden" name="comment_post_ID" value="{post['ID']}" />
        <input type="hidden" name="redirect_to" value="{esc_attr(post['permalink'])}" />
        <h4>Leave a Reply</h4>
        <input type="text" name="author" placeholder="Your name *" required style="padding:9px 11px;border:1px solid #cbd5e1;border-radius:6px;" />
        <input type="email" name="email" placeholder="Email address *" required style="padding:9px 11px;border:1px solid #cbd5e1;border-radius:6px;" />
        <textarea name="comment" rows="4" placeholder="Write your comment..." required style="padding:9px 11px;border:1px solid #cbd5e1;border-radius:6px;"></textarea>
        <button type="submit" style="width:fit-content;padding:9px 18px;border:none;border-radius:6px;background:#0f172a;color:#fff;font-weight:600;cursor:pointer;">Post Comment</button>
      </form>
    </section>
    """


def evaluate_wp_pattern_php(raw_php: str, theme_slug: str, site_ctx: dict[str, Any]) -> str:
    """
    Evaluate WordPress `patterns/*.php` files into clean Gutenberg block HTML.
    Resolves `esc_html_e`, `esc_html__`, `esc_html_x`, `esc_url`, `printf`, `get_template_directory_uri`, `get_theme_file_uri`, etc.
    """
    theme_url = f"/ws-content/themes/{theme_slug}"

    def _eval_php_block(match: re.Match) -> str:
        code = match.group(1).strip()
        if not code or code.startswith("/**") or code.startswith("/*"):
            if "?>" not in code and "echo" not in code and "printf" not in code and "esc_" not in code:
                return ""

        code_clean = re.sub(r"/\*.*?\*/", "", code, flags=re.DOTALL).strip()
        if not code_clean:
            return ""

        if "get_template_directory_uri" in code_clean or "get_stylesheet_directory_uri" in code_clean or "get_theme_file_uri" in code_clean:
            m_arg = re.search(r"get_theme_file_uri\s*\(\s*['\"]([^'\"]+)['\"]\s*\)", code_clean)
            if m_arg:
                rel = m_arg.group(1).lstrip("/")
                return f"{theme_url}/{rel}"
            return theme_url

        if "printf" in code_clean and "esc_html__" in code_clean:
            fmt_m = re.search(r"esc_html__\s*\(\s*['\"]([^'\"]+)['\"]", code_clean)
            if fmt_m:
                template = fmt_m.group(1)
                if "WordPress" in code_clean:
                    brand_link = '<a href="/" rel="nofollow">Workshop</a>'
                    return template.replace("%s", brand_link)
                return template.replace("%s", "Workshop")

        m_e = re.search(r"(?:echo\s+)?(?:esc_html_e|esc_attr_e|_e)\s*\(\s*(['\"])(.*?)\1", code_clean, re.DOTALL)
        if m_e:
            text = m_e.group(2).replace("WordPress", "Workshop")
            return esc_html(text)

        m_x = re.search(r"(?:echo\s+)?(?:esc_html_x|esc_html__|esc_attr__|__)\s*\(\s*(['\"])(.*?)\1", code_clean, re.DOTALL)
        if m_x:
            return esc_html(m_x.group(2).replace("WordPress", "Workshop"))

        m_url = re.search(r"(?:echo\s+)?esc_url\s*\((.+)\)", code_clean, re.DOTALL)
        if m_url:
            inner = m_url.group(1)
            if "home_url" in inner:
                return "/"
            if "get_template_directory_uri" in inner or "get_theme_file_uri" in inner:
                return theme_url
            return esc_url(_extract_string_arg(inner))

        if "date(" in code_clean:
            return str(datetime.now().year)

        m_bi = re.search(r"bloginfo\s*\(\s*['\"]([^'\"]+)['\"]\s*\)", code_clean)
        if m_bi:
            key = m_bi.group(1)
            if key == "name":
                return esc_html(site_ctx.get("site_title", "Workshop"))
            if key == "description":
                return esc_html(site_ctx.get("tagline", ""))
            return "/"

        return ""

    rendered = re.sub(r"<\?(?:php|=)?(.*?)\?>", _eval_php_block, raw_php, flags=re.DOTALL)
    return rendered.strip()


def render_classic_php_theme(
    theme_dir: Path,
    theme_slug: str,
    template_name: str,
    posts: list[dict[str, Any]],
    site_ctx: dict[str, Any],
    single_post: dict[str, Any] | None = None,
) -> str:
    """
    Execute/transpile a Classic WordPress PHP theme (`header.php`, `index.php`, `single.php`, `page.php`, `sidebar.php`, `footer.php`).
    """
    theme_url = f"/ws-content/themes/{theme_slug}"
    candidates = [template_name, "index.php"]
    tpl_file = next((theme_dir / c for c in candidates if (theme_dir / c).exists()), None)
    if not tpl_file:
        return ""

    def _expand_includes(content: str, depth: int = 0) -> str:
        if depth > 4:
            return content

        def _inc(m: re.Match) -> str:
            fn = m.group(1)
            arg = m.group(2).strip().strip("'\"") if m.group(2) else ""
            if fn == "get_header":
                target = theme_dir / (f"header-{arg}.php" if arg else "header.php")
            elif fn == "get_footer":
                target = theme_dir / (f"footer-{arg}.php" if arg else "footer.php")
            elif fn == "get_sidebar":
                target = theme_dir / (f"sidebar-{arg}.php" if arg else "sidebar.php")
            elif fn == "get_template_part":
                parts = [x.strip().strip("'\"") for x in m.group(2).split(",") if x.strip()]
                rel = "-".join(parts) + ".php" if parts else ""
                target = theme_dir / rel
            else:
                return ""
            if target.exists():
                return _expand_includes(target.read_text(encoding="utf-8", errors="ignore"), depth + 1)
            return ""

        return re.sub(
            r"<\?php\s*(get_header|get_footer|get_sidebar|get_template_part)\s*\(\s*([^)]*)\s*\)\s*;?\s*\?>",
            _inc,
            content,
            flags=re.IGNORECASE,
        )

    raw_tpl = _expand_includes(tpl_file.read_text(encoding="utf-8", errors="ignore"))

    loop_pattern = re.compile(
        r"<\?php\s*while\s*\(\s*have_posts\s*\(\s*\)\s*\)\s*:\s*the_post\s*\(\s*\)\s*;?\s*\?>(.*?)<\?php\s*endwhile\s*;?\s*\?>",
        re.DOTALL | re.IGNORECASE,
    )

    def _eval_post_tags(chunk: str, post: dict[str, Any] | None) -> str:
        p = post or (posts[0] if posts else {})

        def _repl(m: re.Match) -> str:
            code = m.group(1).strip()
            if "the_classic_docs_portal" in code or "wp_classic_docs_portal" in code:
                from ws_compat.theme_engine import render_classic_docs_portal
                return render_classic_docs_portal(theme_slug, site_ctx)
            if "the_framework_landing" in code or "wp_framework_landing" in code:
                from ws_compat.theme_engine import render_framework_landing_showcase
                return render_framework_landing_showcase(theme_slug, site_ctx)
            if "the_public_html_projects" in code or "wp_public_html_projects" in code:
                from ws_compat.theme_engine import _render_public_html_showcase_html
                return _render_public_html_showcase_html()
            if "wp_head" in code or "ws_head" in code:
                head_extra = "\n".join(str(x) for x in do_action("ws_head"))
                enq_head = render_enqueued_head_assets()
                css_file = theme_dir / "style.css"
                ver_q = ""
                if css_file.exists():
                    st = css_file.stat()
                    ver_q = f"?ver={int(st.st_mtime)}_{st.st_size}"
                fonts_link = (
                    '<link rel="icon" type="image/png" href="/ws-admin/images/workshop-logo.png" />\n'
                    '<link rel="preconnect" href="https://fonts.googleapis.com" />\n'
                    '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />\n'
                    '<link href="https://fonts.googleapis.com/css2?family=Inter:opsz,wght@14..32,400..700&family=JetBrains+Mono:wght@400;500;600&family=Plus+Jakarta+Sans:wght@600;700;800&display=swap" rel="stylesheet" />'
                )
                return f'{fonts_link}\n<link rel="stylesheet" href="{theme_url}/style.css{ver_q}" />\n{enq_head}\n{head_extra}'
            if "wp_footer" in code or "ws_footer" in code:
                foot_extra = "\n".join(str(x) for x in do_action("ws_footer"))
                enq_foot = render_enqueued_footer_assets()
                return f"{enq_foot}\n{foot_extra}"
            if "language_attributes" in code:
                return 'lang="en"'
            if "body_class" in code:
                return 'class="workshop-site wp-classic-theme"'
            if "post_class" in code:
                m_pc = re.search(r"post_class\s*\(\s*['\"]([^'\"]+)['\"]", code)
                extra_cls = f" {esc_attr(m_pc.group(1))}" if m_pc else ""
                return f'class="post-{p.get("ID", 0)} post type-{p.get("post_type", "post")}{extra_cls}"'
            if "get_stylesheet_uri" in code:
                return f"{theme_url}/style.css"
            if "get_template_directory_uri" in code or "get_stylesheet_directory_uri" in code:
                return theme_url
            if "the_title" in code:
                return esc_html(apply_filters("the_title", p.get("post_title", "")))
            if "the_content" in code:
                return do_shortcode(str(apply_filters("the_content", p.get("post_content", ""))))
            if "the_excerpt" in code:
                return f"<p>{esc_html(p.get('excerpt_rendered', ''))}</p>"
            if "the_permalink" in code:
                return esc_url(p.get("permalink", "/"))
            if "the_ID" in code:
                return str(p.get("ID", 0))
            if "the_date" in code or "get_the_date" in code:
                return esc_html(format_date(p.get("post_date", "")))
            if "the_author" in code:
                return esc_html(p.get("author_name", "Workshop Admin"))
            if "the_category" in code:
                cats = p.get("categories", [])
                return ", ".join(f'<a href="/category/{esc_url(c["slug"])}/">{esc_html(c["name"])}</a>' for c in cats)
            if "the_tags" in code:
                tags = p.get("tags", [])
                return ", ".join(f'<a href="/tag/{esc_url(t["slug"])}/">{esc_html(t["name"])}</a>' for t in tags)
            if "the_post_thumbnail" in code:
                img = p.get("featured_image", "")
                return f'<img src="{esc_url(img)}" alt="{esc_attr(p.get("post_title", ""))}" class="wp-post-image" />' if img else ""
            if "comments_template" in code:
                return _render_classic_comments(p) if single_post and p.get("comment_status", "open") == "open" else ""
            if "dynamic_sidebar" in code:
                return render_widgets_html()
            if "wp_nav_menu" in code:
                items = get_option("ws_nav_menu", [])
                if not isinstance(items, list):
                    items = []
                lis = "".join(f'<li><a href="{esc_url(i.get("url", "/"))}">{esc_html(i.get("label", ""))}</a></li>' for i in items)
                return f'<ul class="menu">{lis}</ul>'
            if "get_search_form" in code:
                return '<form role="search" method="get" action="/"><input type="search" name="s" placeholder="Search…" /><button type="submit">Search</button></form>'
            if "the_posts_pagination" in code:
                return '<nav class="navigation pagination"><a href="/">← Back to Latest</a></nav>'
            if "bloginfo" in code:
                if "'description'" in code or '"description"' in code:
                    return esc_html(site_ctx.get("tagline", ""))
                if "'charset'" in code or '"charset"' in code:
                    return "UTF-8"
                return esc_html(site_ctx.get("site_title", "Workshop"))
            if "wp_title" in code:
                return esc_html(site_ctx.get("page_title", site_ctx.get("site_title", "Workshop")))
            if "home_url" in code:
                return "/"
            return evaluate_wp_pattern_php(f"<?php {code} ?>", theme_slug, site_ctx)

        return re.sub(r"<\?(?:php|=)?(.*?)\?>", _repl, chunk, flags=re.DOTALL)

    def _expand_loop(m: re.Match) -> str:
        body = m.group(1)
        target_posts = [single_post] if single_post else posts
        if not target_posts:
            return "<p>No posts found.</p>"
        return "\n".join(_eval_post_tags(body, post) for post in target_posts)

    raw_tpl = re.sub(r"if\s*\(\s*have_posts\s*\(\s*\)\s*\)\s*:\s*", "", raw_tpl, flags=re.IGNORECASE)
    raw_tpl = re.sub(r"<\?php\s*else\s*:\s*\?>.*?<\?php\s*endif\s*;?\s*\?>", "", raw_tpl, flags=re.DOTALL | re.IGNORECASE)
    raw_tpl = re.sub(r"\bendif\s*;\s*", "", raw_tpl, flags=re.IGNORECASE)
    raw_tpl = re.sub(r"<\?php\s*\?>", "", raw_tpl)

    rendered = loop_pattern.sub(_expand_loop, raw_tpl)
    rendered = _eval_post_tags(rendered, single_post or (posts[0] if posts else None))
    return rendered


def inspect_and_bridge_php_plugin(plugin_file: Path, plugin_slug: str, activate_hooks: bool = True) -> dict[str, Any]:
    """
    Analyze a WordPress PHP plugin file (`*.php`) and optionally register its
    shortcodes, hooks, custom post types, taxonomies, enqueued assets, and admin menu pages in Workshop.
    """
    text = plugin_file.read_text(encoding="utf-8", errors="ignore")
    headers = parse_plugin_headers(plugin_file)

    combined = text
    if plugin_file.parent.name != "plugins":
        for sub_php in list(plugin_file.parent.glob("**/*.php"))[:12]:
            if sub_php != plugin_file:
                try:
                    combined += "\n" + sub_php.read_text(encoding="utf-8", errors="ignore")
                except Exception:
                    pass

    actions_found = re.findall(r"add_action\s*\(\s*['\"]([^'\"]+)['\"]\s*,\s*([^,)]+)", combined)
    filters_found = re.findall(r"add_filter\s*\(\s*['\"]([^'\"]+)['\"]\s*,\s*([^,)]+)", combined)
    shortcodes_found = re.findall(r"add_shortcode\s*\(\s*['\"]([^'\"]+)['\"]", combined)
    cpts_found = re.findall(r"register_post_type\s*\(\s*['\"]([^'\"]+)['\"]", combined)
    taxs_found = re.findall(r"register_taxonomy\s*\(\s*['\"]([^'\"]+)['\"]", combined)
    menus_found = re.findall(r"add_(?:menu|options|submenu)_page\s*\(\s*['\"]([^'\"]+)['\"]\s*,\s*['\"]([^'\"]+)['\"]", combined)
    styles_found = re.findall(r"(?:wp|ws)_enqueue_style\s*\(\s*['\"]([^'\"]+)['\"]", combined)
    scripts_found = re.findall(r"(?:wp|ws)_enqueue_script\s*\(\s*['\"]([^'\"]+)['\"]", combined)

    if activate_hooks:
        for sc_tag in set(shortcodes_found):
            def _make_sc(tag_name: str, p_name: str):
                def _cb(attrs: dict, inner: str | None = None) -> str:
                    attr_str = " ".join(f"{k}={v}" for k, v in attrs.items())
                    return (
                        f'<div class="ws-plugin-shortcode" data-shortcode="{esc_attr(tag_name)}">'
                        f'<strong>[{esc_html(tag_name)}]</strong> {esc_html(inner or attr_str or p_name)}'
                        f"</div>"
                    )
                return _cb
            add_shortcode(sc_tag, _make_sc(sc_tag, headers.get("name", plugin_slug)))

        for cpt in set(cpts_found):
            register_post_type(cpt, {"label": cpt.replace("_", " ").title(), "singular": cpt.title(), "public": True})

        for tax in set(taxs_found):
            register_taxonomy(tax, ["post"], {"label": tax.replace("_", " ").title(), "singular": tax.title()})

        for page_title, menu_title in menus_found[:3]:
            slug = f"plugin-{re.sub(r'[^a-z0-9]+', '-', menu_title.lower()).strip('-')}"
            add_menu_page(page_title, menu_title, "manage_options", slug, icon="plug")

        if plugin_file.parent.name != "plugins":
            for handle in styles_found[:3]:
                css_candidate = plugin_file.parent / f"{handle}.css"
                if css_candidate.exists():
                    ws_enqueue_style(handle, f"/ws-content/plugins/{plugin_file.parent.name}/{handle}.css")
            for handle in scripts_found[:3]:
                js_candidate = plugin_file.parent / f"{handle}.js"
                if js_candidate.exists():
                    ws_enqueue_script(handle, f"/ws-content/plugins/{plugin_file.parent.name}/{handle}.js", in_footer=True)

        if "hello.php" in plugin_slug or "Hello Dolly" in headers.get("name", ""):
            add_action(
                "admin_notices",
                lambda: "Hello, Workshop! Classic WordPress plugin compatibility is active.",
            )

        if "akismet" in plugin_slug.lower():
            def _akismet_spam_filter(comment_data: dict[str, Any]) -> dict[str, Any]:
                body = (comment_data.get("comment_content") or "").lower()
                spam_terms = ("viagra", "casino", "crypto-airdrop", "free-money-click")
                if any(t in body for t in spam_terms):
                    comment_data["comment_approved"] = "spam"
                return comment_data
            add_filter("preprocess_comment", _akismet_spam_filter)

    return {
        "headers": headers,
        "actions": sorted(set(a[0] for a in actions_found)),
        "filters": sorted(set(f[0] for f in filters_found)),
        "shortcodes": sorted(set(shortcodes_found)),
        "post_types": sorted(set(cpts_found)),
        "taxonomies": sorted(set(taxs_found)),
        "admin_pages": [m[1] for m in menus_found],
        "styles": sorted(set(styles_found)),
        "scripts": sorted(set(scripts_found)),
    }
