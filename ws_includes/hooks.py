"""
Workshop Hooks, Filters, Shortcodes, Custom Post Types, Enqueue & Cron Registry (`ws_includes/hooks.py`).
Supports both Workshop native (`ws_*`) and WordPress compatible (`wp_*`) hook names.
"""

import re
import time
from collections import defaultdict
from typing import Any, Callable

from ws_includes.db import get_option, update_option


class HookRegistry:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.actions: dict[str, list[tuple[int, Callable]]] = defaultdict(list)
        self.filters: dict[str, list[tuple[int, Callable]]] = defaultdict(list)
        self.shortcodes: dict[str, Callable] = {}
        self.post_types: dict[str, dict[str, Any]] = {
            "post": {"label": "Posts", "singular": "Post", "public": True},
            "page": {"label": "Pages", "singular": "Page", "public": True},
            "attachment": {"label": "Media", "singular": "Media", "public": False},
            "revision": {"label": "Revisions", "singular": "Revision", "public": False},
        }
        self.taxonomies: dict[str, dict[str, Any]] = {
            "category": {"label": "Categories", "singular": "Category", "object_type": ["post"]},
            "post_tag": {"label": "Tags", "singular": "Tag", "object_type": ["post"]},
        }
        self.enqueued_styles: list[dict[str, str]] = []
        self.enqueued_scripts: list[dict[str, str]] = []
        self.admin_menus: list[dict[str, Any]] = []
        self.admin_submenus: dict[str, list[dict[str, Any]]] = defaultdict(list)
        self.rest_routes: list[dict[str, Any]] = []
        self.theme_supports: dict[str, Any] = {
            "title-tag": True,
            "post-thumbnails": True,
            "html5": ["search-form", "comment-form", "comment-list", "gallery", "caption"],
            "custom-logo": True,
            "automatic-feed-links": True,
        }
        self.sidebars: list[dict[str, str]] = [
            {"id": "sidebar-1", "name": "Primary Sidebar"},
            {"id": "footer-1", "name": "Footer Widgets"},
        ]
        self.nav_menus: dict[str, str] = {"primary": "Primary Navigation"}


registry = HookRegistry()

_HOOK_ALIASES = {
    "wp_head": "ws_head",
    "ws_head": "wp_head",
    "wp_footer": "ws_footer",
    "ws_footer": "wp_footer",
    "wp_enqueue_scripts": "ws_enqueue_scripts",
    "ws_enqueue_scripts": "wp_enqueue_scripts",
    "admin_enqueue_scripts": "admin_enqueue_scripts",
    "the_content": "the_content",
    "the_title": "the_title",
    "init": "init",
    "admin_menu": "admin_menu",
    "admin_init": "admin_init",
    "ws_cron_daily": "ws_cron_daily",
    "ws_cron_hourly": "ws_cron_hourly",
}


def add_action(hook: str, callback: Callable, priority: int = 10) -> None:
    registry.actions[hook].append((priority, callback))
    registry.actions[hook].sort(key=lambda item: item[0])


def remove_action(hook: str, callback: Callable, priority: int = 10) -> bool:
    if hook not in registry.actions:
        return False
    before = len(registry.actions[hook])
    registry.actions[hook] = [(p, cb) for p, cb in registry.actions[hook] if cb != callback]
    return len(registry.actions[hook]) < before


def has_action(hook: str, callback: Callable | None = None) -> bool | int:
    items = registry.actions.get(hook, [])
    if callback is None:
        return bool(items)
    for p, cb in items:
        if cb == callback:
            return p
    return False


def do_action(hook: str, *args: Any, **kwargs: Any) -> list[Any]:
    results = []
    targets = [hook]
    alias = _HOOK_ALIASES.get(hook)
    if alias and alias != hook:
        targets.append(alias)
    for target in targets:
        for _, cb in list(registry.actions.get(target, [])):
            try:
                res = cb(*args, **kwargs)
                if res is not None:
                    results.append(res)
            except Exception as exc:
                results.append(f"<!-- hook {target} error: {exc} -->")
    return results


def add_filter(hook: str, callback: Callable, priority: int = 10) -> None:
    registry.filters[hook].append((priority, callback))
    registry.filters[hook].sort(key=lambda item: item[0])


def remove_filter(hook: str, callback: Callable, priority: int = 10) -> bool:
    if hook not in registry.filters:
        return False
    before = len(registry.filters[hook])
    registry.filters[hook] = [(p, cb) for p, cb in registry.filters[hook] if cb != callback]
    return len(registry.filters[hook]) < before


def has_filter(hook: str, callback: Callable | None = None) -> bool | int:
    items = registry.filters.get(hook, [])
    if callback is None:
        return bool(items)
    for p, cb in items:
        if cb == callback:
            return p
    return False


def apply_filters(hook: str, value: Any, *args: Any, **kwargs: Any) -> Any:
    targets = [hook]
    alias = _HOOK_ALIASES.get(hook)
    if alias and alias != hook:
        targets.append(alias)
    for target in targets:
        for _, cb in list(registry.filters.get(target, [])):
            try:
                value = cb(value, *args, **kwargs)
            except Exception:
                pass
    return value


def add_shortcode(tag: str, callback: Callable) -> None:
    registry.shortcodes[tag] = callback


def do_shortcode(content: str) -> str:
    if not content or "[" not in content:
        return content

    pattern = re.compile(r"\[([a-zA-Z0-9_-]+)([^\]]*)\](?:(.*?)\[/\1\])?", re.DOTALL)

    def _replace(match: re.Match) -> str:
        tag = match.group(1)
        raw_attrs = match.group(2) or ""
        inner = match.group(3)
        if tag not in registry.shortcodes:
            return match.group(0)
        attrs = {}
        for k, v1, v2, v3 in re.findall(r'([a-zA-Z0-9_-]+)\s*=\s*(?:"([^"]*)"|\'([^\']*)\'|([^\s]+))', raw_attrs):
            attrs[k] = v1 or v2 or v3
        try:
            return str(registry.shortcodes[tag](attrs, inner))
        except Exception as exc:
            return f"<!-- shortcode [{tag}] error: {exc} -->"

    return pattern.sub(_replace, content)


def register_post_type(slug: str, args: dict[str, Any]) -> None:
    registry.post_types[slug] = args


def register_taxonomy(slug: str, object_type: list[str] | str, args: dict[str, Any]) -> None:
    objs = [object_type] if isinstance(object_type, str) else list(object_type)
    registry.taxonomies[slug] = {**args, "object_type": objs}


def add_theme_support(feature: str, args: Any = True) -> None:
    registry.theme_supports[feature] = args


def register_nav_menus(locations: dict[str, str]) -> None:
    registry.nav_menus.update(locations)


def register_sidebar(args: dict[str, str]) -> None:
    if args.get("id") and not any(s["id"] == args["id"] for s in registry.sidebars):
        registry.sidebars.append(args)


def ws_enqueue_style(handle: str, src: str = "", deps: list[str] | None = None, ver: str | bool = False, media: str = "all") -> None:
    if not any(s["handle"] == handle for s in registry.enqueued_styles):
        registry.enqueued_styles.append({"handle": handle, "src": src, "media": media})


def ws_enqueue_script(handle: str, src: str = "", deps: list[str] | None = None, ver: str | bool = False, in_footer: bool = False) -> None:
    if not any(s["handle"] == handle for s in registry.enqueued_scripts):
        registry.enqueued_scripts.append({"handle": handle, "src": src, "in_footer": str(in_footer)})


def render_enqueued_head_assets() -> str:
    tags = [f'<link rel="stylesheet" id="{s["handle"]}-css" href="{s["src"]}" />' for s in registry.enqueued_styles]
    tags.extend(
        f'<script id="{s["handle"]}-js" src="{s["src"]}"></script>'
        for s in registry.enqueued_scripts
        if s.get("in_footer") != "True"
    )
    return "\n".join(tags)


def render_enqueued_footer_assets() -> str:
    return "\n".join(
        f'<script id="{s["handle"]}-js" src="{s["src"]}"></script>'
        for s in registry.enqueued_scripts
        if s.get("in_footer") == "True"
    )


def add_menu_page(
    page_title: str,
    menu_title: str,
    capability: str,
    menu_slug: str,
    callback: Callable | None = None,
    icon: str = "plug",
    position: int = 80,
) -> None:
    if not any(m["menu_slug"] == menu_slug for m in registry.admin_menus):
        registry.admin_menus.append(
            {
                "page_title": page_title,
                "menu_title": menu_title,
                "capability": capability,
                "menu_slug": menu_slug,
                "callback": callback,
                "icon": icon,
                "position": position,
            }
        )


def add_submenu_page(
    parent_slug: str,
    page_title: str,
    menu_title: str,
    capability: str,
    menu_slug: str,
    callback: Callable | None = None,
) -> None:
    registry.admin_submenus[parent_slug].append(
        {
            "page_title": page_title,
            "menu_title": menu_title,
            "capability": capability,
            "menu_slug": menu_slug,
            "callback": callback,
        }
    )


# --- Workshop Cron Scheduler (wp-cron equivalent) ---

def ws_get_scheduled_events() -> list[dict[str, Any]]:
    events = get_option("ws_cron", [])
    if not isinstance(events, list) or not events:
        now_ts = int(time.time())
        events = [
            {"hook": "ws_cron_hourly", "recurrence": "hourly", "next_run": now_ts + 3600, "last_run": now_ts},
            {"hook": "ws_cron_daily", "recurrence": "daily", "next_run": now_ts + 86400, "last_run": now_ts},
            {"hook": "ws_scheduled_delete", "recurrence": "daily", "next_run": now_ts + 86400, "last_run": now_ts},
        ]
        update_option("ws_cron", events)
    return events


def ws_schedule_event(hook: str, recurrence: str = "hourly") -> None:
    events = ws_get_scheduled_events()
    if not any(e.get("hook") == hook for e in events):
        now_ts = int(time.time())
        interval = 86400 if recurrence == "daily" else 3600
        events.append({"hook": hook, "recurrence": recurrence, "next_run": now_ts + interval, "last_run": 0})
        update_option("ws_cron", events)


def ws_schedule_cron(hook: str, interval_seconds: int = 3600, recurrence: str = "hourly") -> None:
    events = ws_get_scheduled_events()
    if not any(e.get("hook") == hook for e in events):
        now_ts = int(time.time())
        events.append({"hook": hook, "recurrence": recurrence, "interval": interval_seconds, "next_run": now_ts + interval_seconds, "last_run": 0})
        update_option("ws_cron", events)


def ws_run_cron(force_hook: str = "") -> list[str]:
    events = ws_get_scheduled_events()
    now_ts = int(time.time())
    executed: list[str] = []
    for ev in events:
        if force_hook and ev["hook"] != force_hook:
            continue
        if force_hook or int(ev.get("next_run", 0)) <= now_ts:
            do_action(ev["hook"])
            ev["last_run"] = now_ts
            interval = 86400 if ev.get("recurrence") == "daily" else 3600
            ev["next_run"] = now_ts + interval
            executed.append(ev["hook"])
    update_option("ws_cron", events)
    return executed


# WordPress API aliases for compatibility
wp_enqueue_style = ws_enqueue_style
wp_enqueue_script = ws_enqueue_script
wp_schedule_event = ws_schedule_event
