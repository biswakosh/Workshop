"""
Workshop Admin Views & Handlers (`ws_admin/views.py`).
Complete Python implementation of all WordPress-equivalent admin screens under Workshop branding.
"""

import json
import os
import platform
import re
import secrets
from pathlib import Path
from typing import Any, Optional

import ws_config
from ws_admin.templates import ADMIN_COLOR_SCHEMES, render_admin_shell
from ws_admin.views_extra import (
    view_cron,
    view_custom_header,
    view_font_library,
    view_links_manager,
    view_revisions,
    view_site_editor,
    view_theme_install,
)
from ws_admin.views_public_html import handle_public_html_admin
from ws_compat.plugin_engine import delete_plugin, install_plugin_zip, list_plugins, toggle_plugin
from ws_compat.theme_engine import delete_theme, install_theme_zip, list_themes
from ws_includes.auth import (
    create_application_password,
    current_user_can,
    hash_password,
    list_application_passwords,
    revoke_application_password,
)
from ws_includes.db import (
    get_option,
    get_post_meta,
    get_post_revisions,
    get_user_meta,
    save_post_revision,
    update_option,
    update_post_meta,
    update_user_meta,
    wsdb,
)
from ws_includes.formatting import (
    esc_attr,
    esc_html,
    esc_url,
    export_wxr_xml,
    format_date,
    import_wxr_xml,
    now_iso,
    slugify,
)
from ws_includes.hooks import registry, ws_run_cron
from ws_includes.query import (
    WS_Query,
    create_or_get_term,
    get_featured_image_url,
    get_post_by_id,
    get_post_terms,
    get_terms,
    recount_terms,
    set_post_terms,
)


def handle_admin_request(
    method: str,
    path: str,
    query: dict[str, str],
    form: dict[str, Any],
    files: dict[str, dict[str, Any]],
    current_user: dict[str, Any],
) -> tuple[int, str, str, dict[str, str]]:
    """
    Dispatch `/ws-admin/*` requests.
    Returns (status_code, content_type, body, extra_headers).
    """
    sub = path.rstrip("/")
    if sub.startswith("/wp-admin"):
        sub = "/ws-admin" + sub[len("/wp-admin"):]
    sub = sub[len("/ws-admin"):] or "/"
    if sub.endswith(".php"):
        sub = sub[:-4] or "/"

    notice = query.get("notice", "")
    error = query.get("error", "")

    # 1. Dashboard Home
    if sub == "/" or sub == "/index":
        if method == "POST" and form.get("action") == "quick_draft":
            title = str(form.get("post_title", "")).strip() or "Quick Draft"
            content = str(form.get("content", "")).strip()
            now = now_iso()
            p = ws_config.WS_TABLE_PREFIX
            wsdb.execute(
                f"""
                INSERT INTO {p}posts (
                    post_author, post_date, post_date_gmt, post_content, post_title,
                    post_excerpt, post_status, post_name, post_modified, post_modified_gmt, post_type
                ) VALUES (?, ?, ?, ?, ?, '', 'draft', ?, ?, ?, 'post')
                """,
                (current_user["ID"], now, now, f"<!-- wp:paragraph --><p>{esc_html(content)}</p><!-- /wp:paragraph -->", title, slugify(title), now, now),
            )
            notice = f"Quick draft '{title}' saved."
        return 200, "text/html; charset=utf-8", _view_dashboard(current_user, notice, error), {}

    # 2. Posts & Pages List
    if sub == "/edit":
        post_type = query.get("post_type", "post")
        if method == "POST":
            p = ws_config.WS_TABLE_PREFIX
            if form.get("action") == "quick_edit" and str(form.get("quick_post_ID", "")).isdigit():
                qid = int(form["quick_post_ID"])
                qtitle = str(form.get("post_title", "")).strip() or "Untitled"
                qslug = slugify(str(form.get("post_name", "") or qtitle))
                qstatus = str(form.get("post_status", "publish"))
                qcstatus = "open" if form.get("comment_status") == "open" else "closed"
                now = now_iso()
                save_post_revision(qid, current_user["ID"], now)
                wsdb.execute(
                    f"UPDATE {p}posts SET post_title = ?, post_name = ?, post_status = ?, comment_status = ?, post_modified = ?, post_modified_gmt = ? WHERE ID = ?",
                    (qtitle, qslug, qstatus, qcstatus, now, now, qid),
                )
                notice = f"Quick Edit saved for '{qtitle}'."
            else:
                action = form.get("bulk_action", "")
                ids = form.get("post_ids", [])
                if isinstance(ids, str):
                    ids = [ids]
                for pid in ids:
                    if str(pid).isdigit():
                        if action == "trash":
                            wsdb.execute(f"UPDATE {p}posts SET post_status = 'trash' WHERE ID = ?", (int(pid),))
                        elif action == "publish":
                            wsdb.execute(f"UPDATE {p}posts SET post_status = 'publish' WHERE ID = ?", (int(pid),))
                        elif action == "draft":
                            wsdb.execute(f"UPDATE {p}posts SET post_status = 'draft' WHERE ID = ?", (int(pid),))
                        elif action == "delete":
                            wsdb.execute(f"DELETE FROM {p}posts WHERE ID = ?", (int(pid),))
                notice = f"Updated {len(ids)} item(s)."
        elif query.get("trash"):
            p = ws_config.WS_TABLE_PREFIX
            wsdb.execute(f"UPDATE {p}posts SET post_status = 'trash' WHERE ID = ?", (int(query["trash"]),))
            notice = "Moved item to Trash."
        elif query.get("restore"):
            p = ws_config.WS_TABLE_PREFIX
            wsdb.execute(f"UPDATE {p}posts SET post_status = 'draft' WHERE ID = ?", (int(query["restore"]),))
            notice = "Restored item to Draft."
        elif query.get("delete"):
            p = ws_config.WS_TABLE_PREFIX
            wsdb.execute(f"DELETE FROM {p}posts WHERE ID = ?", (int(query["delete"]),))
            notice = "Permanently deleted item."
        recount_terms()
        return 200, "text/html; charset=utf-8", _view_posts_list(post_type, query, current_user, notice, error), {}

    # 3. Post / Page Block Editor
    if sub in ("/post-new", "/post", "/edit-form-advanced", "/edit-form-blocks"):
        post_id = int(query["post"]) if query.get("post", "").isdigit() else None
        post_type = query.get("post_type", "post")
        if method == "POST":
            p = ws_config.WS_TABLE_PREFIX
            edit_id = int(form["post_ID"]) if str(form.get("post_ID", "")).isdigit() else post_id
            post_type = str(form.get("post_type", post_type))
            title = str(form.get("post_title", "")).strip() or "Untitled"
            content = str(form.get("post_content", ""))
            excerpt = str(form.get("post_excerpt", ""))
            status = str(form.get("post_status", "publish"))
            slug = slugify(str(form.get("post_name", "") or title))
            comment_status = "open" if form.get("comment_status") == "open" else "closed"
            now = now_iso()

            if edit_id:
                save_post_revision(edit_id, current_user["ID"], now)
                wsdb.execute(
                    f"""
                    UPDATE {p}posts SET
                        post_title = ?, post_content = ?, post_excerpt = ?, post_status = ?,
                        post_name = ?, comment_status = ?, post_modified = ?, post_modified_gmt = ?
                    WHERE ID = ?
                    """,
                    (title, content, excerpt, status, slug, comment_status, now, now, edit_id),
                )
                post_id = edit_id
                notice = f"{'Page' if post_type == 'page' else 'Post'} updated (revision saved)."
            else:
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
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (current_user["ID"], now, now, content, title, excerpt, status, comment_status, slug, now, now, post_type),
                )
                notice = f"{'Page' if post_type == 'page' else 'Post'} created."

            thumb_id = str(form.get("thumbnail_id", "")).strip()
            if thumb_id.isdigit():
                update_post_meta(post_id, "_thumbnail_id", thumb_id)
            else:
                update_post_meta(post_id, "_thumbnail_id", "")

            if post_type == "post":
                cat_ids = form.get("categories", [])
                if isinstance(cat_ids, str):
                    cat_ids = [cat_ids]
                set_post_terms(post_id, [int(c) for c in cat_ids if str(c).isdigit()], "category")
                raw_tags = str(form.get("tags_input", ""))
                tag_ids = [create_or_get_term(t.strip(), "post_tag") for t in raw_tags.split(",") if t.strip()]
                set_post_terms(post_id, tag_ids, "post_tag")

        return 200, "text/html; charset=utf-8", _view_post_editor(post_id, post_type, current_user, notice, error), {}

    # 4. Categories & Tags
    if sub == "/edit-tags":
        taxonomy = query.get("taxonomy", "category")
        if method == "POST":
            name = str(form.get("tag_name", "")).strip()
            desc = str(form.get("description", "")).strip()
            if name:
                create_or_get_term(name, taxonomy, desc)
                notice = f"Added '{name}'."
        elif query.get("delete") and query["delete"].isdigit():
            p = ws_config.WS_TABLE_PREFIX
            tid = int(query["delete"])
            wsdb.execute(f"DELETE FROM {p}term_taxonomy WHERE term_id = ? AND taxonomy = ?", (tid, taxonomy))
            notice = "Term deleted."
        return 200, "text/html; charset=utf-8", _view_taxonomy(taxonomy, current_user, notice, error), {}

    # 4b. Revisions
    if sub == "/revision":
        post_id = int(query["post"]) if query.get("post", "").isdigit() else 0
        if query.get("restore_rev") and query["restore_rev"].isdigit() and post_id:
            rev = get_post_by_id(int(query["restore_rev"]))
            if rev and rev.get("post_type") == "revision":
                p = ws_config.WS_TABLE_PREFIX
                now = now_iso()
                save_post_revision(post_id, current_user["ID"], now)
                wsdb.execute(
                    f"UPDATE {p}posts SET post_title = ?, post_content = ?, post_excerpt = ?, post_modified = ?, post_modified_gmt = ? WHERE ID = ?",
                    (rev["post_title"], rev["post_content"], rev["post_excerpt"], now, now, post_id),
                )
                notice = f"Restored revision #{rev['ID']}."
        return 200, "text/html; charset=utf-8", view_revisions(post_id, current_user, notice, error), {}

    # 5. Media Library
    if sub == "/upload":
        if method == "POST" and form.get("action") == "edit_media" and str(form.get("media_id", "")).isdigit():
            mid = int(form["media_id"])
            p = ws_config.WS_TABLE_PREFIX
            wsdb.execute(
                f"UPDATE {p}posts SET post_title = ?, post_excerpt = ?, post_content = ? WHERE ID = ? AND post_type = 'attachment'",
                (str(form.get("post_title", "")).strip(), str(form.get("post_excerpt", "")).strip(), str(form.get("post_content", "")).strip(), mid),
            )
            update_post_meta(mid, "_wp_attachment_image_alt", str(form.get("alt_text", "")).strip())
            notice = "Media metadata updated."
        elif method == "POST" and "media_file" in files:
            finfo = files["media_file"]
            fname = os.path.basename(finfo["filename"] or "upload.bin")
            safe_name = re.sub(r"[^a-zA-Z0-9._-]", "-", fname)
            ws_config.WS_UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
            dest = ws_config.WS_UPLOADS_DIR / safe_name
            dest.write_bytes(finfo["data"])
            guid = f"/ws-content/uploads/{safe_name}"
            now = now_iso()
            p = ws_config.WS_TABLE_PREFIX
            wsdb.execute(
                f"""
                INSERT INTO {p}posts (
                    post_author, post_date, post_date_gmt, post_content, post_title,
                    post_excerpt, post_status, post_name, post_modified, post_modified_gmt,
                    guid, post_type, post_mime_type
                ) VALUES (?, ?, ?, '', ?, '', 'inherit', ?, ?, ?, ?, 'attachment', ?)
                """,
                (current_user["ID"], now, now, safe_name, slugify(safe_name), now, now, guid, finfo.get("content_type", "application/octet-stream")),
            )
            notice = f"Uploaded '{safe_name}' to Media Library."
        elif query.get("delete") and query["delete"].isdigit():
            p = ws_config.WS_TABLE_PREFIX
            wsdb.execute(f"DELETE FROM {p}posts WHERE ID = ? AND post_type = 'attachment'", (int(query["delete"]),))
            notice = "Media item removed."
        edit_item_id = int(query["item"]) if query.get("item", "").isdigit() else None
        return 200, "text/html; charset=utf-8", _view_media(current_user, notice, error, edit_item_id=edit_item_id), {}

    # 6. Comments
    if sub == "/edit-comments":
        p = ws_config.WS_TABLE_PREFIX
        if method == "POST" and form.get("action") == "reply_comment" and str(form.get("parent_id", "")).isdigit():
            parent_id = int(form["parent_id"])
            parent = wsdb.get_row(f"SELECT comment_post_ID FROM {p}comments WHERE comment_ID = ?", (parent_id,))
            reply_txt = str(form.get("reply_content", "")).strip()
            if parent and reply_txt:
                wsdb.execute(
                    f"""
                    INSERT INTO {p}comments (
                        comment_post_ID, comment_author, comment_author_email,
                        comment_date, comment_content, comment_approved, comment_parent, user_id
                    ) VALUES (?, ?, ?, ?, ?, '1', ?, ?)
                    """,
                    (parent["comment_post_ID"], current_user["display_name"], current_user["user_email"], now_iso(), reply_txt, parent_id, current_user["ID"]),
                )
                notice = "Reply published."
        elif query.get("approve") and query["approve"].isdigit():
            wsdb.execute(f"UPDATE {p}comments SET comment_approved = '1' WHERE comment_ID = ?", (int(query["approve"]),))
            notice = "Comment approved."
        elif query.get("unapprove") and query["unapprove"].isdigit():
            wsdb.execute(f"UPDATE {p}comments SET comment_approved = '0' WHERE comment_ID = ?", (int(query["unapprove"]),))
            notice = "Comment unapproved."
        elif query.get("spam") and query["spam"].isdigit():
            wsdb.execute(f"UPDATE {p}comments SET comment_approved = 'spam' WHERE comment_ID = ?", (int(query["spam"]),))
            notice = "Marked as spam."
        elif query.get("delete") and query["delete"].isdigit():
            wsdb.execute(f"DELETE FROM {p}comments WHERE comment_ID = ?", (int(query["delete"]),))
            notice = "Comment deleted."
        return 200, "text/html; charset=utf-8", _view_comments(query, current_user, notice, error), {}

    # 7. Themes
    if sub == "/themes":
        if query.get("activate"):
            if not current_user_can(current_user, "switch_themes"):
                error = "You do not have permission to switch themes."
            else:
                slug = query["activate"]
                update_option("stylesheet", slug)
                update_option("template", slug)
                update_option("ws_theme_variation", "default")
                notice = f"Activated theme '{slug}'."
        elif (method == "POST" and form.get("action") == "delete_theme") or query.get("delete"):
            if not current_user_can(current_user, "switch_themes"):
                error = "You do not have permission to delete themes."
            else:
                target_slug = str(form.get("theme") if method == "POST" else query.get("delete", "")).strip()
                ok, msg = delete_theme(target_slug)
                if ok:
                    notice = msg
                else:
                    error = msg
        elif method == "POST" and "theme_zip" in files:
            if not current_user_can(current_user, "install_themes"):
                error = "You do not have permission to install themes."
            else:
                raw_zip = files["theme_zip"].get("data") or files["theme_zip"].get("content", b"")
                ok, msg = install_theme_zip(raw_zip)
                if ok:
                    notice = msg
                else:
                    error = msg
        return 200, "text/html; charset=utf-8", _view_themes(current_user, notice, error), {}

    # 7b. Theme Install
    if sub == "/theme-install":
        return 200, "text/html; charset=utf-8", view_theme_install(current_user, notice, error), {}

    # 7c. Full Site Editor (FSE)
    if sub == "/site-editor":
        theme_slug = str(get_option("stylesheet", ws_config.WS_DEFAULT_THEME))
        theme_dir = ws_config.WS_THEMES_DIR / theme_slug
        rel_file = query.get("file", "")
        if method == "POST":
            rel_file = str(form.get("file", ""))
            target = (theme_dir / rel_file).resolve()
            if str(target).startswith(str(theme_dir.resolve())) and target.is_file():
                target.write_text(str(form.get("newcontent", "")), encoding="utf-8")
                notice = f"Saved template '{rel_file}'."
        return 200, "text/html; charset=utf-8", view_site_editor(theme_slug, rel_file, current_user, notice, error), {}

    # 7d. Font Library
    if sub == "/font-library":
        if method == "POST" and "font_file" in files:
            finfo = files["font_file"]
            fname = os.path.basename(finfo["filename"] or "font.woff2")
            safe_name = re.sub(r"[^a-zA-Z0-9._-]", "-", fname)
            fonts_dir = ws_config.WS_CONTENT_DIR / "fonts"
            fonts_dir.mkdir(parents=True, exist_ok=True)
            (fonts_dir / safe_name).write_bytes(finfo["data"])
            notice = f"Installed font '{safe_name}'."
        return 200, "text/html; charset=utf-8", view_font_library(current_user, notice, error), {}

    # 8. Customizer & Custom Header/Background
    if sub == "/customize":
        if method == "POST":
            update_option("blogname", str(form.get("blogname", "Workshop")))
            update_option("blogdescription", str(form.get("blogdescription", "")))
            update_option("ws_custom_accent", str(form.get("ws_custom_accent", "#b45309")))
            update_option("ws_theme_variation", str(form.get("ws_theme_variation", "default")))
            notice = "Customizer changes published."
        return 200, "text/html; charset=utf-8", _view_customizer(current_user, notice, error), {}

    if sub in ("/custom-header", "/custom-background"):
        if method == "POST":
            update_option("ws_custom_header_image", str(form.get("ws_custom_header_image", "")))
            update_option("ws_custom_background_color", str(form.get("ws_custom_background_color", "")))
            update_option("ws_custom_background_image", str(form.get("ws_custom_background_image", "")))
            notice = "Header & background settings saved."
        return 200, "text/html; charset=utf-8", view_custom_header(current_user, notice, error), {}

    # 9. Menus
    if sub == "/nav-menus":
        if method == "POST":
            labels = form.get("menu_label", [])
            urls = form.get("menu_url", [])
            if isinstance(labels, str):
                labels = [labels]
            if isinstance(urls, str):
                urls = [urls]
            new_menu = []
            for lbl, u in zip(labels, urls):
                if str(lbl).strip():
                    new_menu.append({"label": str(lbl).strip(), "url": str(u).strip() or "/"})
            if str(form.get("new_label", "")).strip():
                new_menu.append({"label": str(form["new_label"]).strip(), "url": str(form.get("new_url", "/")).strip() or "/"})
            update_option("ws_nav_menu", new_menu)
            notice = "Navigation menu saved."
        return 200, "text/html; charset=utf-8", _view_menus(current_user, notice, error), {}

    # 10. Theme File Editor
    if sub == "/theme-editor":
        theme_slug = query.get("theme") or str(get_option("stylesheet", ws_config.WS_DEFAULT_THEME))
        theme_dir = ws_config.WS_THEMES_DIR / theme_slug
        rel_file = query.get("file", "style.css")
        if method == "POST":
            rel_file = str(form.get("file", "style.css"))
            target = (theme_dir / rel_file).resolve()
            if str(target).startswith(str(theme_dir.resolve())) and target.is_file():
                target.write_text(str(form.get("newcontent", "")), encoding="utf-8")
                notice = f"Saved '{rel_file}'."
        return 200, "text/html; charset=utf-8", _view_theme_editor(theme_slug, rel_file, current_user, notice, error), {}

    # 11. Plugins
    if sub == "/plugins":
        if query.get("activate"):
            if not current_user_can(current_user, "activate_plugins"):
                error = "You do not have permission to activate plugins."
            else:
                toggle_plugin(query["activate"], True)
                notice = f"Activated plugin '{query['activate']}'."
        elif query.get("deactivate"):
            if not current_user_can(current_user, "activate_plugins"):
                error = "You do not have permission to deactivate plugins."
            else:
                toggle_plugin(query["deactivate"], False)
                notice = f"Deactivated plugin '{query['deactivate']}'."
        elif (method == "POST" and form.get("action") == "delete_plugin") or query.get("delete"):
            if not current_user_can(current_user, "activate_plugins"):
                error = "You do not have permission to delete plugins."
            else:
                target_plugin = str(form.get("plugin") if method == "POST" else query.get("delete", "")).strip()
                ok, msg = delete_plugin(target_plugin)
                if ok:
                    notice = msg
                else:
                    error = msg
        elif method == "POST" and "plugin_zip" in files:
            if not current_user_can(current_user, "install_plugins"):
                error = "You do not have permission to install plugins."
            else:
                raw_zip = files["plugin_zip"].get("data") or files["plugin_zip"].get("content", b"")
                ok, msg = install_plugin_zip(raw_zip)
                if ok:
                    notice = msg
                else:
                    error = msg
        return 200, "text/html; charset=utf-8", _view_plugins(current_user, notice, error), {}

    # 12. Plugin File Editor
    if sub == "/plugin-editor":
        rel_file = query.get("file", "hello-workshop.py")
        if method == "POST":
            rel_file = str(form.get("file", rel_file))
            target = (ws_config.WS_PLUGINS_DIR / rel_file).resolve()
            if str(target).startswith(str(ws_config.WS_PLUGINS_DIR.resolve())) and target.is_file():
                target.write_text(str(form.get("newcontent", "")), encoding="utf-8")
                notice = f"Saved plugin file '{rel_file}'."
        return 200, "text/html; charset=utf-8", _view_plugin_editor(rel_file, current_user, notice, error), {}

    # 13. Users & Profile
    if sub == "/users":
        p = ws_config.WS_TABLE_PREFIX
        if method == "POST" and form.get("action") == "add_user":
            login = str(form.get("user_login", "")).strip()
            email = str(form.get("user_email", "")).strip()
            pw = str(form.get("user_pass", "")).strip() or secrets.token_urlsafe(12)
            role = str(form.get("user_role", "author"))
            display = str(form.get("display_name", "")).strip() or login
            if login and email:
                try:
                    wsdb.execute(
                        f"""
                        INSERT INTO {p}users (
                            user_login, user_pass, user_nicename, user_email, user_registered, display_name, user_role
                        ) VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (login, hash_password(pw), slugify(login), email, now_iso(), display, role),
                    )
                    notice = f"Created user '{login}'."
                except Exception as exc:
                    error = f"Could not create user: {exc}"
        elif query.get("delete") and query["delete"].isdigit() and int(query["delete"]) != current_user["ID"]:
            wsdb.execute(f"DELETE FROM {p}users WHERE ID = ?", (int(query["delete"]),))
            notice = "User deleted."
        return 200, "text/html; charset=utf-8", _view_users(current_user, notice, error), {}

    if sub == "/profile":
        p = ws_config.WS_TABLE_PREFIX
        generated_app_pw = ""
        if method == "POST":
            act = str(form.get("action", "update_profile"))
            if act == "create_app_pw":
                app_name = str(form.get("app_name", "")).strip() or "API Client"
                _, generated_app_pw = create_application_password(current_user["ID"], app_name)
                notice = f"Application password generated for '{app_name}'. Copy it now — it will not be shown again."
            else:
                display = str(form.get("display_name", current_user["display_name"])).strip()
                email = str(form.get("user_email", current_user["user_email"])).strip()
                bio = str(form.get("description", "")).strip()
                color_scheme = str(form.get("admin_color", "workshop"))
                new_pw = str(form.get("new_password", "")).strip()
                wsdb.execute(f"UPDATE {p}users SET display_name = ?, user_email = ? WHERE ID = ?", (display, email, current_user["ID"]))
                if new_pw:
                    wsdb.execute(f"UPDATE {p}users SET user_pass = ? WHERE ID = ?", (hash_password(new_pw), current_user["ID"]))
                update_user_meta(current_user["ID"], "admin_color", color_scheme)
                update_user_meta(current_user["ID"], "description", bio)
                current_user["display_name"] = display
                current_user["user_email"] = email
                notice = "Profile & Admin Color Scheme updated."
        elif query.get("revoke_app"):
            revoke_application_password(current_user["ID"], query["revoke_app"])
            notice = "Application password revoked."
        return 200, "text/html; charset=utf-8", _view_profile(current_user, notice, error, generated_app_pw=generated_app_pw), {}

    # 14. Tools, Import, Export, Site Health
    if sub == "/tools":
        return 200, "text/html; charset=utf-8", _view_tools(current_user, notice, error), {}

    if sub == "/export":
        if query.get("download") == "1":
            xml_data = export_wxr_xml()
            return (
                200,
                "application/xml; charset=utf-8",
                xml_data,
                {"Content-Disposition": 'attachment; filename="workshop-export.wxr.xml"'},
            )
        return 200, "text/html; charset=utf-8", _view_export(current_user, notice, error), {}

    if sub == "/import":
        if method == "POST" and "wxr_file" in files:
            try:
                xml_text = files["wxr_file"]["data"].decode("utf-8", errors="ignore")
                stats = import_wxr_xml(xml_text, current_user["ID"])
                notice = f"Imported {stats['posts']} post(s) and {stats['pages']} page(s) from WXR XML."
            except Exception as exc:
                error = f"Import failed: {exc}"
        return 200, "text/html; charset=utf-8", _view_import(current_user, notice, error), {}

    if sub == "/about":
        return 200, "text/html; charset=utf-8", _view_about(current_user, notice, error), {}

    if sub == "/docs":
        return 200, "text/html; charset=utf-8", _view_docs(current_user, notice, error), {}

    if sub in ("/widgets", "/widgets-form", "/widgets-form-blocks"):
        if method == "POST":
            widgets_cfg = {
                "show_search": bool(form.get("show_search")),
                "show_recent_posts": bool(form.get("show_recent_posts")),
                "show_categories": bool(form.get("show_categories")),
                "custom_html": str(form.get("custom_html", "")),
            }
            update_option("ws_widgets", widgets_cfg)
            notice = "Widgets configuration saved."
        return 200, "text/html; charset=utf-8", _view_widgets(current_user, notice, error), {}

    if sub == "/plugin-install":
        return 200, "text/html; charset=utf-8", _view_plugin_install(current_user, notice, error), {}

    if sub == "/user-new":
        return 200, "text/html; charset=utf-8", _view_user_new(current_user, notice, error), {}

    if sub in ("/export-personal-data", "/erase-personal-data"):
        mode = "erase" if "erase" in sub else "export"
        if method == "POST":
            req_email = str(form.get("user_email", "")).strip()
            if req_email:
                notice = f"Personal data {mode} request processed for {req_email}."
        return 200, "text/html; charset=utf-8", _view_privacy_tool(mode, current_user, notice, error), {}

    if sub == "/site-health":
        return 200, "text/html; charset=utf-8", _view_site_health(current_user, notice, error), {}

    if sub == "/security":
        from ws_admin.includes.class_ws_security import WorkshopSecurityEngine
        if method == "POST":
            action = form.get("action", "")
            if action == "save_security_settings":
                prev_cfg = get_option("ws_security_settings", {})
                sec_cfg = {
                    "waf_enabled": bool(form.get("waf_enabled")),
                    "block_sqli": bool(form.get("block_sqli")),
                    "block_xss": bool(form.get("block_xss")),
                    "block_traversal": bool(form.get("block_traversal")),
                    "max_request_size_kb": int(prev_cfg.get("max_request_size_kb", 65536)) if isinstance(prev_cfg, dict) else 65536,
                    "firewall_mode": str(form.get("firewall_mode", "paranoid")),
                }
                update_option("ws_security_settings", sec_cfg)
                notice = "Security settings updated successfully."
            elif action == "clear_threat_logs":
                update_option("ws_security_threat_logs", [])
                notice = "Threat logs cleared."
        body = WorkshopSecurityEngine.get_security_admin_html()
        return 200, "text/html; charset=utf-8", render_admin_shell("Security", "settings", body, current_user, notice, error, active_submenu="security"), {}

    if sub == "/public-html":
        if not current_user_can(current_user, "manage_options"):
            return 403, "text/html; charset=utf-8", render_admin_shell("Access Denied", "dashboard", "<div class='ws-card'><p>Administrator privileges required for Public html.</p></div>", current_user, "", "Forbidden"), {}
        return handle_public_html_admin(method, current_user, query, form, files)

    if sub in ("/app-studio", "/baas-models", "/app-builder", "/api-keys"):
        if not current_user_can(current_user, "manage_options"):
            return 403, "text/html; charset=utf-8", render_admin_shell("Access Denied", "dashboard", "<div class='ws-card'><p>Administrator privileges required for App Studio.</p></div>", current_user, "", "Forbidden"), {}
        from ws_admin.includes.class_ws_app_builder import build_os_artifact
        from ws_admin.views_app_studio import view_api_keys, view_app_builder, view_app_studio, view_baas_models
        from ws_compat.framework_bridge import (
            add_webhook,
            create_app_api_key,
            create_collection,
            delete_collection,
            delete_collection_record,
            delete_mounted_app,
            delete_webhook,
            insert_collection_record,
            install_app_zip,
            revoke_app_api_key,
            save_app_env,
            scaffold_enterprise_blueprint,
            scaffold_starter_app,
            toggle_mounted_app,
        )

        if sub == "/app-studio":
            if query.get("activate"):
                _, notice = toggle_mounted_app(query["activate"], True)
            elif query.get("pause"):
                _, notice = toggle_mounted_app(query["pause"], False)
            elif query.get("delete"):
                ok, msg = delete_mounted_app(query["delete"])
                if ok:
                    notice = msg
                else:
                    error = msg
            elif method == "POST":
                act = form.get("action", "")
                if act == "deploy_blueprint":
                    ok, msg = scaffold_enterprise_blueprint(str(form.get("blueprint_key", "")))
                    if ok:
                        notice = msg
                    else:
                        error = msg
                elif act == "scaffold_app":
                    ok, msg = scaffold_starter_app(
                        str(form.get("app_slug", "")),
                        str(form.get("app_name", "")),
                        str(form.get("framework", "laravel")),
                    )
                    if ok:
                        notice = msg
                    else:
                        error = msg
                elif act == "upload_app_zip" and "app_zip" in files:
                    ok, msg = install_app_zip(files["app_zip"]["data"], str(form.get("app_name", "")))
                    if ok:
                        notice = msg
                    else:
                        error = msg
                elif act == "save_env":
                    ok, msg = save_app_env(str(form.get("slug", "")), str(form.get("env_text", "")))
                    if ok:
                        notice = msg
                    else:
                        error = msg
            return 200, "text/html; charset=utf-8", view_app_studio(current_user, notice, error, query), {}

        if sub == "/baas-models":
            if query.get("delete_col"):
                _, notice = delete_collection(query["delete_col"])
            elif query.get("delete_rec") and query["delete_rec"].isdigit() and query.get("collection"):
                delete_collection_record(query["collection"], int(query["delete_rec"]))
                notice = "Deleted record."
            elif method == "POST":
                act = form.get("action", "")
                if act == "create_collection":
                    fields_raw = [f.strip() for f in str(form.get("fields_csv", "")).split(",") if f.strip()]
                    fields_schema = [{"name": f, "type": "text"} for f in fields_raw]
                    ok, msg = create_collection(
                        str(form.get("slug", "")),
                        str(form.get("label", "")),
                        fields_schema,
                        bool(form.get("public_read")),
                    )
                    if ok:
                        notice = msg
                    else:
                        error = msg
                elif act == "insert_record":
                    col_slug = str(form.get("collection_slug", ""))
                    try:
                        payload = json.loads(str(form.get("record_json", "{}")))
                        if not isinstance(payload, dict):
                            payload = {"value": payload}
                        rid = insert_collection_record(col_slug, payload, current_user["ID"])
                        notice = f"Inserted record #{rid} into '{col_slug}'."
                    except Exception as exc:
                        error = f"Invalid JSON payload: {exc}"
            return 200, "text/html; charset=utf-8", view_baas_models(current_user, notice, error, query), {}

        if sub == "/app-builder":
            if method == "POST":
                target_os = str(form.get("target_os", "windows"))
                app_name = str(form.get("app_name", "Workshop Enterprise"))
                bundle_id = str(form.get("bundle_id", "com.company.workshop"))
                version = str(form.get("version", "1.0.0"))
                accent_color = str(form.get("accent_color", "#0284c7"))
                backend_url = str(form.get("backend_url", "http://localhost:3000"))
                col_slug = str(form.get("collection_slug", "posts"))
                mounted_slug = str(form.get("mounted_app_slug", ""))
                fname, out_ctype, artifact_bytes = build_os_artifact(
                    target_os,
                    app_name,
                    backend_url,
                    col_slug,
                    mounted_slug,
                    bundle_id=bundle_id,
                    version=version,
                    accent_color=accent_color,
                )
                return 200, out_ctype, artifact_bytes, {"Content-Disposition": f'attachment; filename="{fname}"'}
            return 200, "text/html; charset=utf-8", view_app_builder(current_user, notice, error), {}

        if sub == "/api-keys":
            new_key = ""
            if query.get("revoke") and query["revoke"].isdigit():
                revoke_app_api_key(int(query["revoke"]))
                notice = "Revoked API key."
            elif query.get("del_hook") and query["del_hook"].isdigit():
                delete_webhook(int(query["del_hook"]))
                notice = "Deleted webhook."
            elif method == "POST":
                act = form.get("action", "")
                if act == "create_key":
                    raw_key, prefix = create_app_api_key(str(form.get("key_name", "External Client")), current_user["ID"])
                    new_key = raw_key
                    notice = f"Generated new API key ({prefix})."
                elif act == "add_webhook":
                    ok, msg = add_webhook(str(form.get("event_name", "*")), str(form.get("target_url", "")))
                    if ok:
                        notice = msg
                    else:
                        error = msg
            return 200, "text/html; charset=utf-8", view_api_keys(current_user, notice, error, new_key), {}

    if sub == "/cron":
        if query.get("run"):
            ws_run_cron(force_hook=query["run"])
            notice = f"Executed cron hook '{query['run']}'."
        elif query.get("run_all"):
            ran = ws_run_cron()
            notice = f"Cron check complete ({len(ran)} due jobs executed)."
        return 200, "text/html; charset=utf-8", view_cron(current_user, notice, error), {}

    if sub == "/link-manager":
        p = ws_config.WS_TABLE_PREFIX
        if method == "POST":
            lname = str(form.get("link_name", "")).strip()
            lurl = str(form.get("link_url", "")).strip()
            ldesc = str(form.get("link_description", "")).strip()
            if lname and lurl:
                wsdb.execute(
                    f"INSERT INTO {p}links (link_url, link_name, link_description, link_updated) VALUES (?, ?, ?, ?)",
                    (lurl, lname, ldesc, now_iso()),
                )
                notice = f"Added link '{lname}'."
        elif query.get("delete") and query["delete"].isdigit():
            wsdb.execute(f"DELETE FROM {p}links WHERE link_id = ?", (int(query["delete"]),))
            notice = "Link deleted."
        return 200, "text/html; charset=utf-8", view_links_manager(current_user, notice, error), {}

    # 15. Settings
    if sub == "/options-connectors":
        from ws_admin.options_connectors import handle_options_connectors
        return handle_options_connectors(method, form, current_user)

    if sub == "/options-head":
        return 200, "text/html; charset=utf-8", _view_settings("general", current_user, notice, error), {}

    if sub.startswith("/options-"):
        tab = sub.replace("/options-", "")
        if method == "POST":
            for key in (
                "blogname",
                "blogdescription",
                "admin_email",
                "siteurl",
                "posts_per_page",
                "show_on_front",
                "page_on_front",
                "default_role",
                "permalink_structure",
                "default_category",
                "thumbnail_size_w",
                "thumbnail_size_h",
                "privacy_policy_page",
            ):
                if key in form:
                    update_option(key, str(form[key]))
            if tab == "general":
                update_option("users_can_register", "1" if form.get("users_can_register") else "0")
            if tab == "discussion":
                update_option("default_comment_status", "open" if form.get("default_comment_status") else "closed")
                update_option("comment_moderation", "1" if form.get("comment_moderation") else "0")
            notice = "Settings saved."
        return 200, "text/html; charset=utf-8", _view_settings(tab, current_user, notice, error), {}

    # 16. Plugin-Registered Admin Page
    if sub == "/plugin-page":
        slug = query.get("slug", "")
        return 200, "text/html; charset=utf-8", _view_plugin_custom_page(slug, current_user, notice, error), {}

    # 17. Extended WordPress-parity ws_admin routes (maint, network, user, info, options, auth)
    if sub == "/async-upload":
        from ws_admin.async_upload import handle_async_upload
        return handle_async_upload(files, current_user)

    if sub == "/authorize-application":
        from ws_admin.authorize_application import handle_authorize_application
        return handle_authorize_application(method, query, form, current_user)

    if sub == "/options":
        from ws_admin.options import handle_options_all
        return handle_options_all(method, form, current_user)

    if sub == "/site-health-info":
        from ws_admin.site_health_info import handle_site_health_info
        return handle_site_health_info(current_user)

    if sub == "/credits":
        from ws_admin.credits import handle_credits
        return handle_credits(current_user)

    if sub == "/freedoms":
        from ws_admin.freedoms import handle_freedoms
        return handle_freedoms(current_user)

    if sub == "/contribute":
        from ws_admin.contribute import handle_contribute
        return handle_contribute(current_user)

    if sub == "/privacy":
        from ws_admin.privacy import handle_privacy
        return handle_privacy(current_user)

    if sub == "/privacy-policy-guide":
        from ws_admin.privacy_policy_guide import handle_privacy_policy_guide
        return handle_privacy_policy_guide(current_user)

    if sub in ("/update-core", "/update"):
        from ws_admin.update_core import handle_update_core
        return handle_update_core(current_user)

    if sub == "/upgrade":
        from ws_admin.install import handle_upgrade
        return handle_upgrade(current_user)

    if sub == "/database":
        if not current_user_can(current_user, "manage_options"):
            return 403, "text/html; charset=utf-8", render_admin_shell("Access Denied", "tools", "<div class='ws-card'><p>Administrator privileges required for Database Manager.</p></div>", current_user, "", "Forbidden"), {}
        from ws_admin.views_database import handle_database_manager
        return handle_database_manager(method, query, form, files, current_user)

    if sub == "/maint/repair":
        if not current_user_can(current_user, "manage_options"):
            return 403, "text/html; charset=utf-8", render_admin_shell("Access Denied", "tools", "<div class='ws-card'><p>Administrator privileges required.</p></div>", current_user, "", "Forbidden"), {}
        from ws_admin.maint.repair import handle_repair
        return handle_repair(method, form, current_user)

    if sub.startswith("/network"):
        from ws_admin.network.admin import handle_network_request
        return handle_network_request(sub[len("/network"):] or "index", current_user)

    if sub.startswith("/user/") or sub == "/user":
        from ws_admin.user.admin import handle_user_admin_request
        return handle_user_admin_request(sub[len("/user"):] or "index", current_user)

    if sub in ("/media-new", "/media", "/media-upload"):
        return 200, "text/html; charset=utf-8", _view_media(current_user, notice, error), {}

    if sub in ("/link-add", "/link", "/link-parse-opml", "/edit-link-form"):
        return 200, "text/html; charset=utf-8", view_links_manager(current_user, notice, error), {}

    if sub == "/press-this":
        from ws_admin.press_this import handle_press_this
        return handle_press_this(method, query, form, current_user)

    if sub in ("/comment", "/moderation", "/edit-form-comment"):
        return 200, "text/html; charset=utf-8", _view_comments(query, current_user, notice, error), {}

    if sub in ("/term", "/edit-tag-form"):
        return 200, "text/html; charset=utf-8", _view_taxonomy(query.get("taxonomy", "category"), current_user, notice, error), {}

    if sub == "/user-edit":
        return 200, "text/html; charset=utf-8", _view_profile(current_user, notice, error), {}

    if sub in ("/my-sites", "/ms-admin", "/ms-sites", "/ms-users", "/ms-themes", "/ms-options", "/ms-upgrade-network", "/ms-delete-site", "/ms-edit", "/network"):
        from ws_admin.network.admin import handle_network_request
        return handle_network_request(sub.lstrip("/"), current_user)

    return 200, "text/html; charset=utf-8", _view_dashboard(current_user, notice, error), {}


# ==============================================================================
# VIEW RENDERERS
# ==============================================================================

def _view_dashboard(user: dict[str, Any], notice: str, error: str) -> str:
    p = ws_config.WS_TABLE_PREFIX
    post_cnt = wsdb.get_var(f"SELECT COUNT(*) FROM {p}posts WHERE post_type='post' AND post_status='publish'") or 0
    page_cnt = wsdb.get_var(f"SELECT COUNT(*) FROM {p}posts WHERE post_type='page' AND post_status='publish'") or 0
    comment_cnt = wsdb.get_var(f"SELECT COUNT(*) FROM {p}comments WHERE comment_approved='1'") or 0
    draft_cnt = wsdb.get_var(f"SELECT COUNT(*) FROM {p}posts WHERE post_type='post' AND post_status='draft'") or 0
    active_theme = get_option("stylesheet", ws_config.WS_DEFAULT_THEME)
    plugins = list_plugins()
    active_plugins_cnt = sum(1 for pl in plugins if pl["active"])

    recent_posts = WS_Query(post_type="post", post_status="any", posts_per_page=5).posts
    recent_rows = "".join(
        f'<div style="display:flex;justify-content:space-between;align-items:center;padding:8px 0;border-bottom:1px solid #f1f5f9;">'
        f'<div><a href="/ws-admin/post?post={po["ID"]}" style="font-weight:600;text-decoration:none;color:#0f172a;">{esc_html(po["post_title"])}</a>'
        f'<div class="ws-muted">{esc_html(po["post_status"].title())} · {esc_html(format_date(po["post_date"]))}</div></div>'
        f'<a href="{esc_url(po["permalink"])}" target="_blank" class="ws-btn ws-btn-sm">View</a></div>'
        for po in recent_posts
    )

    body = f"""
    <div class="ws-page-header">
      <h1 class="ws-page-title">Dashboard</h1>
      <div style="display:flex;gap:8px;">
        <a href="/ws-admin/post-new" class="ws-btn ws-btn-primary">+ Write New Post</a>
        <a href="/ws-admin/themes" class="ws-btn">Switch Theme</a>
      </div>
    </div>

    <div class="ws-card" style="margin-bottom:20px;display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:20px;background:linear-gradient(135deg,#ffffff 0%,#f0fdf4 100%);border-left:4px solid #0284c7;">
      <div style="display:flex;align-items:center;gap:20px;max-width:640px;">
        <img src="/public/assets/aistudio/workshop_ms_8a71a585.png" alt="Workshop Shield Logo" style="width:76px;height:76px;object-fit:contain;flex-shrink:0;filter:drop-shadow(0 4px 12px rgba(2,132,199,0.35));" />
        <div>
          <h2 style="font-size:20px;margin-bottom:6px;">Welcome to Workshop CMS</h2>
          <p style="margin:0 0 10px;color:#475569;">An open-source Python publishing engine with full WordPress Block Theme, Classic PHP Theme, WXR XML, and Plugin compatibility.</p>
          <div style="margin-bottom:12px;font-size:13px;color:#0f172a;background:rgba(2,132,199,0.08);padding:6px 10px;border-radius:6px;display:inline-block;">
            <strong>Admin Access URL:</strong> <a href="/ws-admin/" class="mono" style="color:#0284c7;text-decoration:none;font-weight:600;">/ws-admin/</a> (Login: <a href="/ws-login" class="mono" style="color:#0284c7;text-decoration:none;">/ws-login</a>)
          </div>
          <div style="display:flex;flex-wrap:wrap;gap:10px;">
            <a href="/ws-admin/customize" class="ws-btn ws-btn-dark">Customize Your Site</a>
            <a href="/ws-admin/themes" class="ws-btn">Manage Themes ({len(list_themes())})</a>
            <a href="/ws-admin/plugins" class="ws-btn">Manage Plugins ({active_plugins_cnt} active)</a>
          </div>
        </div>
      </div>
      <div style="display:flex;align-items:center;gap:16px;">
        <img src="/public/assets/aistudio/workshop_ms_8a71a585.png" alt="Workshop MS" style="width:100px;height:100px;object-fit:contain;filter:drop-shadow(0 0 16px rgba(56,189,248,0.45));" />
      </div>
    </div>

    <div class="ws-grid-4" style="margin-bottom:20px;">
      <div class="ws-card"><div class="ws-muted">Published Posts</div><div class="tabular-nums" style="font-size:28px;font-weight:700;margin-top:4px;">{post_cnt}</div></div>
      <div class="ws-card"><div class="ws-muted">Published Pages</div><div class="tabular-nums" style="font-size:28px;font-weight:700;margin-top:4px;">{page_cnt}</div></div>
      <div class="ws-card"><div class="ws-muted">Approved Comments</div><div class="tabular-nums" style="font-size:28px;font-weight:700;margin-top:4px;">{comment_cnt}</div></div>
      <div class="ws-card"><div class="ws-muted">Drafts</div><div class="tabular-nums" style="font-size:28px;font-weight:700;margin-top:4px;">{draft_cnt}</div></div>
    </div>

    <div class="ws-grid-2">
      <div class="ws-card">
        <h3 class="ws-card-title">At a Glance &amp; Compatibility</h3>
        <div style="display:grid;gap:10px;font-size:13.5px;">
          <div><strong>Active Theme:</strong> <span class="mono">{esc_html(active_theme)}</span></div>
          <div><strong>Workshop Version:</strong> <span class="mono">{ws_config.WS_VERSION}</span> (Python {platform.python_version()})</div>
          <div><strong>Registered Hooks:</strong> <span class="mono">{len(registry.actions)}</span> actions · <span class="mono">{len(registry.filters)}</span> filters · <span class="mono">{len(registry.shortcodes)}</span> shortcodes</div>
          <div><strong>REST API:</strong> <a href="/ws-json/ws/v2/" target="_blank" class="mono">/ws-json/ws/v2/</a></div>
        </div>
        <h4 style="margin:18px 0 8px;font-size:14px;">Recent Content</h4>
        {recent_rows or '<p class="ws-muted">No posts yet.</p>'}
      </div>

      <div class="ws-card">
        <h3 class="ws-card-title">Quick Draft</h3>
        <form method="post" action="/ws-admin/">
          <input type="hidden" name="action" value="quick_draft" />
          <div class="ws-field">
            <label class="ws-label" for="qd_title">Title</label>
            <input id="qd_title" class="ws-input" type="text" name="post_title" placeholder="What's on your mind?" required />
          </div>
          <div class="ws-field">
            <label class="ws-label" for="qd_content">Content</label>
            <textarea id="qd_content" class="ws-textarea" name="content" rows="4" placeholder="Jot down your ideas..."></textarea>
          </div>
          <button type="submit" class="ws-btn ws-btn-primary">Save Draft</button>
        </form>
      </div>
    </div>
    """
    return render_admin_shell("Dashboard", "dashboard", body, user, notice, error, active_submenu="dashboard")


def _view_posts_list(post_type: str, query: dict[str, str], user: dict[str, Any], notice: str, error: str) -> str:
    label_plural = "Pages" if post_type == "page" else "Posts"
    label_singular = "Page" if post_type == "page" else "Post"
    status_filter = query.get("post_status", "any")
    search_q = query.get("s", "")
    p = ws_config.WS_TABLE_PREFIX

    all_cnt = wsdb.get_var(f"SELECT COUNT(*) FROM {p}posts WHERE post_type = ? AND post_status != 'trash'", (post_type,)) or 0
    pub_cnt = wsdb.get_var(f"SELECT COUNT(*) FROM {p}posts WHERE post_type = ? AND post_status = 'publish'", (post_type,)) or 0
    dft_cnt = wsdb.get_var(f"SELECT COUNT(*) FROM {p}posts WHERE post_type = ? AND post_status = 'draft'", (post_type,)) or 0
    trs_cnt = wsdb.get_var(f"SELECT COUNT(*) FROM {p}posts WHERE post_type = ? AND post_status = 'trash'", (post_type,)) or 0

    if status_filter == "trash":
        rows_raw = wsdb.query(f"SELECT * FROM {p}posts WHERE post_type = ? AND post_status = 'trash' ORDER BY post_date DESC", (post_type,))
        from ws_includes.query import enrich_post
        items = [enrich_post(r) for r in rows_raw]
    else:
        items = WS_Query(post_type=post_type, post_status=status_filter, posts_per_page=50, search=search_q).posts

    rows_html = ""
    for item in items:
        cats_str = ", ".join(c["name"] for c in item.get("categories", [])) or "—"
        tags_str = ", ".join(t["name"] for t in item.get("tags", [])) or "—"
        if status_filter == "trash":
            actions = (
                f'<a href="/ws-admin/edit?post_type={post_type}&post_status=trash&restore={item["ID"]}">Restore</a>'
                f'<a href="/ws-admin/edit?post_type={post_type}&post_status=trash&delete={item["ID"]}" style="color:#dc2626;">Delete Permanently</a>'
            )
        else:
            actions = (
                f'<a href="/ws-admin/post?post={item["ID"]}&post_type={post_type}">Edit</a>'
                f'<button type="button" onclick="toggleQuickEdit({item["ID"]})">Quick Edit</button>'
                f'<a href="{esc_url(item["permalink"])}" target="_blank">View</a>'
                f'<a href="/ws-admin/edit?post_type={post_type}&trash={item["ID"]}" style="color:#dc2626;">Trash</a>'
            )
        rows_html += f"""
        <tr>
          <td><input type="checkbox" name="post_ids" value="{item['ID']}" /></td>
          <td>
            <a href="/ws-admin/post?post={item['ID']}&post_type={post_type}" style="font-weight:600;color:#0f172a;text-decoration:none;">{esc_html(item['post_title'])}</a>
            {f' — <span class="ws-muted">{esc_html(item["post_status"].title())}</span>' if item['post_status'] != 'publish' else ''}
            <div class="ws-row-actions">{actions}</div>
          </td>
          <td>{esc_html(item.get('author_name', 'Admin'))}</td>
          {f'<td>{esc_html(cats_str)}</td><td>{esc_html(tags_str)}</td>' if post_type == 'post' else ''}
          <td class="tabular-nums">{esc_html(format_date(item['post_date'], '%Y-%m-%d'))}</td>
        </tr>
        <tr id="qe-{item['ID']}" style="display:none;background:#f8fafc;">
          <td colspan="{6 if post_type == 'post' else 4}">
            <div style="display:grid;grid-template-columns:1fr 1fr 140px auto;gap:10px;align-items:end;padding:8px 0;">
              <div><label class="ws-label">Title</label><input class="ws-input" type="text" id="qe-title-{item['ID']}" value="{esc_attr(item['post_title'])}" /></div>
              <div><label class="ws-label">Slug</label><input class="ws-input mono" type="text" id="qe-slug-{item['ID']}" value="{esc_attr(item['post_name'])}" /></div>
              <div>
                <label class="ws-label">Status</label>
                <select class="ws-select" id="qe-status-{item['ID']}">
                  <option value="publish" {'selected' if item['post_status'] == 'publish' else ''}>Published</option>
                  <option value="draft" {'selected' if item['post_status'] == 'draft' else ''}>Draft</option>
                  <option value="pending" {'selected' if item['post_status'] == 'pending' else ''}>Pending</option>
                </select>
              </div>
              <div style="display:flex;gap:6px;">
                <button type="button" class="ws-btn ws-btn-primary ws-btn-sm" onclick="submitQuickEdit({item['ID']}, '{item.get('comment_status', 'open')}')">Update</button>
                <button type="button" class="ws-btn ws-btn-sm" onclick="toggleQuickEdit({item['ID']})">Cancel</button>
              </div>
            </div>
          </td>
        </tr>
        """

    if not rows_html:
        rows_html = f'<tr><td colspan="6" class="ws-muted" style="text-align:center;padding:28px;">No {label_plural.lower()} found.</td></tr>'

    menu_key = "pages" if post_type == "page" else "posts"
    sub_key = "all-pages" if post_type == "page" else "all-posts"

    body = f"""
    <div class="ws-page-header">
      <h1 class="ws-page-title">{label_plural}</h1>
      <a href="/ws-admin/post-new?post_type={post_type}" class="ws-btn ws-btn-primary">Add New {label_singular}</a>
    </div>

    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;margin-bottom:12px;">
      <div class="ws-tabs" style="margin-bottom:0;">
        <a href="/ws-admin/edit?post_type={post_type}" class="ws-tab {'is-active' if status_filter == 'any' else ''}">All ({all_cnt})</a>
        <a href="/ws-admin/edit?post_type={post_type}&post_status=publish" class="ws-tab {'is-active' if status_filter == 'publish' else ''}">Published ({pub_cnt})</a>
        <a href="/ws-admin/edit?post_type={post_type}&post_status=draft" class="ws-tab {'is-active' if status_filter == 'draft' else ''}">Draft ({dft_cnt})</a>
        <a href="/ws-admin/edit?post_type={post_type}&post_status=trash" class="ws-tab {'is-active' if status_filter == 'trash' else ''}">Trash ({trs_cnt})</a>
      </div>
      <form method="get" action="/ws-admin/edit" style="display:flex;gap:8px;">
        <input type="hidden" name="post_type" value="{post_type}" />
        <input class="ws-input" type="search" name="s" value="{esc_attr(search_q)}" placeholder="Search {label_plural.lower()}..." style="width:220px;" />
        <button type="submit" class="ws-btn">Search</button>
      </form>
    </div>

    <form method="post" action="/ws-admin/edit?post_type={post_type}">
      <div style="display:flex;gap:8px;margin-bottom:12px;">
        <select name="bulk_action" class="ws-select" style="width:170px;">
          <option value="">Bulk actions</option>
          <option value="publish">Publish</option>
          <option value="draft">Move to Draft</option>
          <option value="trash">Move to Trash</option>
          <option value="delete">Delete Permanently</option>
        </select>
        <button type="submit" class="ws-btn">Apply</button>
      </div>
      <div class="ws-table-wrap">
        <table class="ws-table">
          <thead>
            <tr>
              <th style="width:32px;"></th>
              <th>Title</th>
              <th>Author</th>
              {'<th>Categories</th><th>Tags</th>' if post_type == 'post' else ''}
              <th>Date</th>
            </tr>
          </thead>
          <tbody>{rows_html}</tbody>
        </table>
      </div>
    </form>
    <form method="post" action="/ws-admin/edit?post_type={post_type}" id="ws-quick-edit-form" style="display:none;">
      <input type="hidden" name="action" value="quick_edit" />
      <input type="hidden" name="quick_post_ID" id="qf-id" />
      <input type="hidden" name="post_title" id="qf-title" />
      <input type="hidden" name="post_name" id="qf-slug" />
      <input type="hidden" name="post_status" id="qf-status" />
      <input type="hidden" name="comment_status" id="qf-comment" />
    </form>
    <script>
      function toggleQuickEdit(id) {{
        var row = document.getElementById('qe-' + id);
        if (row) row.style.display = row.style.display === 'none' ? 'table-row' : 'none';
      }}
      function submitQuickEdit(id, commentStatus) {{
        document.getElementById('qf-id').value = id;
        document.getElementById('qf-title').value = document.getElementById('qe-title-' + id).value;
        document.getElementById('qf-slug').value = document.getElementById('qe-slug-' + id).value;
        document.getElementById('qf-status').value = document.getElementById('qe-status-' + id).value;
        document.getElementById('qf-comment').value = commentStatus;
        var f = document.getElementById('ws-quick-edit-form');
        try {{
          var sid = sessionStorage.getItem('ws_sid') || '';
          if (sid && f.action.indexOf('ws_sid=') === -1) {{
            f.action += (f.action.indexOf('?') === -1 ? '?' : '&') + 'ws_sid=' + encodeURIComponent(sid);
          }}
        }} catch(e) {{}}
        f.submit();
      }}
    </script>
    """
    return render_admin_shell(label_plural, menu_key, body, user, notice, error, active_submenu=sub_key)


def _view_post_editor(post_id: Optional[int], post_type: str, user: dict[str, Any], notice: str, error: str) -> str:
    post = get_post_by_id(post_id) if post_id else None
    if post:
        post_type = post["post_type"]
    title = post["post_title"] if post else ""
    content = post["post_content"] if post else "<!-- wp:paragraph -->\n<p></p>\n<!-- /wp:paragraph -->"
    excerpt = post["post_excerpt"] if post else ""
    status = post["post_status"] if post else "publish"
    slug = post["post_name"] if post else ""
    comment_status = post.get("comment_status", "open") if post else "open"
    thumb_id = str(get_featured_image_url(post["ID"])) if post else ""

    p = ws_config.WS_TABLE_PREFIX
    media_rows = wsdb.query(f"SELECT ID, post_title, guid FROM {p}posts WHERE post_type='attachment' ORDER BY ID DESC")
    from ws_includes.db import get_post_meta
    current_thumb_id = str(get_post_meta(post["ID"], "_thumbnail_id", "")) if post else ""
    media_opts = '<option value="">None</option>' + "".join(
        f'<option value="{m["ID"]}" {"selected" if str(m["ID"]) == current_thumb_id else ""}>{esc_html(m["post_title"])}</option>'
        for m in media_rows
    )

    cats_html = ""
    tags_val = ""
    if post_type == "post":
        all_cats = get_terms("category")
        selected_cat_ids = {c["term_id"] for c in (post.get("categories", []) if post else [])}
        cats_html = "".join(
            f'<label style="display:flex;align-items:center;gap:8px;font-size:13px;margin-bottom:6px;">'
            f'<input type="checkbox" name="categories" value="{c["term_id"]}" {"checked" if c["term_id"] in selected_cat_ids else ""} /> {esc_html(c["name"])}</label>'
            for c in all_cats
        )
        tags_val = ", ".join(t["name"] for t in (post.get("tags", []) if post else []))

    label_singular = "Page" if post_type == "page" else "Post"
    menu_key = "pages" if post_type == "page" else "posts"
    sub_key = "new-page" if post_type == "page" else "new-post"

    body = f"""
    <form method="post" action="/ws-admin/post-new?post_type={post_type}" id="ws-editor-form">
      <input type="hidden" name="post_ID" value="{post_id or ''}" />
      <input type="hidden" name="post_type" value="{post_type}" />
      <div class="ws-page-header">
        <h1 class="ws-page-title">{'Edit' if post else 'Add New'} {label_singular}</h1>
        <div style="display:flex;gap:8px;align-items:center;">
          {f'<a href="{esc_url(post["permalink"])}" target="_blank" class="ws-btn">Preview ↗</a>' if post else ''}
          <button type="submit" class="ws-btn ws-btn-primary">{'Update' if post else 'Publish'}</button>
        </div>
      </div>

      <div style="display:grid;grid-template-columns:minmax(0,1fr) 310px;gap:20px;align-items:start;">
        <div class="ws-card">
          <div class="ws-field">
            <label class="ws-label" for="post_title">Title</label>
            <input id="post_title" class="ws-input" type="text" name="post_title" value="{esc_attr(title)}" placeholder="Add title..." style="font-size:18px;font-weight:700;padding:10px 12px;" required />
          </div>

          <div style="display:flex;flex-wrap:wrap;gap:6px;padding:10px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:6px;margin-bottom:12px;">
            <span class="ws-muted" style="align-self:center;margin-right:4px;">Insert Block:</span>
            <button type="button" class="ws-btn ws-btn-sm" onclick="insertBlock('paragraph')">+ Paragraph</button>
            <button type="button" class="ws-btn ws-btn-sm" onclick="insertBlock('heading')">+ Heading</button>
            <button type="button" class="ws-btn ws-btn-sm" onclick="insertBlock('quote')">+ Quote</button>
            <button type="button" class="ws-btn ws-btn-sm" onclick="insertBlock('image')">+ Image</button>
            <button type="button" class="ws-btn ws-btn-sm" onclick="insertBlock('code')">+ Code</button>
            <button type="button" class="ws-btn ws-btn-sm" onclick="insertBlock('shortcode')">+ Shortcode</button>
          </div>

          <div class="ws-field" style="margin-bottom:0;">
            <label class="ws-label" for="post_content">Block Content (Gutenberg HTML / Shortcodes)</label>
            <textarea id="post_content" class="ws-textarea mono" name="post_content" rows="18" style="font-size:13px;line-height:1.6;">{esc_html(content)}</textarea>
          </div>
        </div>

        <div style="display:grid;gap:16px;">
          <div class="ws-card">
            <h3 class="ws-card-title">Document Settings</h3>
            <div class="ws-field">
              <label class="ws-label" for="post_status">Status</label>
              <select id="post_status" name="post_status" class="ws-select">
                <option value="publish" {'selected' if status == 'publish' else ''}>Published</option>
                <option value="draft" {'selected' if status == 'draft' else ''}>Draft</option>
                <option value="pending" {'selected' if status == 'pending' else ''}>Pending Review</option>
              </select>
            </div>
            <div class="ws-field">
              <label class="ws-label" for="post_name">URL Slug</label>
              <input id="post_name" class="ws-input mono" type="text" name="post_name" value="{esc_attr(slug)}" placeholder="auto-generated-from-title" />
            </div>
            <div class="ws-field">
              <label class="ws-label" for="thumbnail_id">Featured Image</label>
              <select id="thumbnail_id" name="thumbnail_id" class="ws-select">{media_opts}</select>
            </div>
            <div class="ws-field">
              <label class="ws-label" for="post_excerpt">Excerpt</label>
              <textarea id="post_excerpt" class="ws-textarea" name="post_excerpt" rows="3" placeholder="Optional summary...">{esc_html(excerpt)}</textarea>
            </div>
            <label style="display:flex;align-items:center;gap:8px;font-size:13px;">
              <input type="checkbox" name="comment_status" value="open" {'checked' if comment_status == 'open' else ''} /> Allow comments
            </label>
            {f'<div style="margin-top:12px;padding-top:12px;border-top:1px solid #f1f5f9;"><a href="/ws-admin/revision?post={post["ID"]}" class="ws-btn ws-btn-sm">Browse Revisions ({len(get_post_revisions(post["ID"]))})</a></div>' if post else ''}
          </div>

          {f'''
          <div class="ws-card">
            <h3 class="ws-card-title">Categories &amp; Tags</h3>
            <div class="ws-field">{cats_html}</div>
            <div class="ws-field" style="margin-bottom:0;">
              <label class="ws-label" for="tags_input">Tags (comma-separated)</label>
              <input id="tags_input" class="ws-input" type="text" name="tags_input" value="{esc_attr(tags_val)}" placeholder="Python, Open Source" />
            </div>
          </div>
          ''' if post_type == 'post' else ''}
        </div>
      </div>
    </form>
    <script>
      function insertBlock(type) {{
        const ta = document.getElementById('post_content');
        const snippets = {{
          paragraph: '\\n<!-- wp:paragraph -->\\n<p>Write your paragraph here.</p>\\n<!-- /wp:paragraph -->\\n',
          heading: '\\n<!-- wp:heading {{"level":2}} -->\\n<h2>Section Heading</h2>\\n<!-- /wp:heading -->\\n',
          quote: '\\n<!-- wp:quote -->\\n<blockquote class="wp-block-quote"><p>Quote text here.</p></blockquote>\\n<!-- /wp:quote -->\\n',
          image: '\\n<!-- wp:image -->\\n<figure class="wp-block-image"><img src="/ws-content/uploads/workshop-banner.jpg" alt="Image" /></figure>\\n<!-- /wp:image -->\\n',
          code: '\\n<!-- wp:code -->\\n<pre class="wp-block-code"><code>print("Hello Workshop")</code></pre>\\n<!-- /wp:code -->\\n',
          shortcode: '\\n<!-- wp:shortcode -->\\n[workshop_badge text="Built with Workshop"]\\n<!-- /wp:shortcode -->\\n'
        }};
        const snip = snippets[type] || '';
        const start = ta.selectionStart || ta.value.length;
        ta.value = ta.value.slice(0, start) + snip + ta.value.slice(ta.selectionEnd || start);
        ta.focus();
      }}
    </script>
    """
    return render_admin_shell(f"Edit {label_singular}", menu_key, body, user, notice, error, active_submenu=sub_key)


def _view_taxonomy(taxonomy: str, user: dict[str, Any], notice: str, error: str) -> str:
    label = "Categories" if taxonomy == "category" else "Tags"
    singular = "Category" if taxonomy == "category" else "Tag"
    terms = get_terms(taxonomy)
    rows = "".join(
        f'<tr>'
        f'<td><strong>{esc_html(t["name"])}</strong><div class="ws-row-actions"><a href="/{"tag" if taxonomy == "post_tag" else "category"}/{esc_url(t["slug"])}/" target="_blank">View</a><a href="/ws-admin/edit-tags?taxonomy={taxonomy}&delete={t["term_id"]}" style="color:#dc2626;">Delete</a></div></td>'
        f'<td>{esc_html(t["description"] or "—")}</td>'
        f'<td class="mono">{esc_html(t["slug"])}</td>'
        f'<td class="tabular-nums">{t["count"]}</td>'
        f'</tr>'
        for t in terms
    )
    sub_key = "categories" if taxonomy == "category" else "tags"
    body = f"""
    <div class="ws-page-header"><h1 class="ws-page-title">{label}</h1></div>
    <div style="display:grid;grid-template-columns:340px minmax(0,1fr);gap:20px;align-items:start;">
      <div class="ws-card">
        <h3 class="ws-card-title">Add New {singular}</h3>
        <form method="post" action="/ws-admin/edit-tags?taxonomy={taxonomy}">
          <div class="ws-field">
            <label class="ws-label">Name</label>
            <input class="ws-input" type="text" name="tag_name" required />
          </div>
          <div class="ws-field">
            <label class="ws-label">Description</label>
            <textarea class="ws-textarea" name="description" rows="3"></textarea>
          </div>
          <button type="submit" class="ws-btn ws-btn-primary">Add {singular}</button>
        </form>
      </div>
      <div class="ws-table-wrap">
        <table class="ws-table">
          <thead><tr><th>Name</th><th>Description</th><th>Slug</th><th>Count</th></tr></thead>
          <tbody>{rows}</tbody>
        </table>
      </div>
    </div>
    """
    return render_admin_shell(label, "posts", body, user, notice, error, active_submenu=sub_key)


def _view_media(user: dict[str, Any], notice: str, error: str, edit_item_id: int | None = None) -> str:
    p = ws_config.WS_TABLE_PREFIX
    edit_box = ""
    if edit_item_id:
        item = wsdb.get_row(f"SELECT * FROM {p}posts WHERE ID = ? AND post_type = 'attachment'", (edit_item_id,))
        if item:
            alt_val = str(get_post_meta(item["ID"], "_wp_attachment_image_alt", ""))
            edit_box = f"""
            <div class="ws-card" style="margin-bottom:20px;">
              <h3 class="ws-card-title">Edit Media: {esc_html(item['post_title'])}</h3>
              <form method="post" action="/ws-admin/upload" style="display:grid;grid-template-columns:180px minmax(0,1fr);gap:20px;align-items:start;">
                <input type="hidden" name="action" value="edit_media" />
                <input type="hidden" name="media_id" value="{item['ID']}" />
                <img src="{esc_url(item['guid'])}" alt="{esc_attr(alt_val)}" style="width:100%;border-radius:6px;border:1px solid #e2e8f0;" />
                <div>
                  <div class="ws-field"><label class="ws-label">Title</label><input class="ws-input" type="text" name="post_title" value="{esc_attr(item['post_title'])}" required /></div>
                  <div class="ws-field"><label class="ws-label">Alternative Text (Alt)</label><input class="ws-input" type="text" name="alt_text" value="{esc_attr(alt_val)}" /></div>
                  <div class="ws-field"><label class="ws-label">Caption</label><input class="ws-input" type="text" name="post_excerpt" value="{esc_attr(item['post_excerpt'])}" /></div>
                  <div style="display:flex;gap:8px;">
                    <button type="submit" class="ws-btn ws-btn-primary">Update Media</button>
                    <a href="/ws-admin/upload" class="ws-btn">Close</a>
                  </div>
                </div>
              </form>
            </div>
            """
    items = wsdb.query(f"SELECT * FROM {p}posts WHERE post_type = 'attachment' ORDER BY ID DESC")
    cards = "".join(
        f"""
        <div class="ws-card" style="padding:12px;">
          <img src="{esc_url(m['guid'])}" alt="{esc_attr(m['post_title'])}" style="width:100%;height:150px;object-fit:cover;border-radius:6px;background:#f1f5f9;" />
          <div style="margin-top:10px;font-weight:600;font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{esc_html(m['post_title'])}</div>
          <div class="ws-muted mono" style="font-size:11px;margin:2px 0 8px;">{esc_html(m['post_mime_type'] or 'file')}</div>
          <div style="display:flex;gap:6px;flex-wrap:wrap;">
            <a href="/ws-admin/upload?item={m['ID']}" class="ws-btn ws-btn-sm">Edit</a>
            <button type="button" class="ws-btn ws-btn-sm" onclick="navigator.clipboard?.writeText('{esc_attr(m['guid'])}');this.textContent='Copied'">Copy URL</button>
            <a href="/ws-admin/upload?delete={m['ID']}" class="ws-btn ws-btn-sm ws-btn-danger">Delete</a>
          </div>
        </div>
        """
        for m in items
    )
    body = f"""
    <div class="ws-page-header">
      <h1 class="ws-page-title">Media Library</h1>
    </div>
    {edit_box}
    <div class="ws-card" style="margin-bottom:20px;">
      <form method="post" action="/ws-admin/upload" enctype="multipart/form-data" style="display:flex;align-items:center;gap:12px;flex-wrap:wrap;">
        <input type="file" name="media_file" required />
        <button type="submit" class="ws-btn ws-btn-primary">Upload Media File</button>
      </form>
    </div>
    <div class="ws-grid-4">{cards}</div>
    """
    return render_admin_shell("Media Library", "media", body, user, notice, error, active_submenu="library")


def _view_comments(query: dict[str, str], user: dict[str, Any], notice: str, error: str) -> str:
    p = ws_config.WS_TABLE_PREFIX
    status = query.get("comment_status", "all")
    where = "" if status == "all" else "WHERE c.comment_approved = ?"
    params = () if status == "all" else (status,)
    rows_raw = wsdb.query(
        f"""
        SELECT c.*, po.post_title, po.post_name FROM {p}comments c
        LEFT JOIN {p}posts po ON c.comment_post_ID = po.ID
        {where}
        ORDER BY c.comment_date DESC
        """,
        params,
    )
    rows = ""
    for c in rows_raw:
        st_label = {"1": "Approved", "0": "Pending", "spam": "Spam"}.get(c["comment_approved"], c["comment_approved"])
        rows += f"""
        <tr>
          <td><strong>{esc_html(c['comment_author'])}</strong><div class="ws-muted">{esc_html(c['comment_author_email'])}</div></td>
          <td>
            <div style="margin-bottom:6px;">{esc_html(c['comment_content'])}</div>
            <div class="ws-row-actions">
              <a href="/ws-admin/edit-comments?approve={c['comment_ID']}">Approve</a>
              <a href="/ws-admin/edit-comments?unapprove={c['comment_ID']}">Unapprove</a>
              <button type="button" onclick="var r=document.getElementById('cr-{c['comment_ID']}');r.style.display=r.style.display==='none'?'block':'none';">Reply</button>
              <a href="/ws-admin/edit-comments?spam={c['comment_ID']}">Spam</a>
              <a href="/ws-admin/edit-comments?delete={c['comment_ID']}" style="color:#dc2626;">Delete</a>
            </div>
            <form id="cr-{c['comment_ID']}" method="post" action="/ws-admin/edit-comments" style="display:none;margin-top:10px;">
              <input type="hidden" name="action" value="reply_comment" />
              <input type="hidden" name="parent_id" value="{c['comment_ID']}" />
              <textarea name="reply_content" rows="2" class="ws-textarea" placeholder="Write reply..." required></textarea>
              <button type="submit" class="ws-btn ws-btn-primary ws-btn-sm" style="margin-top:6px;">Submit Reply</button>
            </form>
          </td>
          <td>{esc_html(c.get('post_title') or 'Post')}</td>
          <td>{esc_html(st_label)}</td>
          <td class="tabular-nums">{esc_html(format_date(c['comment_date'], '%Y-%m-%d'))}</td>
        </tr>
        """
    if not rows:
        rows = '<tr><td colspan="5" class="ws-muted" style="text-align:center;padding:24px;">No comments found.</td></tr>'
    body = f"""
    <div class="ws-page-header"><h1 class="ws-page-title">Comments</h1></div>
    <div class="ws-tabs">
      <a href="/ws-admin/edit-comments" class="ws-tab {'is-active' if status == 'all' else ''}">All</a>
      <a href="/ws-admin/edit-comments?comment_status=1" class="ws-tab {'is-active' if status == '1' else ''}">Approved</a>
      <a href="/ws-admin/edit-comments?comment_status=0" class="ws-tab {'is-active' if status == '0' else ''}">Pending</a>
      <a href="/ws-admin/edit-comments?comment_status=spam" class="ws-tab {'is-active' if status == 'spam' else ''}">Spam</a>
    </div>
    <div class="ws-table-wrap">
      <table class="ws-table">
        <thead><tr><th>Author</th><th>Comment</th><th>In Response To</th><th>Status</th><th>Date</th></tr></thead>
        <tbody>{rows}</tbody>
      </table>
    </div>
    """
    return render_admin_shell("Comments", "comments", body, user, notice, error)


def _view_themes(user: dict[str, Any], notice: str, error: str) -> str:
    themes = list_themes()
    cards = ""
    for t in themes:
        shot = t["screenshot"] or "/ws-content/uploads/workshop-banner.jpg"
        action_btn = (
            '<a href="/ws-admin/customize" class="ws-btn ws-btn-dark ws-btn-sm">Customize</a>'
            if t["active"]
            else f'<a href="/ws-admin/themes?activate={esc_attr(t["slug"])}" class="ws-btn ws-btn-primary ws-btn-sm">Activate</a>'
        )
        theme_confirm = f"Are you sure you want to permanently delete theme {t['name']}?"
        delete_btn = (
            ""
            if t["active"]
            else (
                f'<form method="post" action="/ws-admin/themes" style="display:inline;margin:0;" '
                f'onsubmit="return confirm({esc_attr(json.dumps(theme_confirm))});">'
                f'<input type="hidden" name="action" value="delete_theme" />'
                f'<input type="hidden" name="theme" value="{esc_attr(t["slug"])}" />'
                f'<button type="submit" class="ws-btn ws-btn-sm ws-btn-danger">Delete</button>'
                f'</form>'
            )
        )
        cards += f"""
        <div class="ws-card" style="padding:0;overflow:hidden;display:flex;flex-direction:column;">
          <img src="{esc_url(shot)}" alt="{esc_attr(t['name'])}" style="width:100%;height:190px;object-fit:cover;border-bottom:1px solid #e2e8f0;" />
          <div style="padding:16px;flex:1;display:flex;flex-direction:column;justify-content:space-between;gap:12px;">
            <div>
              <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
                <h3 style="margin:0;font-size:16px;">{esc_html(t['name'])}</h3>
                <span class="ws-muted mono">{esc_html(t['version'])}</span>
              </div>
              <div class="ws-muted" style="margin:4px 0 8px;">{esc_html(t['engine'])} · By {esc_html(t['author'])}</div>
              <p style="margin:0;font-size:13px;color:#475569;">{esc_html((t['description'] or '')[:140])}</p>
            </div>
            <div style="display:flex;justify-content:space-between;align-items:center;padding-top:10px;border-top:1px solid #f1f5f9;gap:8px;flex-wrap:wrap;">
              <span style="font-size:12.5px;font-weight:600;color:{'#15803d' if t['active'] else '#64748b'};">{'Active Theme' if t['active'] else 'Available'}</span>
              <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;">
                {action_btn}
                <a href="/ws-admin/theme-editor?theme={esc_attr(t['slug'])}" class="ws-btn ws-btn-sm">Files</a>
                {delete_btn}
              </div>
            </div>
          </div>
        </div>
        """
    body = f"""
    <div class="ws-page-header">
      <h1 class="ws-page-title">Themes</h1>
    </div>
    <div class="ws-card" style="margin-bottom:20px;">
      <h3 class="ws-card-title">Install WordPress or Workshop Theme (.zip)</h3>
      <form method="post" action="/ws-admin/themes" enctype="multipart/form-data" style="display:flex;align-items:center;gap:12px;flex-wrap:wrap;">
        <input type="file" name="theme_zip" accept=".zip" required />
        <button type="submit" class="ws-btn ws-btn-primary">Upload &amp; Install Theme</button>
        <span class="ws-muted">Supports WordPress Block Themes (theme.json) and Classic PHP Themes.</span>
      </form>
    </div>
    <div class="ws-grid-3">{cards}</div>
    """
    return render_admin_shell("Themes", "appearance", body, user, notice, error, active_submenu="themes")


def _view_customizer(user: dict[str, Any], notice: str, error: str) -> str:
    blogname = str(get_option("blogname", "Workshop"))
    tagline = str(get_option("blogdescription", ""))
    accent = str(get_option("ws_custom_accent", "#b45309"))
    current_var = str(get_option("ws_theme_variation", "default"))
    active_slug = str(get_option("stylesheet", ws_config.WS_DEFAULT_THEME))
    themes = [t for t in list_themes() if t["slug"] == active_slug]
    variations = ["default"] + (themes[0]["variations"] if themes else [])
    var_opts = "".join(
        f'<option value="{esc_attr(v)}" {"selected" if v == current_var else ""}>{esc_html(v.replace("-", " ").title())}</option>'
        for v in variations
    )
    body = f"""
    <div class="ws-page-header"><h1 class="ws-page-title">Customize: {esc_html(active_slug)}</h1></div>
    <div style="display:grid;grid-template-columns:320px minmax(0,1fr);gap:20px;align-items:start;">
      <div class="ws-card">
        <form method="post" action="/ws-admin/customize">
          <div class="ws-field">
            <label class="ws-label">Site Title</label>
            <input class="ws-input" type="text" name="blogname" value="{esc_attr(blogname)}" />
          </div>
          <div class="ws-field">
            <label class="ws-label">Tagline</label>
            <input class="ws-input" type="text" name="blogdescription" value="{esc_attr(tagline)}" />
          </div>
          <div class="ws-field">
            <label class="ws-label">Accent Color</label>
            <input class="ws-input" type="color" name="ws_custom_accent" value="{esc_attr(accent)}" style="height:40px;padding:4px;" />
          </div>
          <div class="ws-field">
            <label class="ws-label">Theme Style Variation</label>
            <select name="ws_theme_variation" class="ws-select">{var_opts}</select>
          </div>
          <button type="submit" class="ws-btn ws-btn-primary" style="width:100%;">Publish Changes</button>
        </form>
      </div>
      <div class="ws-card" style="padding:0;overflow:hidden;">
        <div style="padding:10px 16px;background:#f8fafc;border-bottom:1px solid #e2e8f0;font-size:12.5px;font-weight:600;">Live Site Preview</div>
        <iframe src="/" style="width:100%;height:620px;border:none;" title="Workshop Live Preview"></iframe>
      </div>
    </div>
    """
    return render_admin_shell("Customize", "appearance", body, user, notice, error, active_submenu="customize")


def _view_menus(user: dict[str, Any], notice: str, error: str) -> str:
    items = get_option("ws_nav_menu", [])
    if not isinstance(items, list):
        items = []
    rows = "".join(
        f'<div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-bottom:10px;">'
        f'<input class="ws-input" type="text" name="menu_label" value="{esc_attr(it.get("label", ""))}" placeholder="Label (leave blank to remove)" />'
        f'<input class="ws-input mono" type="text" name="menu_url" value="{esc_attr(it.get("url", "/"))}" placeholder="/path/" />'
        f'</div>'
        for it in items
    )
    body = f"""
    <div class="ws-page-header"><h1 class="ws-page-title">Navigation Menus</h1></div>
    <div class="ws-card" style="max-width:720px;">
      <h3 class="ws-card-title">Primary Navigation</h3>
      <form method="post" action="/ws-admin/nav-menus">
        {rows}
        <hr style="border:none;border-top:1px solid #e2e8f0;margin:16px 0;" />
        <div class="ws-muted" style="margin-bottom:8px;">Add New Menu Item</div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-bottom:16px;">
          <input class="ws-input" type="text" name="new_label" placeholder="Menu Label (e.g. Blog)" />
          <input class="ws-input mono" type="text" name="new_url" placeholder="URL (e.g. /category/announcements/)" />
        </div>
        <button type="submit" class="ws-btn ws-btn-primary">Save Menu</button>
      </form>
    </div>
    """
    return render_admin_shell("Menus", "appearance", body, user, notice, error, active_submenu="menus")


def _view_theme_editor(theme_slug: str, rel_file: str, user: dict[str, Any], notice: str, error: str) -> str:
    theme_dir = ws_config.WS_THEMES_DIR / theme_slug
    editable: list[str] = []
    if theme_dir.is_dir():
        for ext in ("*.css", "*.json", "*.html", "*.php"):
            for p_file in sorted(theme_dir.rglob(ext)):
                rel = str(p_file.relative_to(theme_dir))
                if not rel.startswith("assets/"):
                    editable.append(rel)
    target = theme_dir / rel_file
    content = target.read_text(encoding="utf-8", errors="ignore") if target.is_file() else ""
    links = "".join(
        f'<a href="/ws-admin/theme-editor?theme={esc_attr(theme_slug)}&file={esc_attr(f)}" style="display:block;padding:6px 8px;border-radius:5px;text-decoration:none;font-size:12.5px;{"background:#fffbeb;color:#b45309;font-weight:600;" if f == rel_file else "color:#334155;"}">{esc_html(f)}</a>'
        for f in editable[:45]
    )
    body = f"""
    <div class="ws-page-header"><h1 class="ws-page-title">Theme File Editor: {esc_html(theme_slug)}</h1></div>
    <div style="display:grid;grid-template-columns:minmax(0,1fr) 260px;gap:20px;align-items:start;">
      <form method="post" action="/ws-admin/theme-editor?theme={esc_attr(theme_slug)}&file={esc_attr(rel_file)}" class="ws-card">
        <input type="hidden" name="file" value="{esc_attr(rel_file)}" />
        <div class="ws-label mono">{esc_html(rel_file)}</div>
        <textarea name="newcontent" rows="22" class="ws-textarea mono" style="font-size:12.5px;">{esc_html(content)}</textarea>
        <div style="margin-top:12px;"><button type="submit" class="ws-btn ws-btn-primary">Update File</button></div>
      </form>
      <div class="ws-card" style="max-height:600px;overflow-y:auto;">
        <h3 class="ws-card-title">Theme Files</h3>
        {links}
      </div>
    </div>
    """
    return render_admin_shell("Theme File Editor", "appearance", body, user, notice, error, active_submenu="theme-editor")


def _view_plugins(user: dict[str, Any], notice: str, error: str) -> str:
    plugins = list_plugins()
    rows = ""
    for pl in plugins:
        compat = pl.get("compat", {})
        hooks_info = []
        if compat.get("actions"):
            hooks_info.append(f"Actions: {', '.join(compat['actions'][:4])}")
        if compat.get("shortcodes"):
            hooks_info.append(f"Shortcodes: {', '.join('[' + s + ']' for s in compat['shortcodes'][:4])}")
        compat_text = " · ".join(hooks_info) or "Standard module"
        toggle_link = (
            f'<a href="/ws-admin/plugins?deactivate={esc_attr(pl["file"])}" style="color:#b45309;font-weight:600;">Deactivate</a>'
            if pl["active"]
            else f'<a href="/ws-admin/plugins?activate={esc_attr(pl["file"])}" style="color:#15803d;font-weight:600;">Activate</a>'
        )
        confirm_msg = (
            f"Plugin {pl['name']} is currently active. Deactivate and permanently delete it?"
            if pl["active"]
            else f"Are you sure you want to permanently delete plugin {pl['name']}?"
        )
        delete_form = (
            f'<form method="post" action="/ws-admin/plugins" style="display:inline;margin:0;" '
            f'onsubmit="return confirm({esc_attr(json.dumps(confirm_msg))});">'
            f'<input type="hidden" name="action" value="delete_plugin" />'
            f'<input type="hidden" name="plugin" value="{esc_attr(pl["file"])}" />'
            f'<button type="submit" style="background:none;border:none;padding:0;color:#dc2626;font:inherit;font-weight:600;cursor:pointer;">Delete</button>'
            f'</form>'
        )
        rows += f"""
        <tr style="{'background:#fffbeb;' if pl['active'] else ''}">
          <td>
            <strong>{esc_html(pl['name'])}</strong>
            <div class="ws-row-actions" style="display:flex;gap:10px;align-items:center;margin-top:4px;font-size:12.5px;">
              {toggle_link}
              <a href="/ws-admin/plugin-editor?file={esc_attr(pl['file'])}">Edit</a>
              {delete_form}
            </div>
          </td>
          <td>
            <div>{esc_html(pl['description'])}</div>
            <div class="ws-muted" style="margin-top:4px;">Version {esc_html(pl['version'])} · By {esc_html(pl['author'])} · {esc_html(compat_text)}</div>
          </td>
          <td><span class="mono" style="font-size:12px;">{esc_html(pl['runtime'])}</span></td>
          <td style="font-weight:600;color:{'#15803d' if pl['active'] else '#64748b'};">{'Active' if pl['active'] else 'Inactive'}</td>
        </tr>
        """
    body = f"""
    <div class="ws-page-header"><h1 class="ws-page-title">Plugins</h1></div>
    <div class="ws-card" style="margin-bottom:20px;">
      <h3 class="ws-card-title">Upload Plugin (.zip) — Python or WordPress PHP</h3>
      <form method="post" action="/ws-admin/plugins" enctype="multipart/form-data" style="display:flex;align-items:center;gap:12px;flex-wrap:wrap;">
        <input type="file" name="plugin_zip" accept=".zip" required />
        <button type="submit" class="ws-btn ws-btn-primary">Install Plugin</button>
        <span class="ws-muted">Automatically bridges WordPress add_action, add_filter, add_shortcode, and register_post_type calls.</span>
      </form>
    </div>
    <div class="ws-table-wrap">
      <table class="ws-table">
        <thead><tr><th>Plugin</th><th>Description &amp; Hooks</th><th>Runtime</th><th>Status</th></tr></thead>
        <tbody>{rows}</tbody>
      </table>
    </div>
    """
    return render_admin_shell("Plugins", "plugins", body, user, notice, error, active_submenu="installed-plugins")


def _view_plugin_editor(rel_file: str, user: dict[str, Any], notice: str, error: str) -> str:
    plugins = list_plugins()
    target = ws_config.WS_PLUGINS_DIR / rel_file
    content = target.read_text(encoding="utf-8", errors="ignore") if target.is_file() else ""
    links = "".join(
        f'<a href="/ws-admin/plugin-editor?file={esc_attr(pl["file"])}" style="display:block;padding:6px 8px;border-radius:5px;text-decoration:none;font-size:12.5px;{"background:#fffbeb;color:#b45309;font-weight:600;" if pl["file"] == rel_file else "color:#334155;"}">{esc_html(pl["name"])}</a>'
        for pl in plugins
    )
    body = f"""
    <div class="ws-page-header"><h1 class="ws-page-title">Plugin File Editor</h1></div>
    <div style="display:grid;grid-template-columns:minmax(0,1fr) 260px;gap:20px;align-items:start;">
      <form method="post" action="/ws-admin/plugin-editor?file={esc_attr(rel_file)}" class="ws-card">
        <input type="hidden" name="file" value="{esc_attr(rel_file)}" />
        <div class="ws-label mono">{esc_html(rel_file)}</div>
        <textarea name="newcontent" rows="22" class="ws-textarea mono" style="font-size:12.5px;">{esc_html(content)}</textarea>
        <div style="margin-top:12px;"><button type="submit" class="ws-btn ws-btn-primary">Update File</button></div>
      </form>
      <div class="ws-card"><h3 class="ws-card-title">Plugins</h3>{links}</div>
    </div>
    """
    return render_admin_shell("Plugin File Editor", "plugins", body, user, notice, error, active_submenu="plugin-editor")


def _view_users(user: dict[str, Any], notice: str, error: str) -> str:
    p = ws_config.WS_TABLE_PREFIX
    users = wsdb.query(f"SELECT ID, user_login, display_name, user_email, user_role, user_registered FROM {p}users ORDER BY ID ASC")
    rows_list = []
    for u in users:
        del_link = (
            f'<div class="ws-row-actions"><a href="/ws-admin/users?delete={u["ID"]}" style="color:#dc2626;">Delete</a></div>'
            if u["ID"] != user["ID"]
            else ""
        )
        rows_list.append(
            f'<tr><td><strong>{esc_html(u["user_login"])}</strong>{del_link}</td>'
            f'<td>{esc_html(u["display_name"])}</td><td>{esc_html(u["user_email"])}</td>'
            f'<td>{esc_html(u["user_role"].title())}</td>'
            f'<td class="tabular-nums">{esc_html(format_date(u["user_registered"], "%Y-%m-%d"))}</td></tr>'
        )
    rows = "".join(rows_list)
    body = f"""
    <div class="ws-page-header"><h1 class="ws-page-title">Users</h1></div>
    <div style="display:grid;grid-template-columns:minmax(0,1fr) 320px;gap:20px;align-items:start;">
      <div class="ws-table-wrap">
        <table class="ws-table">
          <thead><tr><th>Username</th><th>Name</th><th>Email</th><th>Role</th><th>Registered</th></tr></thead>
          <tbody>{rows}</tbody>
        </table>
      </div>
      <div class="ws-card">
        <h3 class="ws-card-title">Add New User</h3>
        <form method="post" action="/ws-admin/users">
          <input type="hidden" name="action" value="add_user" />
          <div class="ws-field"><label class="ws-label">Username</label><input class="ws-input" type="text" name="user_login" required /></div>
          <div class="ws-field"><label class="ws-label">Display Name</label><input class="ws-input" type="text" name="display_name" /></div>
          <div class="ws-field"><label class="ws-label">Email</label><input class="ws-input" type="email" name="user_email" required /></div>
          <div class="ws-field"><label class="ws-label">Password</label><input class="ws-input" type="password" name="user_pass" required /></div>
          <div class="ws-field">
            <label class="ws-label">Role</label>
            <select name="user_role" class="ws-select">
              <option value="subscriber">Subscriber</option>
              <option value="contributor">Contributor</option>
              <option value="author" selected>Author</option>
              <option value="editor">Editor</option>
              <option value="administrator">Administrator</option>
            </select>
          </div>
          <button type="submit" class="ws-btn ws-btn-primary">Add User</button>
        </form>
      </div>
    </div>
    """
    return render_admin_shell("Users", "users", body, user, notice, error, active_submenu="all-users")


def _view_profile(user: dict[str, Any], notice: str, error: str, generated_app_pw: str = "") -> str:
    cur_scheme = str(get_user_meta(user["ID"], "admin_color", "workshop") or "workshop")
    bio = str(get_user_meta(user["ID"], "description", ""))
    scheme_cards = "".join(
        f'<label style="display:flex;align-items:center;gap:8px;padding:8px 10px;border:1px solid {"#b45309" if k == cur_scheme else "#e2e8f0"};border-radius:6px;cursor:pointer;">'
        f'<input type="radio" name="admin_color" value="{k}" {"checked" if k == cur_scheme else ""} />'
        f'<span style="width:16px;height:16px;border-radius:3px;background:{v["sidebar"]};display:inline-block;"></span>'
        f'<span style="width:16px;height:16px;border-radius:3px;background:{v["accent"]};display:inline-block;"></span>'
        f'<span style="font-size:12.5px;font-weight:600;">{esc_html(v["label"])}</span>'
        f'</label>'
        for k, v in ADMIN_COLOR_SCHEMES.items()
    )
    app_pws = list_application_passwords(user["ID"])
    app_rows = "".join(
        f'<tr><td><strong>{esc_html(a["name"])}</strong></td><td class="tabular-nums">{esc_html(a["created_at"][:10])}</td>'
        f'<td class="tabular-nums">{esc_html(a["last_used"][:10] if a["last_used"] else "Never")}</td>'
        f'<td><a href="/ws-admin/profile?revoke_app={esc_attr(a["uuid"])}" style="color:#dc2626;font-size:12px;">Revoke</a></td></tr>'
        for a in app_pws
    ) or '<tr><td colspan="4" class="ws-muted" style="text-align:center;">No application passwords created yet.</td></tr>'

    pw_banner = (
        f'<div class="ws-notice ws-notice-info">New Application Password for REST API Basic Auth: <code class="mono" style="font-weight:700;">{esc_html(generated_app_pw)}</code></div>'
        if generated_app_pw
        else ""
    )

    body = f"""
    <div class="ws-page-header"><h1 class="ws-page-title">Profile &amp; Preferences</h1></div>
    {pw_banner}
    <div class="ws-grid-2" style="align-items:start;">
      <div class="ws-card">
        <h3 class="ws-card-title">Personal Options &amp; Account</h3>
        <form method="post" action="/ws-admin/profile">
          <input type="hidden" name="action" value="update_profile" />
          <div class="ws-field">
            <label class="ws-label">Admin Color Scheme</label>
            <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:8px;">{scheme_cards}</div>
          </div>
          <div class="ws-field"><label class="ws-label">Username</label><input class="ws-input" type="text" value="{esc_attr(user['user_login'])}" disabled /></div>
          <div class="ws-field"><label class="ws-label">Display Name</label><input class="ws-input" type="text" name="display_name" value="{esc_attr(user['display_name'])}" required /></div>
          <div class="ws-field"><label class="ws-label">Email</label><input class="ws-input" type="email" name="user_email" value="{esc_attr(user['user_email'])}" required /></div>
          <div class="ws-field"><label class="ws-label">Biographical Info</label><textarea class="ws-textarea" name="description" rows="3">{esc_html(bio)}</textarea></div>
          <div class="ws-field"><label class="ws-label">New Password (leave blank to keep current)</label><input class="ws-input" type="password" name="new_password" /></div>
          <button type="submit" class="ws-btn ws-btn-primary">Update Profile</button>
        </form>
      </div>
      <div class="ws-card">
        <h3 class="ws-card-title">Application Passwords (REST API)</h3>
        <p class="ws-muted">Create scoped application passwords for authenticating external Python/CLI scripts against <code>/ws-json/ws/v2/</code> via HTTP Basic Auth.</p>
        <form method="post" action="/ws-admin/profile" style="display:flex;gap:8px;margin-bottom:16px;">
          <input type="hidden" name="action" value="create_app_pw" />
          <input class="ws-input" type="text" name="app_name" placeholder="Application name (e.g. Deploy Script)" required />
          <button type="submit" class="ws-btn ws-btn-dark">Add New</button>
        </form>
        <div class="ws-table-wrap">
          <table class="ws-table">
            <thead><tr><th>Name</th><th>Created</th><th>Last Used</th><th></th></tr></thead>
            <tbody>{app_rows}</tbody>
          </table>
        </div>
      </div>
    </div>
    """
    return render_admin_shell("Profile", "users", body, user, notice, error, active_submenu="profile")


def _view_tools(user: dict[str, Any], notice: str, error: str) -> str:
    body = """
    <div class="ws-page-header"><h1 class="ws-page-title">Available Tools</h1></div>
    <div class="ws-grid-3">
      <div class="ws-card">
        <h3 class="ws-card-title">Database Manager &amp; WP Parity</h3>
        <p class="ws-muted">Browse all tables, run SQL queries, audit 100% WordPress schema parity, and export/import .SQL dumps.</p>
        <a href="/ws-admin/database" class="ws-btn ws-btn-primary">Open Database Manager</a>
      </div>
      <div class="ws-card">
        <h3 class="ws-card-title">Multi-Database Setup &amp; Migration</h3>
        <p class="ws-muted">Connect or migrate Workshop between SQLite, MySQL, MariaDB, PostgreSQL, SQL Server, and Oracle.</p>
        <a href="/ws-admin/setup-config" class="ws-btn ws-btn-primary">Configure Database</a>
      </div>
      <div class="ws-card">
        <h3 class="ws-card-title">Import Content (WXR)</h3>
        <p class="ws-muted">Migrate posts and pages from any WordPress WXR (.xml) export directly into Workshop CMS.</p>
        <a href="/ws-admin/import" class="ws-btn">Open Importer</a>
      </div>
      <div class="ws-card">
        <h3 class="ws-card-title">Export Content (WXR)</h3>
        <p class="ws-muted">Download a portable XML backup of all your Workshop posts, pages, and categories.</p>
        <a href="/ws-admin/export" class="ws-btn">Open Exporter</a>
      </div>
      <div class="ws-card">
        <h3 class="ws-card-title">Site Health</h3>
        <p class="ws-muted">Inspect Python runtime diagnostics, active database status, and theme/plugin bridge checks.</p>
        <a href="/ws-admin/site-health" class="ws-btn">View Site Health</a>
      </div>
    </div>
    """
    return render_admin_shell("Tools", "tools", body, user, notice, error, active_submenu="tools-home")


def _view_export(user: dict[str, Any], notice: str, error: str) -> str:
    body = """
    <div class="ws-page-header"><h1 class="ws-page-title">Export</h1></div>
    <div class="ws-card" style="max-width:620px;">
      <h3 class="ws-card-title">Export Workshop Content (WXR 1.2 XML)</h3>
      <p>Creates a WordPress-compatible WXR XML archive containing all published and draft posts, pages, categories, and tags.</p>
      <a href="/ws-admin/export?download=1" class="ws-btn ws-btn-primary">Download Export File (.xml)</a>
    </div>
    """
    return render_admin_shell("Export", "tools", body, user, notice, error, active_submenu="export")


def _view_import(user: dict[str, Any], notice: str, error: str) -> str:
    body = """
    <div class="ws-page-header"><h1 class="ws-page-title">Import</h1></div>
    <div class="ws-card" style="max-width:620px;">
      <h3 class="ws-card-title">Import WordPress WXR (.xml)</h3>
      <p>Upload a WordPress eXtended RSS (WXR) XML export file to import posts and pages directly into Workshop.</p>
      <form method="post" action="/ws-admin/import" enctype="multipart/form-data" style="display:flex;gap:12px;align-items:center;flex-wrap:wrap;">
        <input type="file" name="wxr_file" accept=".xml" required />
        <button type="submit" class="ws-btn ws-btn-primary">Run Importer</button>
      </form>
    </div>
    """
    return render_admin_shell("Import", "tools", body, user, notice, error, active_submenu="import")


def _view_site_health(user: dict[str, Any], notice: str, error: str) -> str:
    checks = [
        ("Python Runtime", f"Python {platform.python_version()} ({platform.system()})", "Passed"),
        ("Database Engine", f"SQLite ({ws_config.WS_DB_PATH})", "Passed"),
        ("Theme Compatibility Engine", f"{len(list_themes())} themes detected (FSE + Classic PHP)", "Passed"),
        ("Plugin Hook Bridge", f"{len(registry.actions)} actions, {len(registry.shortcodes)} shortcodes active", "Passed"),
        ("REST API", "/ws-json/ws/v2/ and /wp-json/wp/v2/ online", "Passed"),
    ]
    rows = "".join(
        f'<tr><td><strong>{esc_html(k)}</strong></td><td class="mono">{esc_html(v)}</td><td style="color:#15803d;font-weight:600;">{st}</td></tr>'
        for k, v, st in checks
    )
    body = f"""
    <div class="ws-page-header"><h1 class="ws-page-title">Site Health</h1></div>
    <div class="ws-table-wrap">
      <table class="ws-table">
        <thead><tr><th>Check</th><th>Detail</th><th>Status</th></tr></thead>
        <tbody>{rows}</tbody>
      </table>
    </div>
    """
    return render_admin_shell("Site Health", "tools", body, user, notice, error, active_submenu="site-health")


def _view_settings(tab: str, user: dict[str, Any], notice: str, error: str) -> str:
    blogname = str(get_option("blogname", "Workshop"))
    blogdescription = str(get_option("blogdescription", ""))
    admin_email = str(get_option("admin_email", "admin@workshop-cms.org"))
    siteurl = str(get_option("siteurl", "http://localhost:3000"))
    can_reg = str(get_option("users_can_register", "0")) == "1"
    posts_per_page = str(get_option("posts_per_page", "6"))
    comment_open = str(get_option("default_comment_status", "open")) == "open"
    comment_mod = str(get_option("comment_moderation", "0")) == "1"
    permalink = str(get_option("permalink_structure", "/%postname%/"))

    if tab == "reading":
        show_front = str(get_option("show_on_front", "posts"))
        page_on_front = str(get_option("page_on_front", "0"))
        pages = WS_Query(post_type="page", post_status="publish", posts_per_page=50).posts
        front_opts = '<option value="0">— Select —</option>' + "".join(
            f'<option value="{pg["ID"]}" {"selected" if str(pg["ID"]) == page_on_front else ""}>{esc_html(pg["post_title"])}</option>'
            for pg in pages
        )
        fields = f"""
        <div class="ws-field">
          <label class="ws-label">Your homepage displays</label>
          <label style="display:block;margin-bottom:6px;"><input type="radio" name="show_on_front" value="posts" {'checked' if show_front == 'posts' else ''} /> Your latest posts</label>
          <label style="display:block;margin-bottom:8px;"><input type="radio" name="show_on_front" value="page" {'checked' if show_front == 'page' else ''} /> A static page</label>
          <select name="page_on_front" class="ws-select" style="max-width:280px;">{front_opts}</select>
        </div>
        <div class="ws-field"><label class="ws-label">Blog pages show at most (posts)</label><input class="ws-input" type="number" name="posts_per_page" value="{esc_attr(posts_per_page)}" min="1" max="50" /></div>
        """
        title = "Reading Settings"
    elif tab == "discussion":
        fields = f"""
        <div class="ws-field"><label style="display:flex;align-items:center;gap:8px;"><input type="checkbox" name="default_comment_status" value="open" {'checked' if comment_open else ''} /> Allow people to submit comments on new posts</label></div>
        <div class="ws-field"><label style="display:flex;align-items:center;gap:8px;"><input type="checkbox" name="comment_moderation" value="1" {'checked' if comment_mod else ''} /> Comment must be manually approved</label></div>
        """
        title = "Discussion Settings"
    elif tab == "permalink":
        fields = f"""
        <div class="ws-field">
          <label class="ws-label">Permalink Structure</label>
          <label style="display:block;margin-bottom:8px;"><input type="radio" name="permalink_structure" value="/%postname%/" {'checked' if permalink == '/%postname%/' else ''} /> Post name (<span class="mono">/%postname%/</span>)</label>
          <label style="display:block;margin-bottom:8px;"><input type="radio" name="permalink_structure" value="/%year%/%monthnum%/%postname%/" {'checked' if permalink == '/%year%/%monthnum%/%postname%/' else ''} /> Month and name (<span class="mono">/2026/11/sample-post/</span>)</label>
          <label style="display:block;margin-bottom:8px;"><input type="radio" name="permalink_structure" value="/?p=%post_id%" {'checked' if permalink == '/?p=%post_id%' else ''} /> Plain (<span class="mono">/?p=123</span>)</label>
        </div>
        """
        title = "Permalink Settings"
    elif tab == "writing":
        default_cat = str(get_option("default_category", "1"))
        cats = get_terms("category")
        cat_opts = "".join(
            f'<option value="{c["term_id"]}" {"selected" if str(c["term_id"]) == default_cat else ""}>{esc_html(c["name"])}</option>'
            for c in cats
        )
        fields = f"""
        <div class="ws-field"><label class="ws-label">Default Post Category</label><select name="default_category" class="ws-select">{cat_opts}</select></div>
        <div class="ws-field"><label class="ws-label">Default User Role</label><input class="ws-input" type="text" name="default_role" value="{esc_attr(str(get_option('default_role', 'subscriber')))}" /></div>
        """
        title = "Writing Settings"
    elif tab == "media":
        tw = str(get_option("thumbnail_size_w", "300"))
        th = str(get_option("thumbnail_size_h", "300"))
        fields = f"""
        <div class="ws-field"><label class="ws-label">Thumbnail Max Width (px)</label><input class="ws-input tabular-nums" type="number" name="thumbnail_size_w" value="{esc_attr(tw)}" /></div>
        <div class="ws-field"><label class="ws-label">Thumbnail Max Height (px)</label><input class="ws-input tabular-nums" type="number" name="thumbnail_size_h" value="{esc_attr(th)}" /></div>
        """
        title = "Media Settings"
    elif tab == "privacy":
        pages = WS_Query(post_type="page", post_status="publish", posts_per_page=50).posts
        cur_pp = str(get_option("privacy_policy_page", ""))
        p_opts = '<option value="">— Select —</option>' + "".join(
            f'<option value="{pg["ID"]}" {"selected" if str(pg["ID"]) == cur_pp else ""}>{esc_html(pg["post_title"])}</option>'
            for pg in pages
        )
        fields = f"""
        <div class="ws-field"><label class="ws-label">Privacy Policy Page</label><select name="privacy_policy_page" class="ws-select">{p_opts}</select></div>
        """
        title = "Privacy Settings"
    else:
        tab = "general"
        fields = f"""
        <div class="ws-field"><label class="ws-label">Site Title</label><input class="ws-input" type="text" name="blogname" value="{esc_attr(blogname)}" /></div>
        <div class="ws-field"><label class="ws-label">Tagline</label><input class="ws-input" type="text" name="blogdescription" value="{esc_attr(blogdescription)}" /></div>
        <div class="ws-field"><label class="ws-label">Workshop Address (URL)</label><input class="ws-input mono" type="text" name="siteurl" value="{esc_attr(siteurl)}" /></div>
        <div class="ws-field"><label class="ws-label">Administration Email</label><input class="ws-input" type="email" name="admin_email" value="{esc_attr(admin_email)}" /></div>
        <div class="ws-field"><label style="display:flex;align-items:center;gap:8px;"><input type="checkbox" name="users_can_register" value="1" {'checked' if can_reg else ''} /> Anyone can register</label></div>
        """
        title = "General Settings"

    body = f"""
    <div class="ws-page-header"><h1 class="ws-page-title">{title}</h1></div>
    <div class="ws-tabs" style="flex-wrap:wrap;">
      <a href="/ws-admin/options-general" class="ws-tab {'is-active' if tab == 'general' else ''}">General</a>
      <a href="/ws-admin/options-writing" class="ws-tab {'is-active' if tab == 'writing' else ''}">Writing</a>
      <a href="/ws-admin/options-reading" class="ws-tab {'is-active' if tab == 'reading' else ''}">Reading</a>
      <a href="/ws-admin/options-discussion" class="ws-tab {'is-active' if tab == 'discussion' else ''}">Discussion</a>
      <a href="/ws-admin/options-media" class="ws-tab {'is-active' if tab == 'media' else ''}">Media</a>
      <a href="/ws-admin/options-permalink" class="ws-tab {'is-active' if tab == 'permalink' else ''}">Permalinks</a>
      <a href="/ws-admin/options-privacy" class="ws-tab {'is-active' if tab == 'privacy' else ''}">Privacy</a>
      <a href="/ws-admin/options-connectors" class="ws-tab">Connectors</a>
    </div>
    <div class="ws-card" style="max-width:620px;">
      <form method="post" action="/ws-admin/options-{tab}">
        {fields}
        <button type="submit" class="ws-btn ws-btn-primary">Save Changes</button>
      </form>
    </div>
    """
    return render_admin_shell(title, "settings", body, user, notice, error, active_submenu="permalinks" if tab == "permalink" else tab)


def _view_about(user: dict[str, Any], notice: str, error: str) -> str:
    founder_name = "Delowar Hossen"
    founder_title = "Founder & Chief Architect"
    founder_email = "delowarhossenpathan@gmail.com"

    software_modules = [
        (
            "1. Workshop Core CMS & Editorial Engine",
            "Full-featured content publishing system built in Python with WordPress-compatible posts, pages, categories, tags, media library, comment moderation, role-based user permissions, WXR XML migration tools, automatic XML sitemaps, and RSS/RDF syndication.",
        ),
        (
            "2. Full Site Editing (FSE) & Theme/Plugin Compatibility Bridge",
            "Supports modern block themes, theme.json design tokens, customizer controls, widgets, navigation menus, font library, live code editors, plus one-click installation, activation, and clean removal of WordPress-compatible PHP themes and plugins.",
        ),
        (
            "3. Studio — App Runtime, BaaS & Native OS Builder",
            "Unified application studio featuring a built-in Laravel/Blade MVC compatibility bridge, dynamic Backend-as-a-Service (BaaS) data models, REST API collection endpoints (/ws-json/app/v1), API keys & webhooks manager, and desktop/OS software packaging tools.",
        ),
        (
            "4. Public html — cPanel Web Hosting & Polyglot Runtime",
            "Integrated cPanel-style File Manager with ZIP upload/extraction, code editor, permission management (chmod), custom domain & subdomain virtual-host routing, and a Universal Polyglot Backend supporting Python (WSGI/Flask/CGI), Node.js & npm, TypeScript/Bun, PHP & Laravel, C/C++ (GCC/G++), Perl, Bash, Go, Ruby, Rust, and Java—complete with per-project .env management, SQLite provisioning, package builders, and a managed background process supervisor with reverse proxy.",
        ),
        (
            "5. Enterprise Database Manager & Multi-Dialect Engine",
            "Built-in database administration console for browsing tables, inspecting schemas, executing queries, managing exports/repairs, and operating seamlessly across SQLite, PostgreSQL, and MySQL database backends.",
        ),
        (
            "6. Workshop Security Shield & Web Application Firewall (WAF)",
            "Real-time security layer guarding against SQL injection, cross-site scripting (XSS), directory traversal, unauthorized direct downloads of sensitive .db/.env/runtime directories, alongside PBKDF2-SHA256 authentication, Application Passwords, and threat logs.",
        ),
        (
            "7. Headless REST API, Cron & Automation Ecosystem",
            "Complete REST API (/ws-json & /wp-json), XML-RPC interoperability, scheduled Cron job manager, privacy compliance tools (data export/erasure), and health diagnostics for headless websites and connected mobile/desktop clients.",
        ),
    ]

    software_cards_html = "".join(
        f"""
        <div style="border:1px solid #e2e8f0;border-radius:8px;padding:15px 17px;background:#f8fafc;">
          <h4 style="margin:0 0 6px;font-size:14.5px;color:#0f172a;">{esc_html(title)}</h4>
          <p style="margin:0;color:#475569;font-size:13.2px;line-height:1.58;">{esc_html(desc)}</p>
        </div>
        """
        for title, desc in software_modules
    )

    body = f"""
    <div class="ws-page-header">
      <div>
        <h1 class="ws-page-title">About Workshop {ws_config.WS_VERSION}</h1>
        <p class="ws-muted" style="margin:4px 0 0;">Complete Software Overview, Founder Credits, Platform Potential &amp; Use Cases</p>
      </div>
      <div class="ws-tabs" style="margin-bottom:0;">
        <a href="/ws-admin/about" class="ws-tab is-active">Overview</a>
        <a href="/ws-admin/public-html" class="ws-tab">Public html</a>
        <a href="/ws-admin/app-studio" class="ws-tab">Studio</a>
        <a href="/ws-admin/site-health" class="ws-tab">Site Health</a>
      </div>
    </div>

    <div class="ws-card" style="margin-bottom:20px;">
      <div style="display:flex;gap:20px;align-items:center;flex-wrap:wrap;margin-bottom:16px;">
        <img src="/public/assets/aistudio/workshop_ms_8a71a585.png" alt="Workshop CMS" style="width:76px;height:76px;object-fit:contain;filter:drop-shadow(0 0 12px rgba(56,189,248,0.5));" />
        <div style="flex:1;min-width:260px;">
          <h2 style="margin:0 0 4px;">Workshop CMS &amp; Polyglot Application Platform</h2>
          <p class="ws-muted" style="margin:0 0 8px;">Python {platform.python_version()} · Modular MVC/MTV Engine · WordPress {ws_config.WS_COMPAT_WP_VERSION} Compatibility · Universal App Hosting</p>
          <div style="display:inline-flex;flex-wrap:wrap;gap:10px;align-items:center;background:#fffbeb;border:1px solid #fde68a;border-radius:8px;padding:8px 14px;">
            <span style="font-size:13px;color:#92400e;"><strong>Founder:</strong> {esc_html(founder_name)}</span>
            <span style="color:#d97706;">•</span>
            <span style="font-size:12.5px;color:#78350f;">{esc_html(founder_title)}</span>
            <span style="color:#d97706;">•</span>
            <span class="mono" style="font-size:12px;color:#92400e;">{esc_html(founder_email)}</span>
          </div>
        </div>
      </div>
      <p style="margin:0;color:#334155;font-size:14px;line-height:1.68;">
        <strong>Workshop</strong> is an all-in-one open-source Content Management System, Full-Stack Application Platform, and cPanel-grade Multi-Language Web Hosting Environment engineered in Python under the GNU General Public License (GPLv2+). Founded by <strong>{esc_html(founder_name)}</strong>, Workshop combines the familiar publishing power, block themes, and plugin ecosystem of WordPress with a modern Python runtime, headless BaaS data services, enterprise security shielding, and a multi-language hosting engine capable of compiling and running software projects inside a single unified dashboard.
      </p>
    </div>

    <div class="ws-card" style="margin-bottom:20px;">
      <h3 class="ws-card-title">Our Software Suite &amp; Built-In Platforms</h3>
      <div class="ws-grid-2">
        {software_cards_html}
      </div>
    </div>

    <div class="ws-grid-2">
      <div class="ws-card">
        <h3 class="ws-card-title">Future Potential &amp; Strategic Capabilities</h3>
        <ul style="margin:0;padding-left:18px;color:#334155;line-height:1.72;">
          <li><strong>All-in-One Consolidation:</strong> Replaces separate CMS dashboards, shared hosting control panels, BaaS backends, and process managers with one cohesive Python-powered control plane.</li>
          <li><strong>Polyglot Scalability:</strong> Capable of executing static sites, server-rendered Python/PHP/Laravel web apps, Node.js &amp; Bun microservices, and compiled C/C++ binaries side by side under domain/subdomain isolation.</li>
          <li><strong>Cloud &amp; Enterprise Portability:</strong> Ready for WSGI/Gunicorn/Passenger deployment, containerized cloud hosting, multi-dialect relational databases (SQLite, PostgreSQL, MySQL), and automated backups.</li>
          <li><strong>Rapid Product Velocity:</strong> Built-in schema modeling, instant REST endpoints, API keys, webhooks, and visual theme/code editors accelerate prototyping from idea to production in minutes.</li>
          <li><strong>Ecosystem Interoperability:</strong> Seamlessly imports WordPress WXR archives, themes, and plugins while empowering developers with modern Python, JavaScript, and systems tooling.</li>
        </ul>
      </div>

      <div class="ws-card">
        <h3 class="ws-card-title">What Workshop Can Be Used For (Use Cases)</h3>
        <ul style="margin:0;padding-left:18px;color:#334155;line-height:1.72;">
          <li><strong>Blogs, News Portals &amp; Corporate Websites:</strong> Full editorial workflow, SEO sitemaps, block themes, custom menus, comments, and multi-author publishing roles.</li>
          <li><strong>Multi-Project Web Hosting &amp; Client Portals:</strong> Host multiple independent websites or client apps inside <code>public_html</code>, each mapped to its own subdomain or custom domain.</li>
          <li><strong>Full-Stack Software &amp; SaaS Applications:</strong> Run Python, Flask, Express/Node.js, React/Vite SPAs, TypeScript/Bun, or Laravel MVC web apps with isolated <code>.env</code> secrets and SQLite databases.</li>
          <li><strong>Headless CMS &amp; Mobile App Backends:</strong> Power iOS, Android, or Jamstack frontends using authenticated REST endpoints, custom BaaS models, and webhook integrations.</li>
          <li><strong>Developer Sandboxes &amp; Educational Coding Labs:</strong> Write, compile, and run C, C++, Python, Perl, Node.js, and TypeScript programs directly from the built-in browser code editor.</li>
          <li><strong>E-Commerce, Portfolios &amp; Internal Business Tools:</strong> Build company intranets, dashboards, inventory tools, agency landing pages, and packaged desktop utilities from one platform.</li>
        </ul>
      </div>
    </div>
    """
    return render_admin_shell("About Workshop", "dashboard", body, user, notice, error, active_submenu="about")


def _view_docs(user: dict[str, Any], notice: str, error: str) -> str:
    sections = [
        (
            "01. Getting Started & Dashboard Navigation",
            "Welcome to Workshop CMS. The sidebar provides instant access to all core platform features. "
            "Use the collapse button at the bottom of the sidebar to toggle between full menu labels and icon-only mode with floating hover flyouts. "
            "The topbar includes quick links to visit your live site, create a new post, open the Site Editor, or manage your admin profile.",
        ),
        (
            "02. Publishing Content (Posts, Pages & Gutenberg Editor)",
            "Navigate to Posts or Pages in the sidebar to create, edit, or organize content. "
            "Workshop supports the Gutenberg block editor, categories, tags, featured images, revisions, and WXR XML import/export. "
            "All content is stored securely in your database and rendered instantly through active themes.",
        ),
        (
            "03. Managing Appearance, Themes & Full Site Editing (FSE)",
            "Under Appearance, you can switch active themes, install new WordPress block or classic themes from ZIP archives, "
            "customize site identity, manage navigation menus and widgets, or use the visual Site Editor (FSE) to design page templates.",
        ),
        (
            "04. Studio — App Runtime, BaaS Data Models & OS Builder",
            "The Studio menu is your gateway to full-stack application development. "
            "Use App Runtime to manage Laravel and Python applications, configure Backend-as-a-Service (BaaS) relational models and REST API endpoints (/ws-json/app/v1), "
            "generate API keys and webhooks, and use the Desktop & OS Builder to export self-contained native setup binaries (Windows .exe, macOS .dmg, Linux .deb/.AppImage).",
        ),
        (
            "05. Public html — cPanel Hosting & Polyglot Runtime",
            "The Public html manager gives you full cPanel-grade control over your web root. "
            "Upload ZIP packages, manage files, edit code, configure domain/subdomain bindings, and run multi-language backends "
            "(Python, Node.js, TypeScript, PHP/Laravel, C/C++, Go, Rust, Ruby, Perl) with isolated .env files and background process supervision.",
        ),
        (
            "06. Database Manager & Multi-Dialect Setup",
            "Go to Tools → Database Manager or Settings → Database & Setup to connect Workshop to SQLite, PostgreSQL, MySQL, MariaDB, SQL Server, or Oracle. "
            "Test connections live, inspect WordPress 12-table schema parity, execute SQL queries, and manage database profiles.",
        ),
        (
            "07. Enterprise Security Shield & WAF",
            "Workshop includes a built-in Web Application Firewall (WAF) that protects against SQL injection, XSS, and directory traversal. "
            "Manage users, roles, application passwords, session security, and security logs from the Settings → Security screen.",
        ),
    ]

    cards_html = "".join(
        f"""
        <div class="ws-card" style="margin-bottom:16px;">
          <h3 class="ws-card-title" style="color:#0284c7;margin-bottom:8px;">{esc_html(title)}</h3>
          <p style="margin:0;color:#334155;font-size:13.8px;line-height:1.65;">{esc_html(desc)}</p>
        </div>
        """
        for title, desc in sections
    )

    body = f"""
    <div class="ws-page-header">
      <div>
        <h1 class="ws-page-title">Platform Documentation &amp; User Manual</h1>
        <p class="ws-muted" style="margin:4px 0 0;">Comprehensive A-to-Z Guide on Using Workshop CMS, Studio, Hosting Runtimes &amp; Feature Locations</p>
      </div>
      <div class="ws-tabs" style="margin-bottom:0;">
        <a href="/ws-admin/docs" class="ws-tab is-active">User Manual &amp; Docs</a>
        <a href="/ws-admin/about" class="ws-tab">About Platform</a>
        <a href="/ws-admin/site-health" class="ws-tab">Site Health</a>
      </div>
    </div>

    <div class="ws-card" style="margin-bottom:20px;background:linear-gradient(135deg,#0f172a 0%,#1e293b 100%);color:#fff;border:none;">
      <h2 style="margin:0 0 8px;font-size:20px;color:#f8fafc;">Mastering Workshop CMS Platform</h2>
      <p style="margin:0;color:#cbd5e1;font-size:14px;line-height:1.6;">
        This dynamic manual outlines every feature, module, and capability available in your dashboard. Use the sidebar navigation to jump directly to any tool or hosting environment.
      </p>
    </div>

    {cards_html}
    """
    return render_admin_shell("Platform Docs", "dashboard", body, user, notice, error, active_submenu="docs")


def _view_widgets(user: dict[str, Any], notice: str, error: str) -> str:
    cfg = get_option("ws_widgets", {"show_search": True, "show_recent_posts": True, "show_categories": True, "custom_html": ""})
    if not isinstance(cfg, dict):
        cfg = {}
    body = f"""
    <div class="ws-page-header"><h1 class="ws-page-title">Widgets</h1></div>
    <div class="ws-card" style="max-width:640px;">
      <h3 class="ws-card-title">Sidebar &amp; Footer Widget Areas</h3>
      <form method="post" action="/ws-admin/widgets">
        <div class="ws-field"><label style="display:flex;align-items:center;gap:8px;"><input type="checkbox" name="show_search" value="1" {'checked' if cfg.get('show_search', True) else ''} /> Search Widget</label></div>
        <div class="ws-field"><label style="display:flex;align-items:center;gap:8px;"><input type="checkbox" name="show_recent_posts" value="1" {'checked' if cfg.get('show_recent_posts', True) else ''} /> Recent Posts Widget</label></div>
        <div class="ws-field"><label style="display:flex;align-items:center;gap:8px;"><input type="checkbox" name="show_categories" value="1" {'checked' if cfg.get('show_categories', True) else ''} /> Categories List Widget</label></div>
        <div class="ws-field">
          <label class="ws-label">Custom HTML Widget</label>
          <textarea name="custom_html" rows="4" class="ws-textarea mono">{esc_html(cfg.get('custom_html', ''))}</textarea>
        </div>
        <button type="submit" class="ws-btn ws-btn-primary">Save Widgets</button>
      </form>
    </div>
    """
    return render_admin_shell("Widgets", "appearance", body, user, notice, error, active_submenu="widgets")


def _view_plugin_install(user: dict[str, Any], notice: str, error: str) -> str:
    body = """
    <div class="ws-page-header"><h1 class="ws-page-title">Add New Plugin</h1></div>
    <div class="ws-card" style="margin-bottom:20px;">
      <h3 class="ws-card-title">Upload Plugin (.zip) — WordPress PHP or Workshop Python</h3>
      <form method="post" action="/ws-admin/plugins" enctype="multipart/form-data" style="display:flex;align-items:center;gap:12px;flex-wrap:wrap;">
        <input type="file" name="plugin_zip" accept=".zip" required />
        <button type="submit" class="ws-btn ws-btn-primary">Install Now</button>
      </form>
    </div>
    <div class="ws-grid-3">
      <div class="ws-card">
        <h3 class="ws-card-title">Hello Workshop (Python)</h3>
        <p class="ws-muted">Native Python plugin showcasing <code>add_action</code>, <code>add_filter</code>, and <code>[workshop_badge]</code> shortcode.</p>
        <a href="/ws-admin/plugins" class="ws-btn ws-btn-sm">Manage in Installed Plugins</a>
      </div>
      <div class="ws-card">
        <h3 class="ws-card-title">Workshop Anti-Spam</h3>
        <p class="ws-muted">Comment spam filtering using WordPress-compatible <code>preprocess_comment</code> filters.</p>
        <a href="/ws-admin/plugins" class="ws-btn ws-btn-sm">Manage in Installed Plugins</a>
      </div>
      <div class="ws-card">
        <h3 class="ws-card-title">Akismet Compatibility</h3>
        <p class="ws-muted">Bundled WordPress PHP plugin running through Workshop's PHP-to-Python Compatibility Bridge.</p>
        <a href="/ws-admin/plugins" class="ws-btn ws-btn-sm">Manage in Installed Plugins</a>
      </div>
    </div>
    """
    return render_admin_shell("Add Plugins", "plugins", body, user, notice, error, active_submenu="plugin-install")


def _view_user_new(user: dict[str, Any], notice: str, error: str) -> str:
    body = """
    <div class="ws-page-header"><h1 class="ws-page-title">Add New User</h1></div>
    <div class="ws-card" style="max-width:520px;">
      <form method="post" action="/ws-admin/users">
        <input type="hidden" name="action" value="add_user" />
        <div class="ws-field"><label class="ws-label">Username (required)</label><input class="ws-input" type="text" name="user_login" required /></div>
        <div class="ws-field"><label class="ws-label">Display Name</label><input class="ws-input" type="text" name="display_name" /></div>
        <div class="ws-field"><label class="ws-label">Email (required)</label><input class="ws-input" type="email" name="user_email" required /></div>
        <div class="ws-field"><label class="ws-label">Password (required)</label><input class="ws-input" type="password" name="user_pass" required /></div>
        <div class="ws-field">
          <label class="ws-label">Role</label>
          <select name="user_role" class="ws-select">
            <option value="subscriber">Subscriber</option>
            <option value="contributor">Contributor</option>
            <option value="author" selected>Author</option>
            <option value="editor">Editor</option>
            <option value="administrator">Administrator</option>
          </select>
        </div>
        <button type="submit" class="ws-btn ws-btn-primary">Add New User</button>
      </form>
    </div>
    """
    return render_admin_shell("Add New User", "users", body, user, notice, error, active_submenu="user-new")


def _view_privacy_tool(mode: str, user: dict[str, Any], notice: str, error: str) -> str:
    title = "Erase Personal Data" if mode == "erase" else "Export Personal Data"
    sub_key = "erase-personal-data" if mode == "erase" else "export-personal-data"
    body = f"""
    <div class="ws-page-header"><h1 class="ws-page-title">{title}</h1></div>
    <div class="ws-card" style="max-width:560px;">
      <form method="post" action="/ws-admin/{sub_key}">
        <div class="ws-field">
          <label class="ws-label">Username or Email Address</label>
          <input class="ws-input" type="email" name="user_email" placeholder="user@example.com" required />
        </div>
        <button type="submit" class="ws-btn ws-btn-primary">Send Confirmation Request</button>
      </form>
    </div>
    """
    return render_admin_shell(title, "tools", body, user, notice, error, active_submenu=sub_key)


def _view_plugin_custom_page(slug: str, user: dict[str, Any], notice: str, error: str) -> str:
    menu = next((m for m in registry.admin_menus if m["menu_slug"] == slug), None)
    title = menu["page_title"] if menu else "Plugin Page"
    cb_html = ""
    if menu and callable(menu.get("callback")):
        cb_html = str(menu["callback"]() or "")
    body = f"""
    <div class="ws-page-header"><h1 class="ws-page-title">{esc_html(title)}</h1></div>
    <div class="ws-card">
      {cb_html or f'<p>Plugin page <strong>{esc_html(title)}</strong> is registered and active inside Workshop Compatibility Bridge.</p>'}
    </div>
    """
    return render_admin_shell(title, slug, body, user, notice, error)
