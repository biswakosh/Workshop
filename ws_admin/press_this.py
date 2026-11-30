"""
Workshop Press This Quick-Publishing Screen (`ws_admin/press_this.py`).
Python equivalent of `wp-admin/press-this.php`.
"""

from typing import Any

import ws_config
from ws_admin.admin import bootstrap_admin
from ws_admin.templates import render_admin_shell
from ws_includes.db import wsdb
from ws_includes.formatting import esc_attr, esc_html, now_iso, slugify

SCREEN_ROUTE = "/ws-admin/press-this"


def handle_press_this(
    method: str,
    query: dict[str, str],
    form: dict[str, Any],
    current_user: dict[str, Any],
) -> tuple[int, str, str, dict[str, str]]:
    notice = ""
    title_prefill = str(query.get("t", "") or form.get("post_title", "")).strip()
    url_prefill = str(query.get("u", "") or form.get("source_url", "")).strip()
    quote_prefill = str(query.get("s", "") or form.get("post_content", "")).strip()

    if method == "POST":
        title = title_prefill or "Quick Clip"
        content = quote_prefill
        if url_prefill:
            content += f'\n<p>Source: <a href="{esc_attr(url_prefill)}" target="_blank">{esc_html(url_prefill)}</a></p>'
        status = "publish" if form.get("publish_now") == "1" else "draft"
        now = now_iso()
        p = ws_config.WS_TABLE_PREFIX
        slug = slugify(title)
        base_slug = slug
        idx = 2
        while wsdb.get_row(f"SELECT ID FROM {p}posts WHERE post_name = ?", (slug,)):
            slug = f"{base_slug}-{idx}"
            idx += 1
        post_id = wsdb.execute(
            f"""
            INSERT INTO {p}posts (
                post_author, post_date, post_date_gmt, post_content, post_title,
                post_excerpt, post_status, comment_status, post_name,
                post_modified, post_modified_gmt, post_type
            ) VALUES (?, ?, ?, ?, ?, '', ?, 'open', ?, ?, ?, 'post')
            """,
            (current_user["ID"], now, now, content, title, status, slug, now, now),
        )
        notice = f"Saved '{title}' ({status}) — ID #{post_id}."

    body = f"""
    <div class="ws-page-header">
      <h1 class="ws-page-title">Press This — Quick Clip &amp; Publish</h1>
      <a href="/ws-admin/edit" class="ws-btn">All Posts</a>
    </div>
    <div class="ws-card" style="max-width:680px;">
      <form method="post" action="/ws-admin/press-this">
        <div class="ws-field"><label class="ws-label">Title</label><input class="ws-input" type="text" name="post_title" value="{esc_attr(title_prefill)}" required /></div>
        <div class="ws-field"><label class="ws-label">Source URL (optional)</label><input class="ws-input mono" type="url" name="source_url" value="{esc_attr(url_prefill)}" placeholder="https://example.org/article" /></div>
        <div class="ws-field"><label class="ws-label">Clip / Content</label><textarea name="post_content" rows="6" class="ws-textarea">{esc_html(quote_prefill)}</textarea></div>
        <div style="display:flex;gap:10px;">
          <button type="submit" name="publish_now" value="1" class="ws-btn ws-btn-primary">Publish Now</button>
          <button type="submit" name="publish_now" value="0" class="ws-btn">Save Draft</button>
        </div>
      </form>
    </div>
    """
    return 200, "text/html; charset=utf-8", render_admin_shell("Press This", "posts", body, current_user, notice=notice), {}


def run_screen(
    method: str,
    query: dict[str, str],
    form: dict[str, Any],
    files: dict[str, dict[str, Any]],
    current_user: dict[str, Any],
) -> tuple[int, str, str, dict[str, str]]:
    bootstrap_admin(SCREEN_ROUTE, current_user)
    return handle_press_this(method, query, form, current_user)
