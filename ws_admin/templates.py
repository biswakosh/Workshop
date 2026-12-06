"""
Workshop Admin Layout & Reusable UI Components (`ws_admin/templates.py`).
Supports Workshop's full sidebar navigation, classic WordPress Admin Color Schemes,
and Login / Register / Password Reset flows.
"""

from typing import Any, Optional
from ws_includes.db import get_option, get_user_meta
from ws_includes.formatting import esc_attr, esc_html, esc_url
from ws_includes.hooks import do_action, registry
from ws_includes.update import get_cached_update_status

ADMIN_COLOR_SCHEMES: dict[str, dict[str, str]] = {
    "workshop": {"label": "Workshop Default", "sidebar": "#0f172a", "hover": "#1e293b", "accent": "#b45309", "accent_hover": "#92400e", "subactive": "#fbbf24"},
    "light": {"label": "Light", "sidebar": "#334155", "hover": "#475569", "accent": "#0284c7", "accent_hover": "#0369a1", "subactive": "#38bdf8"},
    "modern": {"label": "Modern", "sidebar": "#1e1e1e", "hover": "#2d2d2d", "accent": "#3858e9", "accent_hover": "#2145e6", "subactive": "#93c5fd"},
    "blue": {"label": "Blue", "sidebar": "#1e3a8a", "hover": "#1d4ed8", "accent": "#096484", "accent_hover": "#075985", "subactive": "#7dd3fc"},
    "coffee": {"label": "Coffee", "sidebar": "#46403c", "hover": "#59524c", "accent": "#c7a589", "accent_hover": "#b08a6c", "subactive": "#fde68a"},
    "ectoplasm": {"label": "Ectoplasm", "sidebar": "#413256", "hover": "#523f6d", "accent": "#a3b745", "accent_hover": "#8ea235", "subactive": "#d9f99d"},
    "midnight": {"label": "Midnight", "sidebar": "#111827", "hover": "#1f2937", "accent": "#e14d43", "accent_hover": "#c8382e", "subactive": "#fca5a5"},
    "ocean": {"label": "Ocean", "sidebar": "#476168", "hover": "#627c83", "accent": "#9ebaa0", "accent_hover": "#84a487", "subactive": "#bbf7d0"},
    "sunrise": {"label": "Sunrise", "sidebar": "#b43c38", "hover": "#cf4944", "accent": "#dd823b", "accent_hover": "#c56b26", "subactive": "#fef08a"},
}


def _nav_icon_svg(key: str) -> str:
    """Return a colorful, premium multi-tone gradient SVG icon for each sidebar option."""
    if key == "dashboard":
        inner = (
            '<defs><linearGradient id="ws_g_dash" x1="0" y1="0" x2="1" y2="1">'
            '<stop offset="0%" stop-color="#38bdf8"/><stop offset="100%" stop-color="#6366f1"/>'
            '</linearGradient></defs>'
            '<rect x="3" y="3" width="8" height="10" rx="2" fill="url(#ws_g_dash)"/>'
            '<rect x="13" y="3" width="8" height="6" rx="2" fill="#fbbf24"/>'
            '<rect x="13" y="11" width="8" height="10" rx="2" fill="#34d399"/>'
            '<rect x="3" y="15" width="8" height="6" rx="2" fill="#f472b6"/>'
        )
    elif key == "posts":
        inner = (
            '<defs><linearGradient id="ws_g_post" x1="0" y1="0" x2="1" y2="1">'
            '<stop offset="0%" stop-color="#fbbf24"/><stop offset="100%" stop-color="#f97316"/>'
            '</linearGradient></defs>'
            '<path d="M4 20h16" stroke="#94a3b8" stroke-width="2" stroke-linecap="round"/>'
            '<path d="M16.5 3.5a2.2 2.2 0 0 1 3.1 3.1L8.2 18l-4.2 1 1-4.2Z" fill="url(#ws_g_post)" stroke="#fef3c7" stroke-width="1.2" stroke-linejoin="round"/>'
            '<path d="M14.5 5.5l3.1 3.1" stroke="#fff7ed" stroke-width="1.4"/>'
        )
    elif key == "media":
        inner = (
            '<defs><linearGradient id="ws_g_med" x1="0" y1="0" x2="1" y2="1">'
            '<stop offset="0%" stop-color="#34d399"/><stop offset="100%" stop-color="#06b6d4"/>'
            '</linearGradient></defs>'
            '<rect x="2.5" y="3.5" width="19" height="17" rx="3" fill="#0f172a" fill-opacity="0.35" stroke="url(#ws_g_med)" stroke-width="1.8"/>'
            '<circle cx="8.5" cy="8.5" r="2" fill="#fde047"/>'
            '<path d="m21 15.5-4.2-4.2a1.8 1.8 0 0 0-2.6 0L6.5 19" fill="none" stroke="#34d399" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
        )
    elif key == "pages":
        inner = (
            '<defs><linearGradient id="ws_g_page" x1="0" y1="0" x2="1" y2="1">'
            '<stop offset="0%" stop-color="#c084fc"/><stop offset="100%" stop-color="#7c3aed"/>'
            '</linearGradient></defs>'
            '<path d="M14.5 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7.5Z" fill="url(#ws_g_page)" fill-opacity="0.28" stroke="#c084fc" stroke-width="1.7" stroke-linejoin="round"/>'
            '<path d="M14 2v5h5" stroke="#e9d5ff" stroke-width="1.6" stroke-linejoin="round" fill="none"/>'
            '<path d="M8 12h8M8 16h5" stroke="#fde047" stroke-width="1.8" stroke-linecap="round"/>'
        )
    elif key == "comments":
        inner = (
            '<defs><linearGradient id="ws_g_cmt" x1="0" y1="0" x2="1" y2="1">'
            '<stop offset="0%" stop-color="#f472b6"/><stop offset="100%" stop-color="#e11d48"/>'
            '</linearGradient></defs>'
            '<path d="M21 14a2.5 2.5 0 0 1-2.5 2.5H8l-4.5 4V5.5A2.5 2.5 0 0 1 6 3h12.5A2.5 2.5 0 0 1 21 5.5Z" fill="url(#ws_g_cmt)" fill-opacity="0.3" stroke="#f472b6" stroke-width="1.7" stroke-linejoin="round"/>'
            '<circle cx="8.5" cy="9.8" r="1.2" fill="#fef08a"/><circle cx="12" cy="9.8" r="1.2" fill="#ffffff"/><circle cx="15.5" cy="9.8" r="1.2" fill="#7dd3fc"/>'
        )
    elif key == "appearance":
        inner = (
            '<defs><linearGradient id="ws_g_app" x1="0" y1="0" x2="1" y2="1">'
            '<stop offset="0%" stop-color="#fb7185"/><stop offset="50%" stop-color="#f59e0b"/><stop offset="100%" stop-color="#38bdf8"/>'
            '</linearGradient></defs>'
            '<path d="M12 2.5C6.8 2.5 2.5 6.8 2.5 12S6.8 21.5 12 21.5c.9 0 1.6-.7 1.6-1.6 0-.4-.2-.8-.4-1.1-.3-.3-.4-.7-.4-1.1a1.6 1.6 0 0 1 1.6-1.6h2c2.8 0 5.1-2.3 5.1-5.1C21.5 6.2 17.2 2.5 12 2.5z" fill="#1e293b" fill-opacity="0.45" stroke="url(#ws_g_app)" stroke-width="1.8"/>'
            '<circle cx="8.2" cy="8.5" r="1.4" fill="#fb7185"/>'
            '<circle cx="12.8" cy="6.8" r="1.4" fill="#facc15"/>'
            '<circle cx="16.8" cy="9.8" r="1.4" fill="#38bdf8"/>'
            '<circle cx="7.4" cy="13.2" r="1.4" fill="#34d399"/>'
        )
    elif key == "plugins":
        inner = (
            '<defs><linearGradient id="ws_g_plg" x1="0" y1="0" x2="1" y2="1">'
            '<stop offset="0%" stop-color="#2dd4bf"/><stop offset="100%" stop-color="#10b981"/>'
            '</linearGradient></defs>'
            '<path d="M9 3v4M15 3v4M12 17v4" stroke="#fde047" stroke-width="2" stroke-linecap="round"/>'
            '<path d="M6.5 7.5h11v4.2a5.5 5.5 0 0 1-11 0Z" fill="url(#ws_g_plg)" fill-opacity="0.32" stroke="#2dd4bf" stroke-width="1.8" stroke-linejoin="round"/>'
        )
    elif key == "app-studio":
        inner = (
            '<defs><linearGradient id="ws_g_stu" x1="0" y1="0" x2="1" y2="1">'
            '<stop offset="0%" stop-color="#22d3ee"/><stop offset="100%" stop-color="#a855f7"/>'
            '</linearGradient></defs>'
            '<path d="M9 2v2M15 2v2M9 20v2M15 20v2M2 9h2M2 15h2M20 9h2M20 15h2" stroke="#38bdf8" stroke-width="1.8" stroke-linecap="round"/>'
            '<rect x="4.5" y="4.5" width="15" height="15" rx="2.5" fill="url(#ws_g_stu)" fill-opacity="0.28" stroke="url(#ws_g_stu)" stroke-width="1.8"/>'
            '<rect x="8.8" y="8.8" width="6.4" height="6.4" rx="1.2" fill="#fbbf24"/>'
        )
    elif key == "public-html":
        inner = (
            '<defs><linearGradient id="ws_g_pub" x1="0" y1="0" x2="1" y2="1">'
            '<stop offset="0%" stop-color="#38bdf8"/><stop offset="100%" stop-color="#10b981"/>'
            '</linearGradient></defs>'
            '<circle cx="12" cy="12" r="9.5" fill="url(#ws_g_pub)" fill-opacity="0.26" stroke="#38bdf8" stroke-width="1.8"/>'
            '<ellipse cx="12" cy="12" rx="4.2" ry="9.5" fill="none" stroke="#34d399" stroke-width="1.5"/>'
            '<path d="M3 12h18" stroke="#fde047" stroke-width="1.6" stroke-linecap="round"/>'
        )
    elif key == "users":
        inner = (
            '<defs><linearGradient id="ws_g_usr" x1="0" y1="0" x2="1" y2="1">'
            '<stop offset="0%" stop-color="#fbbf24"/><stop offset="100%" stop-color="#fb7185"/>'
            '</linearGradient></defs>'
            '<circle cx="9.2" cy="7.5" r="3.4" fill="url(#ws_g_usr)" fill-opacity="0.4" stroke="#fbbf24" stroke-width="1.7"/>'
            '<path d="M3 20.5v-1.6a4.4 4.4 0 0 1 4.4-4.4h3.6a4.4 4.4 0 0 1 4.4 4.4v1.6" fill="url(#ws_g_usr)" fill-opacity="0.24" stroke="#fb7185" stroke-width="1.7" stroke-linecap="round"/>'
            '<circle cx="16.8" cy="8.2" r="2.3" stroke="#38bdf8" stroke-width="1.6" fill="none"/>'
            '<path d="M18.2 14.8a3.8 3.8 0 0 1 3 3.7v1.5" stroke="#38bdf8" stroke-width="1.6" stroke-linecap="round" fill="none"/>'
        )
    elif key == "tools":
        inner = (
            '<defs><linearGradient id="ws_g_tls" x1="0" y1="0" x2="1" y2="1">'
            '<stop offset="0%" stop-color="#fb923c"/><stop offset="100%" stop-color="#facc15"/>'
            '</linearGradient></defs>'
            '<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.5-3.5a5.8 5.8 0 0 1-7.7 7.7l-6.6 6.6a2.1 2.1 0 0 1-3-3l6.6-6.6a5.8 5.8 0 0 1 7.7-7.7Z" fill="url(#ws_g_tls)" fill-opacity="0.34" stroke="#fbbf24" stroke-width="1.7" stroke-linejoin="round"/>'
        )
    elif key == "settings":
        inner = (
            '<defs><linearGradient id="ws_g_set" x1="0" y1="0" x2="1" y2="1">'
            '<stop offset="0%" stop-color="#60a5fa"/><stop offset="100%" stop-color="#a78bfa"/>'
            '</linearGradient></defs>'
            '<path d="M12.2 2.5h-.4a1.8 1.8 0 0 0-1.8 1.8v.2a1.8 1.8 0 0 1-1 1.6l-.4.2a1.8 1.8 0 0 1-1.9 0l-.1-.1a1.8 1.8 0 0 0-2.5.7l-.2.3a1.8 1.8 0 0 0 .7 2.5l.1.1a1.8 1.8 0 0 1 .9 1.6v.4a1.8 1.8 0 0 1-.9 1.6l-.1.1a1.8 1.8 0 0 0-.7 2.5l.2.3a1.8 1.8 0 0 0 2.5.7l.1-.1a1.8 1.8 0 0 1 1.9 0l.4.2a1.8 1.8 0 0 1 1 1.6v.2a1.8 1.8 0 0 0 1.8 1.8h.4a1.8 1.8 0 0 0 1.8-1.8v-.2a1.8 1.8 0 0 1 1-1.6l.4-.2a1.8 1.8 0 0 1 1.9 0l.1.1a1.8 1.8 0 0 0 2.5-.7l.2-.3a1.8 1.8 0 0 0-.7-2.5l-.1-.1a1.8 1.8 0 0 1-.9-1.6v-.4a1.8 1.8 0 0 1 .9-1.6l.1-.1a1.8 1.8 0 0 0 .7-2.5l-.2-.3a1.8 1.8 0 0 0-2.5-.7l-.1.1a1.8 1.8 0 0 1-1.9 0l-.4-.2a1.8 1.8 0 0 1-1-1.6v-.2a1.8 1.8 0 0 0-1.8-1.8Z" fill="url(#ws_g_set)" fill-opacity="0.32" stroke="#93c5fd" stroke-width="1.6"/>'
            '<circle cx="12" cy="12" r="3" fill="#fde047"/>'
        )
    else:
        inner = (
            '<defs><linearGradient id="ws_g_ext" x1="0" y1="0" x2="1" y2="1">'
            '<stop offset="0%" stop-color="#fb923c"/><stop offset="100%" stop-color="#f43f5e"/>'
            '</linearGradient></defs>'
            '<path d="M20.5 8a2 2 0 0 0-1-1.7l-6.5-3.7a2 2 0 0 0-2 0L4.5 6.3A2 2 0 0 0 3.5 8v8a2 2 0 0 0 1 1.7l6.5 3.7a2 2 0 0 0 2 0l6.5-3.7a2 2 0 0 0 1-1.7Z" fill="url(#ws_g_ext)" fill-opacity="0.3" stroke="#fb923c" stroke-width="1.7"/>'
            '<path d="m3.8 7 8.2 4.7L20.2 7M12 21.5V11.7" stroke="#fde047" stroke-width="1.5"/>'
        )

    return (
        '<span class="ws-nav-icon-badge">'
        '<svg class="ws-nav-icon" width="18" height="18" viewBox="0 0 24 24" '
        f'fill="none" aria-hidden="true">{inner}</svg>'
        '</span>'
    )


def _subnav_icon_svg(skey: str) -> str:
    """Return a crisp 14x14 colored SVG icon for every sidebar sub-category item."""
    icons: dict[str, tuple[str, str]] = {
        # Dashboard sub-items
        "dashboard": ("#38bdf8", '<path d="M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z" stroke="currentColor" stroke-width="1.9" stroke-linejoin="round"/>'),
        "about": ("#fbbf24", '<circle cx="12" cy="12" r="9" stroke="currentColor" stroke-width="1.9"/><path d="M12 16v-4M12 8h.01" stroke="currentColor" stroke-width="2.1" stroke-linecap="round"/>'),
        "docs": ("#34d399", '<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v16H6.5A2.5 2.5 0 0 0 4 21z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/><path d="M8 7h8M8 11h6" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>'),
        "site-health": ("#fb7185", '<path d="M3 12h4l3-7 4 14 3-7h4" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'),
        # Studio sub-items
        "ai-studio": ("#a855f7", '<path d="M12 3l2.2 5.3L19.5 10.5l-5.3 2.2L12 18l-2.2-5.3L4.5 10.5l5.3-2.2z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/>'),
        "app-studio": ("#22d3ee", '<polygon points="6 4 20 12 6 20 6 4" fill="currentColor" fill-opacity="0.25" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/>'),
        "baas-models": ("#c084fc", '<rect x="3" y="4" width="18" height="16" rx="2" stroke="currentColor" stroke-width="1.8"/><path d="M3 10h18M9 10v10" stroke="currentColor" stroke-width="1.8"/>'),
        "project-dbs": ("#34d399", '<ellipse cx="12" cy="5.5" rx="7.5" ry="2.8" stroke="currentColor" stroke-width="1.8"/><path d="M4.5 5.5v13c0 1.5 3.4 2.8 7.5 2.8s7.5-1.3 7.5-2.8v-13M4.5 12c0 1.5 3.4 2.8 7.5 2.8s7.5-1.3 7.5-2.8" stroke="currentColor" stroke-width="1.8"/>'),
        "app-builder": ("#fbbf24", '<rect x="5" y="2.5" width="14" height="19" rx="2.5" stroke="currentColor" stroke-width="1.8"/><path d="M10 18h4" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>'),
        "api-keys": ("#fb923c", '<circle cx="8" cy="15" r="4" stroke="currentColor" stroke-width="1.8"/><path d="m11 12 8.5-8.5M16 7l2.5 2.5" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>'),
        # Public html sub-items
        "files": ("#38bdf8", '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/>'),
        "runtime": ("#a78bfa", '<polyline points="8 8 4 12 8 16" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><polyline points="16 8 20 12 16 16" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path d="m14 5-4 14" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>'),
        "pub-dbs": ("#34d399", '<ellipse cx="12" cy="5.5" rx="7.5" ry="2.8" stroke="currentColor" stroke-width="1.8"/><path d="M4.5 5.5v13c0 1.5 3.4 2.8 7.5 2.8s7.5-1.3 7.5-2.8v-13M4.5 12c0 1.5 3.4 2.8 7.5 2.8s7.5-1.3 7.5-2.8" stroke="currentColor" stroke-width="1.8"/>'),
        "settings": ("#60a5fa", '<circle cx="12" cy="12" r="9" stroke="currentColor" stroke-width="1.8"/><path d="M3.6 9h16.8M3.6 15h16.8M12 3a13 13 0 0 1 0 18M12 3a13 13 0 0 0 0 18" stroke="currentColor" stroke-width="1.5"/>'),
        # Posts & Pages
        "all-posts": ("#fbbf24", '<path d="M8 6h12M8 12h12M8 18h12M4 6h.01M4 12h.01M4 18h.01" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>'),
        "new-post": ("#34d399", '<circle cx="12" cy="12" r="9" stroke="currentColor" stroke-width="1.8"/><path d="M12 8v8M8 12h8" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>'),
        "categories": ("#38bdf8", '<path d="M4 5h6v6H4zM14 5h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/>'),
        "tags": ("#f472b6", '<path d="M20 12.5 12.5 20a2 2 0 0 1-2.8 0L3 13.3V3h10.3z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/><circle cx="7.5" cy="7.5" r="1.2" fill="currentColor"/>'),
        "library": ("#2dd4bf", '<rect x="3" y="4" width="18" height="16" rx="2" stroke="currentColor" stroke-width="1.8"/><circle cx="8.5" cy="9.5" r="1.5" fill="currentColor"/><path d="m21 16-5-5-7 7" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>'),
        "all-pages": ("#c084fc", '<path d="M7 3h7l5 5v13H7z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/><path d="M14 3v5h5" stroke="currentColor" stroke-width="1.7"/>'),
        "new-page": ("#34d399", '<path d="M7 3h7l5 5v13H7z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/><path d="M12 11v6M9 14h6" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>'),
        # Appearance
        "themes": ("#fb7185", '<rect x="3" y="4" width="18" height="16" rx="2" stroke="currentColor" stroke-width="1.8"/><path d="M3 9h18M9 9v11" stroke="currentColor" stroke-width="1.8"/>'),
        "theme-install": ("#34d399", '<path d="M12 3v12m0 0-4-4m4 4 4-4M4 19h16" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>'),
        "site-editor": ("#38bdf8", '<rect x="3" y="3" width="18" height="18" rx="2" stroke="currentColor" stroke-width="1.8"/><path d="M8 8h8M8 12h5M8 16h8" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>'),
        "font-library": ("#fbbf24", '<path d="M6 19 12 4l6 15M8.5 14h7" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>'),
        "customize": ("#a78bfa", '<path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M2 14h4M10 8h4M18 16h4" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>'),
        "custom-header": ("#f472b6", '<rect x="3" y="4" width="18" height="16" rx="2" stroke="currentColor" stroke-width="1.8"/><path d="M3 10h18" stroke="currentColor" stroke-width="2"/>'),
        "widgets": ("#2dd4bf", '<rect x="3" y="3" width="8" height="8" rx="1.5" stroke="currentColor" stroke-width="1.8"/><rect x="13" y="3" width="8" height="8" rx="1.5" stroke="currentColor" stroke-width="1.8"/><rect x="3" y="13" width="18" height="8" rx="1.5" stroke="currentColor" stroke-width="1.8"/>'),
        "menus": ("#60a5fa", '<path d="M4 6h16M4 12h12M4 18h16" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>'),
        "theme-editor": ("#fb923c", '<path d="m14 6 4 4-9 9H5v-4z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/>'),
        # Plugins
        "installed-plugins": ("#2dd4bf", '<path d="M9 3v4M15 3v4M6 7h12v4a6 6 0 0 1-12 0zM12 17v4" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>'),
        "plugin-install": ("#34d399", '<circle cx="12" cy="12" r="9" stroke="currentColor" stroke-width="1.8"/><path d="M12 8v8M8 12h8" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>'),
        "plugin-editor": ("#fbbf24", '<polyline points="9 8 5 12 9 16" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/><polyline points="15 8 19 12 15 16" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>'),
        # Users
        "all-users": ("#fbbf24", '<circle cx="9" cy="8" r="3.2" stroke="currentColor" stroke-width="1.8"/><path d="M3 20v-1.5A4.5 4.5 0 0 1 7.5 14h3a4.5 4.5 0 0 1 4.5 4.5V20" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/><circle cx="17" cy="9" r="2.2" stroke="currentColor" stroke-width="1.6"/>'),
        "user-new": ("#34d399", '<circle cx="9" cy="8" r="3.2" stroke="currentColor" stroke-width="1.8"/><path d="M3 20v-1.5A4.5 4.5 0 0 1 7.5 14h3M18 10v6M15 13h6" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>'),
        "profile": ("#38bdf8", '<circle cx="12" cy="8.5" r="3.5" stroke="currentColor" stroke-width="1.8"/><path d="M5 20a7 7 0 0 1 14 0" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>'),
        # Tools
        "tools-home": ("#fb923c", '<path d="M14.7 6.3a4.8 4.8 0 0 0-6.4 6.4L3 18l3 3 5.3-5.3a4.8 4.8 0 0 0 6.4-6.4l-2.8 2.8-2.4-2.4z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/>'),
        "database": ("#34d399", '<ellipse cx="12" cy="5.5" rx="7.5" ry="2.8" stroke="currentColor" stroke-width="1.8"/><path d="M4.5 5.5v13c0 1.5 3.4 2.8 7.5 2.8s7.5-1.3 7.5-2.8v-13" stroke="currentColor" stroke-width="1.8"/>'),
        "import": ("#38bdf8", '<path d="M12 4v10m0 0-4-4m4 4 4-4M4 19h16" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>'),
        "export": ("#c084fc", '<path d="M12 14V4m0 0-4 4m4-4 4 4M4 19h16" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>'),
        "cron": ("#fbbf24", '<circle cx="12" cy="12" r="9" stroke="currentColor" stroke-width="1.8"/><path d="M12 7v5l3.5 2" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"/>'),
        "links": ("#2dd4bf", '<path d="M10 13a5 5 0 0 0 7.1 0l2.1-2.1a5 5 0 0 0-7.1-7.1l-1.2 1.2M14 11a5 5 0 0 0-7.1 0L4.8 13.1a5 5 0 0 0 7.1 7.1l1.2-1.2" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>'),
        "export-personal-data": ("#60a5fa", '<path d="M14 3H6v18h12V9z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/><path d="M12 16v-5m0 0-2 2m2-2 2 2" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>'),
        "erase-personal-data": ("#fb7185", '<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>'),
        # Settings
        "general": ("#60a5fa", '<circle cx="12" cy="12" r="3" stroke="currentColor" stroke-width="1.9"/><path d="M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M18.4 5.6l-2.1 2.1M7.7 16.3l-2.1 2.1" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>'),
        "updates": ("#38bdf8", '<path d="M21 12a9 9 0 0 0-15.5-6.3L3 8M3 3v5h5M3 12a9 9 0 0 0 15.5 6.3L21 16M16 16h5v5" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>'),
        "setup-config": ("#34d399", '<ellipse cx="12" cy="5.5" rx="7.5" ry="2.8" stroke="currentColor" stroke-width="1.8"/><path d="M4.5 5.5v13c0 1.5 3.4 2.8 7.5 2.8s7.5-1.3 7.5-2.8v-13" stroke="currentColor" stroke-width="1.8"/>'),
        "writing": ("#fbbf24", '<path d="M4 20h16M15.5 4.5l4 4L9 19H5v-4z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/>'),
        "reading": ("#38bdf8", '<path d="M2 6a4 4 0 0 1 4-4h5v17H6a4 4 0 0 0-4 4zM22 6a4 4 0 0 0-4-4h-5v17h5a4 4 0 0 1 4 4z" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/>'),
        "discussion": ("#f472b6", '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/>'),
        "media": ("#2dd4bf", '<rect x="3" y="4" width="18" height="16" rx="2" stroke="currentColor" stroke-width="1.8"/><circle cx="8.5" cy="9.5" r="1.5" fill="currentColor"/>'),
        "permalinks": ("#c084fc", '<path d="M10 13a5 5 0 0 0 7.1 0l2-2a5 5 0 0 0-7-7l-1 1M14 11a5 5 0 0 0-7.1 0l-2 2a5 5 0 0 0 7 7l1-1" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>'),
        "privacy": ("#fb7185", '<path d="M12 3 4 6.5v5.2c0 5.1 3.4 9.1 8 10.3 4.6-1.2 8-5.2 8-10.3V6.5z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/>'),
        "security": ("#34d399", '<rect x="5" y="11" width="14" height="10" rx="2" stroke="currentColor" stroke-width="1.8"/><path d="M8 11V7a4 4 0 0 1 8 0v4" stroke="currentColor" stroke-width="1.8"/>'),
        "connectors": ("#fb923c", '<path d="M7 7h10v4H7zM9 11v6M15 11v6M5 17h14" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>'),
    }
    color, path_html = icons.get(
        skey,
        ("#94a3b8", '<circle cx="12" cy="12" r="4" stroke="currentColor" stroke-width="2"/>'),
    )
    return (
        f'<svg class="ws-subnav-icon" width="14" height="14" viewBox="0 0 24 24" '
        f'fill="none" style="color:{color};" aria-hidden="true">{path_html}</svg>'
    )


def render_admin_shell(
    page_title: str,
    active_menu: str,
    content_html: str,
    current_user: dict[str, Any],
    notice: str = "",
    error: str = "",
    active_submenu: str = "",
) -> str:
    site_title = str(get_option("blogname", "Workshop"))
    scheme_key = str(get_user_meta(current_user["ID"], "admin_color", "workshop") or "workshop")
    scheme = ADMIN_COLOR_SCHEMES.get(scheme_key, ADMIN_COLOR_SCHEMES["workshop"])

    try:
        update_status = get_cached_update_status(trigger_background=True)
    except Exception:
        update_status = {"has_update": False, "latest_version": ""}
    has_core_update = bool(update_status.get("has_update"))
    latest_core_ver = str(update_status.get("latest_version") or "")

    plugin_notices = [str(x) for x in do_action("admin_notices") if x]
    notice_html = ""
    if notice:
        notice_html += f'<div class="ws-notice ws-notice-success" role="status">{esc_html(notice)}</div>'
    if error:
        notice_html += f'<div class="ws-notice ws-notice-error" role="alert">{esc_html(error)}</div>'
    if has_core_update and active_submenu != "updates":
        notice_html += (
            f'<div class="ws-notice ws-notice-info" style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;">'
            f'<span>New Workshop update <strong>v{esc_html(latest_core_ver)}</strong> is available on GitHub.</span>'
            f'<a href="/ws-admin/update-core" style="font-weight:700;color:#92400e;text-decoration:underline;">Review &amp; Install Update &rarr;</a>'
            f'</div>'
        )
    elif plugin_notices and active_menu == "dashboard":
        notice_html += f'<div class="ws-notice ws-notice-info">{esc_html(plugin_notices[0])}</div>'

    nav_groups = [
        ("dashboard", "Dashboard", "/ws-admin/", [
            ("dashboard", "Home", "/ws-admin/"),
            ("about", "About Workshop", "/ws-admin/about"),
            ("docs", "Docs", "/ws-admin/docs"),
            ("site-health", "Site Health", "/ws-admin/site-health"),
        ]),
        ("app-studio", "Studio", "/ws-admin/app-studio", [
            ("ai-studio", "AI Studio (Offline)", "/ws-admin/ai-studio"),
            ("app-studio", "Apps & Runtime", "/ws-admin/app-studio"),
            ("baas-models", "Backend Data Models", "/ws-admin/baas-models"),
            ("project-dbs", "Project Databases", "/ws-admin/database?tab=projects&ctx=studio"),
            ("app-builder", "Multi-OS & APK Builder", "/ws-admin/app-builder"),
            ("api-keys", "API Keys & Webhooks", "/ws-admin/api-keys"),
        ]),
        ("public-html", "Public html", "/ws-admin/public-html", [
            ("files", "File Manager", "/ws-admin/public-html"),
            ("runtime", "Backend & Runtimes", "/ws-admin/public-html?tab=runtime"),
            ("pub-dbs", "Project Databases", "/ws-admin/database?tab=projects&ctx=public-html"),
            ("settings", "cPanel & Domains", "/ws-admin/public-html?tab=settings"),
        ]),
        ("posts", "Posts", "/ws-admin/edit", [
            ("all-posts", "All Posts", "/ws-admin/edit"),
            ("new-post", "Add New Post", "/ws-admin/post-new"),
            ("categories", "Categories", "/ws-admin/edit-tags?taxonomy=category"),
            ("tags", "Tags", "/ws-admin/edit-tags?taxonomy=post_tag"),
        ]),
        ("media", "Media", "/ws-admin/upload", [
            ("library", "Library", "/ws-admin/upload"),
        ]),
        ("pages", "Pages", "/ws-admin/edit?post_type=page", [
            ("all-pages", "All Pages", "/ws-admin/edit?post_type=page"),
            ("new-page", "Add New Page", "/ws-admin/post-new?post_type=page"),
        ]),
        ("comments", "Comments", "/ws-admin/edit-comments", []),
        ("appearance", "Appearance", "/ws-admin/themes", [
            ("themes", "Themes", "/ws-admin/themes"),
            ("theme-install", "Add New Theme", "/ws-admin/theme-install"),
            ("site-editor", "Site Editor (FSE)", "/ws-admin/site-editor"),
            ("font-library", "Font Library", "/ws-admin/font-library"),
            ("customize", "Customize", "/ws-admin/customize"),
            ("custom-header", "Header & Background", "/ws-admin/custom-header"),
            ("widgets", "Widgets", "/ws-admin/widgets"),
            ("menus", "Menus", "/ws-admin/nav-menus"),
            ("theme-editor", "Theme File Editor", "/ws-admin/theme-editor"),
        ]),
        ("plugins", "Plugins", "/ws-admin/plugins", [
            ("installed-plugins", "Installed Plugins", "/ws-admin/plugins"),
            ("plugin-install", "Add New Plugin", "/ws-admin/plugin-install"),
            ("plugin-editor", "Plugin File Editor", "/ws-admin/plugin-editor"),
        ]),
        ("users", "Users", "/ws-admin/users", [
            ("all-users", "All Users", "/ws-admin/users"),
            ("user-new", "Add New User", "/ws-admin/user-new"),
            ("profile", "Profile", "/ws-admin/profile"),
        ]),
        ("tools", "Tools", "/ws-admin/tools", [
            ("tools-home", "Available Tools", "/ws-admin/tools"),
            ("database", "Database Manager", "/ws-admin/database"),
            ("import", "Import (WXR)", "/ws-admin/import"),
            ("export", "Export (WXR)", "/ws-admin/export"),
            ("site-health", "Site Health", "/ws-admin/site-health"),
            ("cron", "Scheduled Cron", "/ws-admin/cron"),
            ("links", "Links Manager", "/ws-admin/link-manager"),
            ("export-personal-data", "Export Personal Data", "/ws-admin/export-personal-data"),
            ("erase-personal-data", "Erase Personal Data", "/ws-admin/erase-personal-data"),
        ]),
        ("settings", "Settings", "/ws-admin/options-general", [
            ("general", "General", "/ws-admin/options-general"),
            ("updates", "Updates", "/ws-admin/update-core"),
            ("setup-config", "Database & Setup", "/ws-admin/setup-config"),
            ("writing", "Writing", "/ws-admin/options-writing"),
            ("reading", "Reading", "/ws-admin/options-reading"),
            ("discussion", "Discussion", "/ws-admin/options-discussion"),
            ("media", "Media", "/ws-admin/options-media"),
            ("permalinks", "Permalinks", "/ws-admin/options-permalink"),
            ("privacy", "Privacy", "/ws-admin/options-privacy"),
            ("security", "Security", "/ws-admin/security"),
            ("connectors", "Connectors", "/ws-admin/options-connectors"),
        ]),
    ]

    for pm in registry.admin_menus:
        nav_groups.append((pm["menu_slug"], pm["menu_title"], f"/ws-admin/plugin-page?slug={esc_attr(pm['menu_slug'])}", []))

    update_dot = '<span class="ws-update-count" title="New update available">1</span>' if has_core_update else ""

    section_breaks = {
        "dashboard": "Workspace",
        "posts": "Content",
        "appearance": "Platform",
    }
    caret_svg = (
        '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<polyline points="9 6 15 12 9 18"/></svg>'
    )

    sidebar_items = []
    for key, label, href, subs in nav_groups:
        if key in section_breaks:
            sidebar_items.append(
                f'<div class="ws-nav-section">{esc_html(section_breaks[key])}</div>'
            )
        is_active = active_menu == key
        icon_svg = _nav_icon_svg(key)
        sub_html = ""
        flyout_subs_html = ""
        caret_html = ""
        top_badge = update_dot if (key == "settings" and has_core_update) else ""
        if subs:
            flyout_links = "".join(
                f'<a href="{esc_url(shref)}" class="ws-flyout-link {"is-current" if (is_active and active_submenu == skey) else ""}">{_subnav_icon_svg(skey)}<span>{esc_html(slabel)}</span>{update_dot if skey == "updates" else ""}</a>'
                for skey, slabel, shref in subs
            )
            flyout_subs_html = f'<div class="ws-flyout-subs">{flyout_links}</div>'
            sub_links = "".join(
                f'<a href="{esc_url(shref)}" class="ws-subnav-link {"is-current" if (is_active and active_submenu == skey) else ""}">{_subnav_icon_svg(skey)}<span style="overflow:hidden;text-overflow:ellipsis;">{esc_html(slabel)}</span>{update_dot if skey == "updates" else ""}</a>'
                for skey, slabel, shref in subs
            )
            sub_html = f'<div class="ws-subnav" id="ws_sub_{esc_attr(key)}"><div class="ws-subnav-inner">{sub_links}</div></div>'
            caret_html = (
                f'<button type="button" class="ws-nav-caret" onclick="wsToggleNavGroup(event, \'{esc_attr(key)}\')" '
                f'aria-label="Toggle {esc_attr(label)} submenu" aria-expanded="{"true" if is_active else "false"}">{caret_svg}</button>'
            )
        flyout_html = (
            f'<div class="ws-flyout" role="menu">'
            f'<a href="{esc_url(href)}" class="ws-flyout-title">{esc_html(label)}{top_badge}</a>'
            f'{flyout_subs_html}'
            f'</div>'
        )
        sidebar_items.append(
            f'<div class="ws-nav-group {"is-open" if is_active else ""} {"is-active-group" if is_active else ""}" data-nav-key="{esc_attr(key)}">'
            f'<div class="ws-nav-row">'
            f'<a href="{esc_url(href)}" class="ws-nav-link {"is-active" if is_active else ""}" title="{esc_attr(label)}" aria-label="{esc_attr(label)}">'
            f'{icon_svg}<span class="ws-nav-label">{esc_html(label)}</span>{top_badge}'
            f'</a>'
            f'{caret_html}'
            f'</div>'
            f'{flyout_html}'
            f'{sub_html}'
            f'</div>'
        )

    toggle_icon = (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">'
        '<rect x="3" y="3" width="18" height="18" rx="3" fill="#38bdf8" fill-opacity="0.22" stroke="#38bdf8" stroke-width="1.8"/>'
        '<path d="M9 3v18" stroke="#fbbf24" stroke-width="1.8"/>'
        '<path d="m14 9 3 3-3 3" stroke="#e2e8f0" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>'
        '</svg>'
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{esc_html(page_title)} ‹ {esc_html(site_title)} — Workshop Admin</title>
  <link rel="icon" type="image/png" href="/public/assets/aistudio/workshop_ms_8a71a585.png" />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&family=Plus+Jakarta+Sans:wght@600;700;800&display=swap" rel="stylesheet" media="print" onload="this.media='all'" />
  <noscript><link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&family=Plus+Jakarta+Sans:wght@600;700;800&display=swap" rel="stylesheet" /></noscript>
  <script>
    (function() {{
      document.documentElement.classList.add("ws-no-anim");
      try {{
        var saved = localStorage.getItem("ws_sidebar_collapsed");
        if (saved !== "0") {{
          document.documentElement.classList.add("ws-sidebar-collapsed");
        }}
      }} catch (e) {{
        document.documentElement.classList.add("ws-sidebar-collapsed");
      }}
    }})();
  </script>
  <style>
    :root {{
      --ws-bg: #f8fafc;
      --ws-surface: #ffffff;
      --ws-border: #e2e8f0;
      --ws-ink: #0f172a;
      --ws-muted: #64748b;
      --ws-sidebar: {scheme['sidebar']};
      --ws-sidebar-hover: {scheme['hover']};
      --ws-accent: {scheme['accent']};
      --ws-accent-hover: {scheme['accent_hover']};
      --ws-subactive: {scheme['subactive']};
      --ws-danger: #dc2626;
      --ws-success: #15803d;
    }}
    *, *::before, *::after {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: 'DM Sans', system-ui, -apple-system, sans-serif;
      background: var(--ws-bg);
      color: var(--ws-ink);
      font-size: 14px;
      line-height: 1.5;
    }}
    h1, h2, h3, h4 {{
      font-family: 'Plus Jakarta Sans', system-ui, sans-serif;
      letter-spacing: -0.02em;
      margin-top: 0;
    }}
    .mono, .tabular-nums {{
      font-family: 'JetBrains Mono', monospace;
      font-variant-numeric: tabular-nums;
    }}
    .ws-topbar {{
      height: 48px;
      background: var(--ws-sidebar);
      color: #f8fafc;
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 0 20px;
      position: sticky;
      top: 0;
      z-index: 60;
      border-bottom: 1px solid rgba(255,255,255,0.08);
    }}
    .ws-topbar a {{
      color: #e2e8f0;
      text-decoration: none;
      font-size: 13px;
      font-weight: 500;
      padding: 6px 10px;
      border-radius: 6px;
      white-space: nowrap;
    }}
    .ws-topbar a:hover {{ background: var(--ws-sidebar-hover); color: #fff; }}
    .ws-layout {{
      display: flex;
      min-height: calc(100vh - 48px);
    }}
    html.ws-no-anim .ws-sidebar,
    html.ws-no-anim .ws-subnav,
    html.ws-no-anim .ws-nav-caret,
    html.ws-no-anim .ws-nav-link,
    html.ws-no-anim .ws-flyout {{
      transition: none !important;
    }}
    .ws-sidebar {{
      width: 242px;
      flex-shrink: 0;
      background: var(--ws-sidebar);
      color: #cbd5e1;
      padding: 0;
      display: flex;
      flex-direction: column;
      position: sticky;
      top: 48px;
      height: calc(100vh - 48px);
      max-height: calc(100vh - 48px);
      box-sizing: border-box;
      z-index: 50;
      border-right: 1px solid rgba(255, 255, 255, 0.06);
    }}
    .ws-sidebar-nav {{
      flex: 1 1 auto;
      min-height: 0;
      overflow-y: auto;
      overflow-x: hidden;
      overscroll-behavior: contain;
      -webkit-overflow-scrolling: touch;
      padding: 12px 10px 16px;
      display: flex;
      flex-direction: column;
      gap: 4px;
      scrollbar-width: thin;
      scrollbar-color: rgba(255,255,255,0.2) transparent;
      will-change: scroll-position;
    }}
    .ws-sidebar-nav::-webkit-scrollbar {{
      width: 5px;
    }}
    .ws-sidebar-nav::-webkit-scrollbar-thumb {{
      background: rgba(255,255,255,0.2);
      border-radius: 4px;
    }}
    .ws-nav-section {{
      font-size: 10.5px;
      font-weight: 700;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: #64748b;
      padding: 10px 10px 3px;
      margin-top: 2px;
      white-space: nowrap;
    }}
    .ws-nav-section:first-child {{
      padding-top: 2px;
      margin-top: 0;
    }}
    .ws-nav-group {{ position: relative; }}
    .ws-nav-row {{
      position: relative;
      display: flex;
      align-items: center;
      gap: 2px;
    }}
    .ws-nav-link {{
      position: relative;
      flex: 1 1 auto;
      min-width: 0;
      display: flex;
      align-items: center;
      gap: 10px;
      padding: 6px 9px;
      border-radius: 10px;
      color: #e2e8f0;
      text-decoration: none;
      font-weight: 500;
      font-size: 13.5px;
      white-space: nowrap;
      transition: background-color 120ms ease-out, color 120ms ease-out;
    }}
    .ws-nav-label {{
      overflow: hidden;
      text-overflow: ellipsis;
    }}
    .ws-nav-caret {{
      flex-shrink: 0;
      width: 28px;
      height: 30px;
      border: none;
      background: transparent;
      color: #94a3b8;
      border-radius: 7px;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      cursor: pointer;
      transition: background-color 120ms ease-out, color 120ms ease-out, transform 180ms cubic-bezier(0.22, 1, 0.36, 1);
    }}
    .ws-nav-caret:hover {{
      background: rgba(255,255,255,0.09);
      color: #ffffff;
    }}
    .ws-nav-group.is-open > .ws-nav-row .ws-nav-caret {{
      transform: rotate(90deg);
      color: #e2e8f0;
    }}
    .ws-nav-icon-badge {{
      width: 30px;
      height: 30px;
      border-radius: 8px;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      flex-shrink: 0;
      background: rgba(255,255,255,0.07);
      border: 1px solid rgba(255,255,255,0.11);
      transition: background-color 120ms ease-out, border-color 120ms ease-out;
    }}
    .ws-nav-icon {{
      flex-shrink: 0;
    }}
    .ws-nav-link:hover {{ background: var(--ws-sidebar-hover); color: #fff; }}
    .ws-nav-link:hover .ws-nav-icon-badge {{
      background: rgba(255,255,255,0.13);
      border-color: rgba(255,255,255,0.22);
    }}
    .ws-nav-link.is-active {{ background: var(--ws-accent); color: #fff; font-weight: 600; }}
    .ws-nav-link.is-active .ws-nav-icon-badge {{
      background: rgba(15,23,42,0.45);
      border-color: rgba(255,255,255,0.26);
    }}
    .ws-subnav {{
      display: grid;
      grid-template-rows: 0fr;
      opacity: 0;
      margin: 0 4px 0 14px;
      padding: 0;
      border: none;
      pointer-events: none;
      transition: grid-template-rows 190ms cubic-bezier(0.22, 1, 0.36, 1), opacity 150ms ease-out, margin 190ms cubic-bezier(0.22, 1, 0.36, 1);
    }}
    .ws-subnav-inner {{
      overflow: hidden;
      min-height: 0;
      display: flex;
      flex-direction: column;
      gap: 2px;
    }}
    .ws-nav-group.is-open > .ws-subnav {{
      grid-template-rows: 1fr;
      opacity: 1;
      margin: 4px 4px 6px 14px;
      pointer-events: auto;
    }}
    .ws-subnav-link {{
      display: flex;
      align-items: center;
      gap: 8px;
      padding: 6px 10px;
      border-radius: 7px;
      color: #cbd5e1;
      text-decoration: none;
      font-size: 12.5px;
      white-space: nowrap;
      transition: background-color 120ms ease-out, color 120ms ease-out;
    }}
    .ws-subnav-icon {{
      flex-shrink: 0;
      opacity: 0.92;
    }}
    .ws-update-count {{
      margin-left: auto;
      min-width: 18px;
      height: 18px;
      padding: 0 5px;
      border-radius: 999px;
      background: #f59e0b;
      color: #0f172a;
      font-size: 11px;
      font-weight: 800;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      line-height: 1;
      flex-shrink: 0;
    }}
    html.ws-sidebar-collapsed .ws-nav-link .ws-update-count {{
      position: absolute;
      top: 4px;
      right: 6px;
      min-width: 15px;
      height: 15px;
      font-size: 10px;
      padding: 0 3px;
    }}
    .ws-subnav-link:hover .ws-subnav-icon, .ws-flyout-link:hover .ws-subnav-icon {{
      opacity: 1;
    }}
    .ws-subnav-link:hover {{ color: #fff; background: rgba(255,255,255,0.09); }}
    .ws-subnav-link.is-current {{ color: var(--ws-subactive); font-weight: 600; background: rgba(255,255,255,0.09); }}
    .ws-sidebar-footer {{
      flex-shrink: 0;
      margin-top: auto;
      padding: 10px 10px 12px;
      border-top: 1px solid rgba(255,255,255,0.08);
      background: var(--ws-sidebar);
      z-index: 60;
    }}
    .ws-sidebar-collapse-btn {{
      width: 100%;
      display: flex;
      align-items: center;
      gap: 10px;
      padding: 8px 10px;
      border-radius: 10px;
      border: 1px solid rgba(255,255,255,0.12);
      background: rgba(255,255,255,0.06);
      color: #f8fafc;
      font: inherit;
      font-size: 12.5px;
      font-weight: 600;
      cursor: pointer;
      white-space: nowrap;
      transition: background-color 120ms ease-out, border-color 120ms ease-out;
    }}
    .ws-sidebar-collapse-btn:hover {{ background: var(--ws-sidebar-hover); border-color: rgba(255,255,255,0.25); }}
    /* Floating hover menu/tooltip (only used when sidebar is minimized to icons) */
    .ws-flyout {{
      position: fixed;
      left: 66px;
      top: 56px;
      min-width: 204px;
      background: var(--ws-sidebar);
      border: 1px solid rgba(255,255,255,0.16);
      border-radius: 10px;
      padding: 6px;
      box-shadow: 0 12px 28px rgba(15, 23, 42, 0.36);
      z-index: 150;
      opacity: 0;
      visibility: hidden;
      pointer-events: none;
      transform: translateX(-4px);
      transition: opacity 130ms ease-out, transform 130ms ease-out, visibility 130ms step-end;
    }}
    .ws-flyout::before {{
      content: "";
      position: absolute;
      left: -28px;
      top: -8px;
      width: 28px;
      height: calc(100% + 16px);
    }}
    .ws-flyout-title {{
      display: block;
      padding: 6px 10px;
      font-weight: 700;
      font-size: 13px;
      color: #ffffff;
      text-decoration: none;
      border-radius: 6px;
    }}
    .ws-flyout-title:hover {{ background: var(--ws-sidebar-hover); }}
    .ws-flyout-subs {{
      margin-top: 4px;
      padding-top: 2px;
      display: flex;
      flex-direction: column;
      gap: 2px;
    }}
    .ws-flyout-link {{
      display: flex;
      align-items: center;
      gap: 8px;
      padding: 6px 10px;
      border-radius: 6px;
      color: #cbd5e1;
      text-decoration: none;
      font-size: 12.5px;
      white-space: nowrap;
      transition: background-color 110ms ease-out, color 110ms ease-out;
    }}
    .ws-flyout-link:hover {{ background: var(--ws-sidebar-hover); color: #ffffff; }}
    .ws-flyout-link.is-current {{ color: var(--ws-subactive); font-weight: 600; background: rgba(255,255,255,0.06); }}

    /* Minimized Floating-Icons Sidebar Mode */
    html.ws-sidebar-collapsed .ws-sidebar {{
      width: 68px;
    }}
    html.ws-sidebar-collapsed .ws-sidebar-nav {{
      padding: 12px 6px 16px;
      align-items: center;
      overflow-y: auto;
      overflow-x: hidden;
      min-height: 0;
    }}
    html.ws-sidebar-collapsed .ws-nav-group {{
      width: 100%;
      display: flex;
      justify-content: center;
    }}
    html.ws-sidebar-collapsed .ws-nav-row {{
      justify-content: center;
    }}
    html.ws-sidebar-collapsed .ws-nav-link {{
      flex: 0 0 auto;
      width: 44px;
      height: 44px;
      padding: 0;
      justify-content: center;
      border-radius: 12px;
      background: transparent;
    }}
    html.ws-sidebar-collapsed .ws-nav-icon-badge {{
      width: 36px;
      height: 36px;
      border-radius: 10px;
    }}
    html.ws-sidebar-collapsed .ws-nav-link:hover {{
      background: var(--ws-sidebar-hover);
    }}
    html.ws-sidebar-collapsed .ws-nav-link.is-active {{
      background: var(--ws-accent);
    }}
    html.ws-sidebar-collapsed .ws-nav-label,
    html.ws-sidebar-collapsed .ws-nav-caret,
    html.ws-sidebar-collapsed .ws-nav-section,
    html.ws-sidebar-collapsed .ws-subnav,
    html.ws-sidebar-collapsed .ws-nav-group.is-open > .ws-subnav,
    html.ws-sidebar-collapsed .ws-collapse-label {{
      display: none;
    }}
    html:not(.ws-sidebar-collapsed) .ws-flyout {{
      display: none !important;
    }}
    html.ws-sidebar-collapsed .ws-nav-group:hover > .ws-flyout,
    html.ws-sidebar-collapsed .ws-nav-group:focus-within > .ws-flyout {{
      opacity: 1;
      visibility: visible;
      pointer-events: auto;
      transform: translateX(0);
      transition: opacity 130ms ease-out, transform 130ms ease-out, visibility 0s linear;
    }}
    html.ws-sidebar-collapsed .ws-sidebar-footer {{
      width: 100%;
      padding: 10px 6px 12px;
      display: flex;
      justify-content: center;
      background: var(--ws-sidebar);
      box-sizing: border-box;
    }}
    html.ws-sidebar-collapsed .ws-sidebar-collapse-btn {{
      width: 44px;
      height: 44px;
      padding: 0;
      justify-content: center;
      border-radius: 12px;
      background: rgba(255,255,255,0.08);
      border: 1px solid rgba(255,255,255,0.16);
    }}
    html.ws-sidebar-collapsed .ws-sidebar-collapse-btn:hover {{
      background: var(--ws-sidebar-hover);
      border-color: rgba(255,255,255,0.3);
    }}

    .ws-main {{
      flex: 1;
      min-width: 0;
      padding: 26px 32px 48px;
      max-width: 1440px;
    }}
    .ws-page-header {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 16px;
      margin-bottom: 22px;
    }}
    .ws-page-title {{
      font-size: 23px;
      font-weight: 700;
      margin: 0;
      display: flex;
      align-items: center;
      gap: 10px;
    }}
    .ws-card {{
      background: var(--ws-surface);
      border: 1px solid var(--ws-border);
      border-radius: 10px;
      padding: 20px 22px;
    }}
    .ws-card-title {{
      font-size: 15px;
      font-weight: 700;
      margin: 0 0 14px;
      padding-bottom: 10px;
      border-bottom: 1px solid var(--ws-border);
      display: flex;
      align-items: center;
      gap: 8px;
    }}
    .ws-icon-box {{
      width: 34px;
      height: 34px;
      border-radius: 8px;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      flex-shrink: 0;
      border: 1px solid #e2e8f0;
      background: #f8fafc;
    }}
    .ws-status-label {{
      display: inline-flex;
      align-items: center;
      gap: 5px;
      font-size: 12px;
      font-weight: 600;
      white-space: nowrap;
    }}
    .ws-status-ok {{ color: #15803d; }}
    .ws-status-info {{ color: #0369a1; }}
    .ws-status-warn {{ color: #b45309; }}
    .ws-status-muted {{ color: #64748b; }}
    .ws-grid-2 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 20px; }}
    .ws-grid-3 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 20px; }}
    .ws-grid-4 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 16px; }}
    .ws-btn {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 6px;
      padding: 8px 15px;
      border-radius: 6px;
      border: 1px solid var(--ws-border);
      background: #fff;
      color: var(--ws-ink);
      font-family: inherit;
      font-size: 13px;
      font-weight: 600;
      cursor: pointer;
      text-decoration: none;
      white-space: nowrap;
      transition: background 140ms ease, border-color 140ms ease, transform 140ms ease;
    }}
    .ws-btn:hover {{ background: #f1f5f9; border-color: #cbd5e1; }}
    .ws-btn-primary {{
      background: var(--ws-accent);
      border-color: var(--ws-accent);
      color: #fff;
    }}
    .ws-btn-primary:hover {{ background: var(--ws-accent-hover); border-color: var(--ws-accent-hover); color: #fff; }}
    .ws-btn-dark {{
      background: #0f172a;
      border-color: #0f172a;
      color: #fff;
    }}
    .ws-btn-dark:hover {{ background: #1e293b; color: #fff; }}
    .ws-btn-danger {{ color: var(--ws-danger); border-color: #fecaca; background: #fff; }}
    .ws-btn-danger:hover {{ background: #fef2f2; }}
    .ws-btn-sm {{ padding: 5px 10px; font-size: 12px; }}
    .ws-input, .ws-select, .ws-textarea {{
      width: 100%;
      padding: 8px 11px;
      border: 1px solid #cbd5e1;
      border-radius: 6px;
      font: inherit;
      background: #fff;
      color: var(--ws-ink);
    }}
    .ws-input:focus, .ws-select:focus, .ws-textarea:focus {{
      outline: 2px solid rgba(180, 83, 9, 0.25);
      border-color: var(--ws-accent);
    }}
    .ws-label {{
      display: block;
      font-size: 13px;
      font-weight: 600;
      margin-bottom: 5px;
      color: #334155;
    }}
    .ws-field {{ margin-bottom: 15px; }}
    .ws-table-wrap {{
      background: #fff;
      border: 1px solid var(--ws-border);
      border-radius: 8px;
      overflow-x: auto;
    }}
    table.ws-table {{
      width: 100%;
      border-collapse: collapse;
      text-align: left;
    }}
    table.ws-table th {{
      padding: 10px 14px;
      font-size: 12px;
      font-weight: 600;
      color: #475569;
      background: #f8fafc;
      border-bottom: 1px solid var(--ws-border);
      white-space: nowrap;
    }}
    table.ws-table td {{
      padding: 11px 14px;
      border-bottom: 1px solid #f1f5f9;
      vertical-align: top;
    }}
    table.ws-table tr:last-child td {{ border-bottom: none; }}
    table.ws-table tbody tr:hover {{ background: #f8fafc; }}
    .ws-row-actions {{
      margin-top: 4px;
      font-size: 12px;
      color: var(--ws-muted);
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
    }}
    .ws-row-actions a, .ws-row-actions button {{
      color: #475569;
      text-decoration: none;
      background: none;
      border: none;
      padding: 0;
      font: inherit;
      cursor: pointer;
    }}
    .ws-row-actions a:hover, .ws-row-actions button:hover {{ color: var(--ws-accent); text-decoration: underline; }}
    .ws-tabs {{
      display: inline-flex;
      gap: 4px;
      padding: 4px;
      background: #e2e8f0;
      border-radius: 8px;
      margin-bottom: 16px;
      flex-wrap: wrap;
    }}
    .ws-tab {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 6px 12px;
      border-radius: 6px;
      font-size: 13px;
      font-weight: 500;
      color: #475569;
      text-decoration: none;
      white-space: nowrap;
    }}
    .ws-tab.is-active {{ background: #fff; color: var(--ws-ink); font-weight: 600; box-shadow: 0 1px 2px rgba(15,23,42,0.06); }}
    .ws-segmented {{
      display: inline-flex;
      align-items: center;
      gap: 4px;
      padding: 4px;
      background: #f1f5f9;
      border: 1px solid var(--ws-border);
      border-radius: 8px;
      flex-wrap: wrap;
    }}
    .ws-seg-btn {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 6px 12px;
      border-radius: 6px;
      border: none;
      background: transparent;
      color: #475569;
      font: inherit;
      font-size: 12.5px;
      font-weight: 600;
      cursor: pointer;
      white-space: nowrap;
      transition: background 140ms ease, color 140ms ease, box-shadow 140ms ease;
    }}
    .ws-seg-btn:hover {{ color: #0f172a; }}
    .ws-seg-btn.is-active {{
      background: #ffffff;
      color: #0f172a;
      box-shadow: 0 1px 2px rgba(15,23,42,0.08);
    }}
    .ws-action-menu {{
      position: relative;
      display: inline-block;
    }}
    .ws-action-menu > summary {{
      list-style: none;
    }}
    .ws-action-menu > summary::-webkit-details-marker {{
      display: none;
    }}
    .ws-action-dropdown {{
      position: absolute;
      right: 0;
      top: calc(100% + 6px);
      min-width: 190px;
      background: #ffffff;
      border: 1px solid var(--ws-border);
      border-radius: 9px;
      padding: 6px;
      box-shadow: 0 12px 28px rgba(15,23,42,0.14);
      z-index: 90;
      display: flex;
      flex-direction: column;
      gap: 2px;
    }}
    .ws-action-item {{
      display: flex;
      align-items: center;
      gap: 8px;
      width: 100%;
      padding: 7px 10px;
      border: none;
      background: transparent;
      border-radius: 6px;
      color: #1e293b;
      font: inherit;
      font-size: 12.5px;
      font-weight: 500;
      text-decoration: none;
      text-align: left;
      cursor: pointer;
      white-space: nowrap;
    }}
    .ws-action-item:hover {{
      background: #f1f5f9;
      color: #0f172a;
    }}
    .ws-action-item.is-danger {{
      color: #dc2626;
    }}
    .ws-action-item.is-danger:hover {{
      background: #fef2f2;
    }}
    .ws-notice {{
      padding: 11px 16px;
      border-radius: 6px;
      margin-bottom: 18px;
      font-size: 13.5px;
      font-weight: 500;
      border: 1px solid;
    }}
    .ws-notice-success {{ background: #f0fdf4; border-color: #bbf7d0; color: #166534; }}
    .ws-notice-error {{ background: #fef2f2; border-color: #fecaca; color: #991b1b; }}
    .ws-notice-info {{ background: #fffbeb; border-color: #fde68a; color: #92400e; }}
    .ws-muted {{ color: var(--ws-muted); font-size: 12.5px; }}
    @media (max-width: 680px) {{
      .ws-layout {{ flex-direction: column; }}
      .ws-sidebar, html.ws-sidebar-collapsed .ws-sidebar {{
        width: 100%; height: auto; position: static; flex-direction: row; overflow-x: auto; padding: 0;
      }}
      .ws-sidebar-nav, html.ws-sidebar-collapsed .ws-sidebar-nav {{
        flex-direction: row; overflow-x: auto; padding: 8px 10px; width: 100%;
      }}
      html.ws-sidebar-collapsed .ws-nav-group {{ width: auto; }}
      html.ws-sidebar-collapsed .ws-nav-link {{ width: auto; padding: 8px 12px; height: auto; }}
      html.ws-sidebar-collapsed .ws-nav-label {{ display: inline; }}
      .ws-subnav, .ws-nav-caret, .ws-nav-section, .ws-flyout, html.ws-sidebar-collapsed .ws-nav-group:hover > .ws-flyout, .ws-sidebar-footer {{ display: none; }}
      .ws-main {{ padding: 18px 16px; }}
    }}
  </style>
</head>
<body>
  <header class="ws-topbar">
    <div style="display:flex;align-items:center;gap:8px;">
      <a href="/ws-admin/" style="display:flex;align-items:center;gap:9px;font-weight:700;font-family:'Plus Jakarta Sans',sans-serif;padding-left:2px;">
        <img src="/public/assets/aistudio/workshop_ms_8a71a585.png" alt="Workshop" style="width:26px;height:26px;object-fit:contain;filter:drop-shadow(0 0 8px rgba(56,189,248,0.6));" />
        <span style="font-size:15px;letter-spacing:-0.01em;">Workshop</span>
      </a>
      <a href="/" target="_blank" rel="noopener" style="display:inline-flex;align-items:center;gap:5px;">
        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M3.6 9h16.8M3.6 15h16.8M12 3a13 13 0 0 1 0 18M12 3a13 13 0 0 0 0 18"/></svg>
        <span>Visit Site</span>
      </a>
      <a href="/ws-admin/post-new" style="display:inline-flex;align-items:center;gap:5px;">
        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>
        <span>New Post</span>
      </a>
      <a href="/ws-admin/app-studio" style="display:inline-flex;align-items:center;gap:5px;">
        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="4" y="4" width="16" height="16" rx="2.5"/><path d="M9 9l3 3-3 3M13 15h3"/></svg>
        <span>Studio</span>
      </a>
      <a href="/ws-admin/public-html" style="display:inline-flex;align-items:center;gap:5px;">
        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/></svg>
        <span>Public html</span>
      </a>
    </div>
    <div style="display:flex;align-items:center;gap:10px;">
      <a href="/ws-admin/profile" style="display:inline-flex;align-items:center;gap:6px;">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="8" r="4"/><path d="M5 20a7 7 0 0 1 14 0"/></svg>
        <span>{esc_html(current_user.get('display_name', 'Admin'))}</span>
      </a>
      <a href="/ws-login?action=logout">Log Out</a>
    </div>
  </header>
  <div class="ws-layout">
    <aside class="ws-sidebar" aria-label="Workshop Admin Navigation">
      <nav class="ws-sidebar-nav" aria-label="Main Menu">
        {''.join(sidebar_items)}
      </nav>
      <div class="ws-sidebar-footer">
        <button type="button" id="ws_sidebar_collapse_btn" class="ws-sidebar-collapse-btn" onclick="wsToggleSidebar()" title="Expand or Minimize Sidebar" aria-label="Toggle Full or Icon Sidebar">
          {toggle_icon}
          <span class="ws-collapse-label">Minimize Menu</span>
        </button>
      </div>
    </aside>
    <script>
      (function() {{
        try {{
          var saved = JSON.parse(localStorage.getItem('ws_nav_open_keys') || '{{}}');
          Object.keys(saved).forEach(function(k) {{
            var grp = document.querySelector('.ws-nav-group[data-nav-key="' + k + '"]');
            if (!grp || grp.classList.contains('is-active-group')) return;
            grp.classList.toggle('is-open', !!saved[k]);
            var caret = grp.querySelector('.ws-nav-caret');
            if (caret) caret.setAttribute('aria-expanded', saved[k] ? 'true' : 'false');
          }});
        }} catch (e) {{}}
        var sid = {repr(current_user.get("_session_id", ""))};
        if (sid) {{
          try {{ sessionStorage.setItem("ws_sid", sid); }} catch (e) {{}}
        }} else {{
          try {{ sid = sessionStorage.getItem("ws_sid") || ""; }} catch (e) {{}}
        }}
        if (sid) {{
          document.querySelectorAll('.ws-sidebar a[href^="/ws-admin"], .ws-sidebar a[href^="/wp-admin"], .ws-topbar a[href^="/ws-admin"], .ws-topbar a[href^="/wp-admin"]').forEach(function(a) {{
            var href = a.getAttribute('href');
            if (!href || href.indexOf('ws_sid=') !== -1) return;
            a.setAttribute('href', href + (href.indexOf('?') === -1 ? '?' : '&') + 'ws_sid=' + encodeURIComponent(sid));
          }});
        }}
        var navEl = document.querySelector('.ws-sidebar-nav');
        if (navEl) {{
          try {{
            var sTop = parseInt(sessionStorage.getItem('ws_sidebar_scroll') || '0', 10);
            if (!isNaN(sTop) && sTop > 0) navEl.scrollTop = sTop;
          }} catch (e) {{}}
          var saveScroll = function() {{
            try {{ sessionStorage.setItem('ws_sidebar_scroll', String(navEl.scrollTop)); }} catch (e) {{}}
          }};
          navEl.addEventListener('click', saveScroll, {{ passive: true }});
          window.addEventListener('pagehide', saveScroll, {{ passive: true }});
        }}
        requestAnimationFrame(function() {{
          requestAnimationFrame(function() {{
            document.documentElement.classList.remove('ws-no-anim');
          }});
        }});
      }})();
    </script>
    <main class="ws-main">
      {notice_html}
      {content_html}
    </main>
  </div>
  <script>
    function wsToggleSidebar() {{
      var root = document.documentElement;
      var willCollapse = !root.classList.contains("ws-sidebar-collapsed");
      if (willCollapse) {{
        root.classList.add("ws-sidebar-collapsed");
      }} else {{
        root.classList.remove("ws-sidebar-collapsed");
      }}
      try {{ localStorage.setItem("ws_sidebar_collapsed", willCollapse ? "1" : "0"); }} catch (e) {{}}
    }}
    function wsToggleNavGroup(ev, key) {{
      if (ev) {{ ev.preventDefault(); ev.stopPropagation(); }}
      var grp = document.querySelector('.ws-nav-group[data-nav-key="' + key + '"]');
      if (!grp) return;
      var willOpen = !grp.classList.contains('is-open');
      grp.classList.toggle('is-open', willOpen);
      var btn = grp.querySelector('.ws-nav-caret');
      if (btn) btn.setAttribute('aria-expanded', willOpen ? 'true' : 'false');
      try {{
        var saved = JSON.parse(localStorage.getItem('ws_nav_open_keys') || '{{}}');
        saved[key] = willOpen;
        localStorage.setItem('ws_nav_open_keys', JSON.stringify(saved));
      }} catch (e) {{}}
    }}
    (function() {{
      document.addEventListener('click', function(e) {{
        document.querySelectorAll('details.ws-action-menu[open]').forEach(function(det) {{
          if (!det.contains(e.target)) det.removeAttribute('open');
        }});
      }});
    }})();
    document.querySelectorAll('.ws-nav-group').forEach(function(grp) {{
      grp.addEventListener('mouseenter', function() {{
        if (!document.documentElement.classList.contains('ws-sidebar-collapsed')) return;
        var flyout = grp.querySelector('.ws-flyout');
        if (!flyout) return;
        var rect = grp.getBoundingClientRect();
        var fh = flyout.offsetHeight || 160;
        var maxTop = window.innerHeight - fh - 12;
        flyout.style.top = Math.max(52, Math.min(maxTop, rect.top)) + 'px';
      }});
    }});
    (function() {{
      var sid = {repr(current_user.get("_session_id", ""))};
      if (sid) {{
        try {{ sessionStorage.setItem("ws_sid", sid); }} catch (e) {{}}
      }} else {{
        try {{ sid = sessionStorage.getItem("ws_sid") || ""; }} catch (e) {{}}
      }}
      if (!sid) return;
      document.querySelectorAll('a[href^="/ws-admin"], a[href^="/wp-admin"]').forEach(function(a) {{
        var href = a.getAttribute('href');
        if (!href || href.indexOf('ws_sid=') !== -1) return;
        a.setAttribute('href', href + (href.indexOf('?') === -1 ? '?' : '&') + 'ws_sid=' + encodeURIComponent(sid));
      }});
      document.querySelectorAll('form').forEach(function(f) {{
        var act = f.getAttribute('action') || '';
        if (act.indexOf('/ws-admin') === 0 || act.indexOf('/wp-admin') === 0 || !act) {{
          if (act.indexOf('ws_sid=') === -1) {{
            f.setAttribute('action', (act || window.location.pathname) + ((act || window.location.pathname).indexOf('?') === -1 ? '?' : '&') + 'ws_sid=' + encodeURIComponent(sid));
          }}
        }}
      }});
    }})();
  </script>
</body>
</html>"""


def render_login_page(
    site_title: str,
    error: str = "",
    message: str = "",
    redirect_to: str = "/ws-admin/",
    mode: str = "login",
    reset_key: str = "",
    allow_remember: bool = True,
    active_user: Optional[dict[str, Any]] = None,
) -> str:
    err_html = f'<div style="background:#fef2f2;border:1px solid #fecaca;color:#991b1b;padding:10px 14px;border-radius:6px;margin-bottom:16px;font-size:13px;">{esc_html(error)}</div>' if error else ""
    msg_html = f'<div style="background:#f0fdf4;border:1px solid #bbf7d0;color:#166534;padding:10px 14px;border-radius:6px;margin-bottom:16px;font-size:13px;">{esc_html(message)}</div>' if message else ""

    active_banner = ""
    if active_user and mode == "login":
        u_name = str(active_user.get("display_name") or active_user.get("user_login") or "User")
        u_role = str(active_user.get("user_role") or "user").title()
        active_banner = f"""
        <div style="margin-bottom:16px;padding:12px 14px;border-radius:8px;background:#f8fafc;border:1px solid #cbd5e1;font-size:13px;">
          <div style="font-weight:700;color:#0f172a;margin-bottom:6px;">Active session: {esc_html(u_name)} ({esc_html(u_role)})</div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <a href="{esc_url(redirect_to)}" style="flex:1;text-align:center;background:#0f172a;color:#fff;padding:7px 10px;border-radius:6px;text-decoration:none;font-weight:600;font-size:12.5px;">Open Dashboard →</a>
            <a href="/ws-login?action=forget" style="flex:1;text-align:center;background:#fff;border:1px solid #fca5a5;color:#b91c1c;padding:7px 10px;border-radius:6px;text-decoration:none;font-weight:600;font-size:12.5px;">Unsave &amp; Log Out</a>
          </div>
        </div>
        """

    if mode == "register":
        form_html = """
        <form method="post" action="/ws-login?action=register">
          <label for="reg_user">Username</label>
          <input id="reg_user" type="text" name="user_login" required autocomplete="username" />
          <label for="reg_email">Email</label>
          <input id="reg_email" type="email" name="user_email" required autocomplete="email" />
          <label for="reg_pass">Strong Password <span style="font-weight:400;color:#64748b;font-size:12px;">(10+ chars, A-Z, a-z, 0-9, symbol)</span></label>
          <div style="display:flex;gap:6px;margin-bottom:14px;">
            <input id="reg_pass" type="password" name="user_pass" required autocomplete="new-password" style="margin-bottom:0;flex:1;" />
            <button type="button" class="btn-sub" onclick="wsGenStrong('reg_pass');">Generate</button>
          </div>
          <button type="submit" class="btn-primary">Register Account</button>
        </form>
        <p style="text-align:center;margin:14px 0 0;font-size:13px;"><a href="/ws-login" style="color:#b45309;text-decoration:none;">Already have an account? Log In</a></p>
        """
    elif mode == "lostpassword":
        form_html = """
        <form method="post" action="/ws-login?action=lostpassword">
          <label for="lost_user">Username or Email Address</label>
          <input id="lost_user" type="text" name="user_login" required />
          <button type="submit" class="btn-primary">Get Password Reset Link</button>
        </form>
        <p style="text-align:center;margin:14px 0 0;font-size:13px;"><a href="/ws-login" style="color:#b45309;text-decoration:none;">← Back to Log In</a></p>
        """
    elif mode == "rp":
        form_html = f"""
        <form method="post" action="/ws-login?action=rp">
          <input type="hidden" name="key" value="{esc_attr(reset_key)}" />
          <label for="rp_pass">New Strong Password <span style="font-weight:400;color:#64748b;font-size:12px;">(10+ chars, A-Z, a-z, 0-9, symbol)</span></label>
          <div style="display:flex;gap:6px;margin-bottom:14px;">
            <input id="rp_pass" type="password" name="new_pass" required autocomplete="new-password" style="margin-bottom:0;flex:1;" />
            <button type="button" class="btn-sub" onclick="wsGenStrong('rp_pass');">Generate</button>
          </div>
          <button type="submit" class="btn-primary">Save Strong Password</button>
        </form>
        """
    else:
        if allow_remember:
            save_controls_html = """
            <div style="display:flex;flex-direction:column;gap:8px;margin-bottom:16px;padding:10px 12px;border-radius:8px;background:#f8fafc;border:1px solid #e2e8f0;">
              <label style="display:flex;align-items:center;gap:8px;margin:0;font-size:13px;font-weight:600;color:#0f172a;cursor:pointer;">
                <input id="rememberme" type="checkbox" name="rememberme" value="forever" style="margin:0;width:auto;" />
                Save login session on this browser (14 days)
              </label>
              <label style="display:flex;align-items:center;gap:8px;margin:0;font-size:12.5px;font-weight:400;color:#475569;cursor:pointer;">
                <input id="ws_save_username" type="checkbox" style="margin:0;width:auto;" />
                Remember username on this device
              </label>
              <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;padding-top:4px;border-top:1px solid #e2e8f0;">
                <a href="/ws-login?action=lostpassword" style="color:#b45309;text-decoration:none;font-size:12.5px;font-weight:500;">Lost your password?</a>
                <button type="button" onclick="wsUnsaveBrowser();" style="border:none;background:transparent;color:#b91c1c;font-size:12.5px;font-weight:600;cursor:pointer;padding:0;">Unsave / Clear Saved</button>
              </div>
            </div>
            """
        else:
            save_controls_html = """
            <div style="margin-bottom:16px;padding:10px 12px;border-radius:8px;background:#fff7ed;border:1px solid #fed7aa;font-size:12.5px;color:#9a3412;">
              <div style="font-weight:700;margin-bottom:3px;">Unsaved Login Mode Active</div>
              <div>Administrator policy keeps logins unsaved. Your session clears automatically when the browser closes.</div>
              <div style="display:flex;align-items:center;justify-content:space-between;margin-top:8px;">
                <a href="/ws-login?action=lostpassword" style="color:#b45309;text-decoration:none;font-weight:600;">Lost your password?</a>
                <button type="button" onclick="wsUnsaveBrowser();" style="border:none;background:transparent;color:#9a3412;font-weight:700;cursor:pointer;padding:0;text-decoration:underline;">Clear Now</button>
              </div>
            </div>
            """
        ac_user = "username" if allow_remember else "off"
        ac_pass = "current-password" if allow_remember else "off"
        form_html = f"""
        {active_banner}
        <form method="post" action="/ws-login" id="wsLoginForm" autocomplete="{'on' if allow_remember else 'off'}">
          <input type="hidden" name="redirect_to" value="{esc_attr(redirect_to)}" />
          <label for="user_login">Username or Email Address</label>
          <input id="user_login" type="text" name="log" value="" placeholder="Enter username or email" required autocomplete="{ac_user}" />
          <label for="user_pass">Password</label>
          <div style="position:relative;margin-bottom:14px;">
            <input id="user_pass" type="password" name="pwd" value="" placeholder="Enter strong password" required autocomplete="{ac_pass}" style="margin-bottom:0;padding-right:58px;" />
            <button type="button" onclick="var p=document.getElementById('user_pass');if(p.type==='password'){{p.type='text';this.textContent='Hide';}}else{{p.type='password';this.textContent='Show';}}" style="position:absolute;right:8px;top:50%;transform:translateY(-50%);border:none;background:transparent;color:#64748b;font-size:12px;font-weight:600;cursor:pointer;padding:4px 6px;">Show</button>
          </div>
          {save_controls_html}
          <div style="margin-bottom:14px;padding:8px 12px;background:#f8fafc;border:1px dashed #cbd5e1;border-radius:6px;font-size:12px;color:#475569;">
            <strong>Default Admin Credentials:</strong> Username <code style="background:#e2e8f0;padding:1px 4px;border-radius:3px;">admin</code> &middot; Password <code style="background:#e2e8f0;padding:1px 4px;border-radius:3px;">Workshop@2026!</code>
          </div>
          <button type="submit" class="btn-primary">Sign In with Password</button>
        </form>
        """

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Log In ‹ {esc_html(site_title)} — Workshop</title>
  <link rel="icon" type="image/png" href="/ws-admin/images/workshop-logo.png" />
  <link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600&family=Plus+Jakarta+Sans:wght@700;800&display=swap" rel="stylesheet" />
  <style>
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      min-height: 100vh;
      display: flex;
      align-items: center;
      justify-content: center;
      background: #f1f5f9;
      font-family: 'DM Sans', system-ui, sans-serif;
      color: #0f172a;
      padding: 24px;
    }}
    .login-box {{
      width: 100%;
      max-width: 410px;
      background: #ffffff;
      border: 1px solid #e2e8f0;
      border-radius: 10px;
      padding: 28px 26px;
    }}
    h1 {{ font-family: 'Plus Jakarta Sans', sans-serif; font-size: 20px; margin: 12px 0 4px; text-align: center; }}
    label {{ display: block; font-size: 13px; font-weight: 600; margin-bottom: 5px; color: #334155; }}
    input[type=text], input[type=password], input[type=email] {{
      width: 100%; padding: 9px 12px; border: 1px solid #cbd5e1; border-radius: 6px; font: inherit; margin-bottom: 14px;
    }}
    .btn-primary {{
      width: 100%; padding: 10px 16px; border: none; border-radius: 6px;
      background: #b45309; color: #fff; font: inherit; font-weight: 600; cursor: pointer;
    }}
    .btn-primary:hover {{ background: #92400e; }}
    .btn-sub {{
      padding: 8px 12px; border: 1px solid #cbd5e1; border-radius: 6px;
      background: #f8fafc; color: #0f172a; font: inherit; font-size: 12.5px; font-weight: 600; cursor: pointer; white-space: nowrap;
    }}
    .btn-sub:hover {{ background: #e2e8f0; }}
  </style>
</head>
<body>
  <div class="login-box">
    <div style="text-align:center;">
      <img src="/ws-admin/images/workshop-logo.png" alt="Workshop" style="width:68px;height:68px;object-fit:contain;margin:0 auto 4px;" />
      <h1>Sign in to {esc_html(site_title)}</h1>
      <p style="margin:0 0 18px;font-size:13px;color:#64748b;">Workshop Administration</p>
    </div>
    {err_html}{msg_html}
    {form_html}
    <p style="text-align:center;margin:16px 0 0;font-size:13px;">
      <a href="/" style="color:#475569;text-decoration:none;">← Back to {esc_html(site_title)}</a>
    </p>
  </div>
  <script>
    function wsGenStrong(id) {{
      var u='ABCDEFGHJKLMNPQRSTUVWXYZ', l='abcdefghijkmnopqrstuvwxyz', d='23456789', s='!@#$%&*-_=+?';
      var all=u+l+d+s, arr=[u[Math.floor(Math.random()*u.length)], l[Math.floor(Math.random()*l.length)], d[Math.floor(Math.random()*d.length)], s[Math.floor(Math.random()*s.length)]];
      for (var i=4; i<16; i++) arr.push(all[Math.floor(Math.random()*all.length)]);
      arr.sort(function(){{ return Math.random()-0.5; }});
      var el = document.getElementById(id);
      if (el) {{ el.value = arr.join(''); el.type = 'text'; }}
    }}
    function wsUnsaveBrowser() {{
      try {{
        sessionStorage.removeItem("ws_sid");
        localStorage.removeItem("ws_saved_username");
      }} catch (e) {{}}
      window.location.href = "/ws-login?action=forget";
    }}
    (function() {{
      var allowRemember = {'true' if allow_remember else 'false'};
      if (window.location.search.indexOf("loggedout=true") !== -1 || window.location.search.indexOf("unsaved=true") !== -1 || !allowRemember) {{
        try {{
          sessionStorage.removeItem("ws_sid");
          if (window.location.search.indexOf("unsaved=true") !== -1 || !allowRemember) {{
            localStorage.removeItem("ws_saved_username");
          }}
        }} catch (e) {{}}
      }}
      if (allowRemember) {{
        var uInput = document.getElementById("user_login");
        var uChk = document.getElementById("ws_save_username");
        var lForm = document.getElementById("wsLoginForm");
        try {{
          var savedU = localStorage.getItem("ws_saved_username");
          if (savedU && uInput && !uInput.value) {{
            uInput.value = savedU;
            if (uChk) uChk.checked = true;
          }}
        }} catch (e) {{}}
        if (lForm) {{
          lForm.addEventListener("submit", function() {{
            try {{
              if (uChk && uChk.checked && uInput && uInput.value.trim()) {{
                localStorage.setItem("ws_saved_username", uInput.value.trim());
              }} else {{
                localStorage.removeItem("ws_saved_username");
              }}
            }} catch (e) {{}}
          }});
        }}
      }}
    }})();
  </script>
</body>
</html>"""
