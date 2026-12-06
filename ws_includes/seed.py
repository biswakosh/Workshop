"""
Workshop Initial Data Seeding (`ws_includes/seed.py`).
Seeds default admin user, options, navigation menu, media attachments, starter posts/pages, and comments.
"""

import json
import os

import ws_config
from ws_includes.auth import generate_strong_password, hash_password
from ws_includes.db import get_option, update_option, update_post_meta, wsdb
from ws_includes.formatting import now_iso
from ws_includes.query import create_or_get_term, set_post_terms


def seed_initial_data(
    admin_login: str = "admin",
    admin_password: str = "",
    admin_email: str = "admin@workshop-cms.org",
) -> None:
    p = ws_config.WS_TABLE_PREFIX
    user_count = wsdb.get_var(f"SELECT COUNT(*) FROM {p}users")
    if user_count and int(user_count) > 0:
        return

    now = now_iso()
    initial_admin_pw = (
        str(admin_password or "").strip()
        or os.environ.get("WS_INITIAL_ADMIN_PASSWORD", "").strip()
        or generate_strong_password(16)
    )
    initial_editor_pw = generate_strong_password(16)

    # 1. Administrator & Editor Accounts
    admin_id = wsdb.execute(
        f"""
        INSERT INTO {p}users (
            user_login, user_pass, user_nicename, user_email, user_url,
            user_registered, display_name, user_role, avatar_url
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            admin_login or "admin",
            hash_password(initial_admin_pw),
            (admin_login or "admin").lower(),
            admin_email or "admin@workshop-cms.org",
            "http://localhost:3000",
            now,
            "Workshop Admin",
            "administrator",
            "/ws-content/uploads/workshop-logo.jpg",
        ),
    )

    wsdb.execute(
        f"""
        INSERT INTO {p}users (
            user_login, user_pass, user_nicename, user_email, user_url,
            user_registered, display_name, user_role, avatar_url
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "editor",
            hash_password(initial_editor_pw),
            "editor",
            "editor@workshop-cms.org",
            "http://localhost:3000",
            now,
            "Editorial Lead",
            "editor",
            "",
        ),
    )

    # 2. Core Site Options
    defaults = {
        "siteurl": "http://localhost:3000",
        "home": "http://localhost:3000",
        "blogname": ws_config.WS_DEFAULT_SITE_TITLE,
        "blogdescription": ws_config.WS_DEFAULT_TAGLINE,
        "admin_email": admin_email or "admin@workshop-cms.org",
        "users_can_register": "0",
        "default_role": "subscriber",
        "ws_allow_remember_login": "1",
        "posts_per_page": "6",
        "show_on_front": "posts",
        "page_on_front": "0",
        "default_comment_status": "open",
        "comment_moderation": "0",
        "permalink_structure": "/%postname%/",
        "template": ws_config.WS_DEFAULT_THEME,
        "stylesheet": ws_config.WS_DEFAULT_THEME,
        "ws_theme_variation": "default",
        "ws_custom_accent": "#b45309",
        "ws_site_logo": "/ws-content/uploads/workshop-logo.jpg",
        "active_plugins": json.dumps(["hello-workshop.py", "workshop-antispam/workshop-antispam.php"]),
        "ws_nav_menu": json.dumps(
            [
                {"label": "Home", "url": "/"},
                {"label": "About", "url": "/about/"},
                {"label": "Documentation", "url": "/documentation/"},
                {"label": "Sample Page", "url": "/sample-page/"},
            ]
        ),
    }
    for k, v in defaults.items():
        if get_option(k) is None:
            update_option(k, v)

    # 3. Media Attachments
    media_items = [
        ("Workshop CMS Banner", "workshop-banner", "/ws-content/uploads/workshop-banner.jpg", "image/jpeg"),
        ("Workshop Brand Emblem", "workshop-logo", "/ws-content/uploads/workshop-logo.jpg", "image/jpeg"),
        ("Botanical Editorial Study", "botany-flowers", "/ws-content/uploads/botany-flowers.webp", "image/webp"),
        ("Classic Typewriter Desk", "typewriter", "/ws-content/uploads/typewriter.webp", "image/webp"),
        ("Open Editorial Book", "book-image", "/ws-content/uploads/book-image.webp", "image/webp"),
    ]
    media_ids = []
    for title, slug, guid, mime in media_items:
        mid = wsdb.execute(
            f"""
            INSERT INTO {p}posts (
                post_author, post_date, post_date_gmt, post_content, post_title,
                post_excerpt, post_status, post_name, post_modified, post_modified_gmt,
                guid, post_type, post_mime_type
            ) VALUES (?, ?, ?, '', ?, '', 'inherit', ?, ?, ?, ?, 'attachment', ?)
            """,
            (admin_id, now, now, title, slug, now, now, guid, mime),
        )
        media_ids.append(mid)

    # 4. Taxonomies
    cat_general = create_or_get_term("Announcements", "category", "Official Workshop CMS releases and architecture notes")
    cat_themes = create_or_get_term("Themes & Design", "category", "Full Site Editing block themes and classic theme guides")
    cat_plugins = create_or_get_term("Plugins & Hooks", "category", "Python plugins and WordPress compatibility layer")

    tag_python = create_or_get_term("Python", "post_tag")
    tag_cms = create_or_get_term("Open Source", "post_tag")
    tag_compat = create_or_get_term("WP Compatible", "post_tag")

    # 5. Initial Posts
    post1_content = """<!-- wp:paragraph -->
<p>Welcome to <strong>Workshop CMS</strong> — an open-source, Python-powered Content Management System crafted with a clean Django-style architecture and native compatibility for WordPress themes, block patterns, WXR exports, and plugins.</p>
<!-- /wp:paragraph -->

<!-- wp:heading {"level":2} -->
<h2>Built in Python, Familiar from Day One</h2>
<!-- /wp:heading -->

<!-- wp:paragraph -->
<p>Every subsystem in Workshop mirrors the workflows you already know: Posts, Pages, Media Library, Block Editor, Appearance &amp; Theme Switcher, Live Customizer, Plugins, Hooks (<code>add_action</code>, <code>add_filter</code>, <code>add_shortcode</code>), Users &amp; Roles, and WXR XML Import/Export.</p>
<!-- /wp:paragraph -->

<!-- wp:quote -->
<blockquote class="wp-block-quote"><p>Write your site in Python, install any WordPress block or classic theme, and publish with zero friction.</p></blockquote>
<!-- /wp:quote -->

<!-- wp:paragraph -->
<p>Visit the <a href="/ws-admin/">Workshop Admin Dashboard</a> to compose your first post, switch between <strong>Workshop Studio</strong>, <strong>Twenty Twenty-Five</strong>, and <strong>Twenty Twenty-Four</strong>, or upload your own theme and plugin ZIP packages.</p>
<!-- /wp:paragraph -->"""

    p1 = wsdb.execute(
        f"""
        INSERT INTO {p}posts (
            post_author, post_date, post_date_gmt, post_content, post_title,
            post_excerpt, post_status, post_name, post_modified, post_modified_gmt, post_type, comment_count
        ) VALUES (?, ?, ?, ?, ?, ?, 'publish', ?, ?, ?, 'post', 1)
        """,
        (
            admin_id,
            now,
            now,
            post1_content,
            "Hello Workshop! Open-Source Publishing in Python",
            "Introducing Workshop CMS: a Python-powered publishing engine with full WordPress theme and plugin compatibility.",
            "hello-workshop",
            now,
            now,
        ),
    )
    update_post_meta(p1, "_thumbnail_id", media_ids[0])
    set_post_terms(p1, [cat_general], "category")
    set_post_terms(p1, [tag_python, tag_cms, tag_compat], "post_tag")

    post2_content = """<!-- wp:paragraph -->
<p>Workshop includes a dual-engine theme renderer capable of running native Workshop themes alongside standard WordPress <strong>Full Site Editing (FSE) Block Themes</strong> (<code>theme.json</code>, <code>templates/*.html</code>, <code>parts/*.html</code>, <code>patterns/*.php</code>) as well as <strong>Classic PHP Themes</strong>.</p>
<!-- /wp:paragraph -->

<!-- wp:heading {"level":2} -->
<h2>Switch Themes Instantly</h2>
<!-- /wp:heading -->

<!-- wp:paragraph -->
<p>Open <strong>Appearance → Themes</strong> in Workshop Admin to preview and activate <em>Workshop Studio</em>, <em>Twenty Twenty-Five</em>, or <em>Twenty Twenty-Four</em> — or upload any <code>.zip</code> theme package directly.</p>
<!-- /wp:paragraph -->"""

    p2 = wsdb.execute(
        f"""
        INSERT INTO {p}posts (
            post_author, post_date, post_date_gmt, post_content, post_title,
            post_excerpt, post_status, post_name, post_modified, post_modified_gmt, post_type
        ) VALUES (?, ?, ?, ?, ?, ?, 'publish', ?, ?, ?, 'post')
        """,
        (
            admin_id,
            "2026-11-27 10:15:00",
            "2026-11-27 10:15:00",
            post2_content,
            "Running WordPress Themes & Block Patterns Natively in Python",
            "How Workshop parses theme.json, Gutenberg block templates, and classic PHP template tags inside a Python runtime.",
            "running-wordpress-themes-in-python",
            now,
            now,
        ),
    )
    update_post_meta(p2, "_thumbnail_id", media_ids[2])
    set_post_terms(p2, [cat_themes], "category")
    set_post_terms(p2, [tag_compat, tag_python], "post_tag")

    post3_content = """<!-- wp:paragraph -->
<p>Extend Workshop using either Python plugin modules or standard WordPress PHP plugins. The built-in <code>ws_compat</code> bridge translates hooks, filters, shortcodes, options, and admin menus cleanly.</p>
<!-- /wp:paragraph -->

<!-- wp:paragraph -->
<p>Try adding the shortcode <code>[workshop_badge text="Powered by Python"]</code> inside any post or page to see the shortcode hook pipeline in action:</p>
<!-- /wp:paragraph -->

<!-- wp:paragraph -->
<p>[workshop_badge text="Open Source Workshop CMS"]</p>
<!-- /wp:paragraph -->"""

    p3 = wsdb.execute(
        f"""
        INSERT INTO {p}posts (
            post_author, post_date, post_date_gmt, post_content, post_title,
            post_excerpt, post_status, post_name, post_modified, post_modified_gmt, post_type
        ) VALUES (?, ?, ?, ?, ?, ?, 'publish', ?, ?, ?, 'post')
        """,
        (
            admin_id,
            "2026-11-24 08:30:00",
            "2026-11-24 08:30:00",
            post3_content,
            "Extending Workshop with Plugins, Hooks & Shortcodes",
            "Build custom plugins in Python or drop in WordPress plugins with full support for actions, filters, and shortcodes.",
            "extending-workshop-with-plugins",
            now,
            now,
        ),
    )
    update_post_meta(p3, "_thumbnail_id", media_ids[3])
    set_post_terms(p3, [cat_plugins], "category")
    set_post_terms(p3, [tag_python, tag_compat], "post_tag")

    # 6. Initial Pages
    pages = [
        (
            "About",
            "about",
            """<!-- wp:paragraph -->
<p><strong>Workshop</strong> is a free, open-source Content Management System written in Python with a modular Django-inspired architecture. It is designed for publishers, developers, and studios who love WordPress's ecosystem of themes and plugins while preferring a clean Python codebase.</p>
<!-- /wp:paragraph -->
<!-- wp:heading {"level":2} -->
<h2>Core Architecture</h2>
<!-- /wp:heading -->
<!-- wp:paragraph -->
<p>Workshop organizes content into <code>ws_posts</code>, <code>ws_postmeta</code>, <code>ws_terms</code>, <code>ws_options</code>, <code>ws_comments</code>, and <code>ws_users</code>, paired with an extensible hook registry and REST API at <code>/ws-json/ws/v2/</code>.</p>
<!-- /wp:paragraph -->""",
        ),
        (
            "Documentation",
            "documentation",
            """<!-- wp:paragraph -->
<p>Welcome to the Workshop CMS Developer &amp; Publisher Documentation.</p>
<!-- /wp:paragraph -->
<!-- wp:heading {"level":2} -->
<h2>Quick Reference</h2>
<!-- /wp:heading -->
<!-- wp:paragraph -->
<p><strong>Admin Panel:</strong> <code>/ws-admin/</code> &nbsp;·&nbsp; <strong>REST API:</strong> <code>/ws-json/ws/v2/posts</code> &nbsp;·&nbsp; <strong>RSS Feed:</strong> <code>/feed/</code></p>
<!-- /wp:paragraph -->
<!-- wp:paragraph -->
<p><strong>Themes Directory:</strong> <code>ws-content/themes/</code> &nbsp;·&nbsp; <strong>Plugins Directory:</strong> <code>ws-content/plugins/</code></p>
<!-- /wp:paragraph -->""",
        ),
        (
            "Sample Page",
            "sample-page",
            """<!-- wp:paragraph -->
<p>This is an example page. Unlike blog posts, pages are suited for timeless content such as your About, Contact, or Documentation sections. You can edit or delete this page from <strong>Pages</strong> in the Workshop Dashboard.</p>
<!-- /wp:paragraph -->""",
        ),
    ]
    for title, slug, content in pages:
        wsdb.execute(
            f"""
            INSERT INTO {p}posts (
                post_author, post_date, post_date_gmt, post_content, post_title,
                post_excerpt, post_status, post_name, post_modified, post_modified_gmt, post_type
            ) VALUES (?, ?, ?, ?, ?, '', 'publish', ?, ?, ?, 'page')
            """,
            (admin_id, now, now, content, title, slug, now, now),
        )

    # 7. Sample Comment
    wsdb.execute(
        f"""
        INSERT INTO {p}comments (
            comment_post_ID, comment_author, comment_author_email, comment_author_url,
            comment_date, comment_content, comment_approved
        ) VALUES (?, ?, ?, ?, ?, ?, '1')
        """,
        (
            p1,
            "A Workshop Contributor",
            "contributor@workshop-cms.org",
            "http://localhost:3000",
            now,
            "Hi! This is a sample comment on your first Workshop post. You can moderate, reply to, or delete comments from the Comments screen in Workshop Admin.",
        ),
    )
