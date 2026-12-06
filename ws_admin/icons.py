"""
Workshop Admin Crisp Inline SVG Icon Library (`ws_admin/icons.py`).
Provides clean, domain-authentic vector icons for frameworks, polyglot runtimes,
database engines, DNS registrars, file types, and UI affordances.
"""

from __future__ import annotations


def workshop_brand_logo(size: int = 34) -> str:
    """Return a crisp high-speed geometric SVG emblem for the Workshop framework."""
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 36 36" fill="none" '
        f'xmlns="http://www.w3.org/2000/svg" '
        f'style="flex-shrink:0;display:block;" aria-hidden="true">'
        '<rect x="1" y="1" width="34" height="34" rx="9" fill="#0F172A"/>'
        '<rect x="1.5" y="1.5" width="33" height="33" rx="8.5" stroke="#1E293B" stroke-width="1"/>'
        '<path d="M8.5 11.5L13.2 24.5L18 14.5L22.8 24.5L27.5 11.5" '
        'stroke="#FFFFFF" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>'
        '<path d="M15.5 9.5L19.5 6.5L18.2 10.5H21.2L16.5 14L17.8 10.2H15.5Z" fill="#F59E0B"/>'
        '</svg>'
    )


def ui_icon(name: str, size: int = 16, color: str = "currentColor") -> str:
    """Return a crisp inline SVG UI icon."""
    paths: dict[str, str] = {
        "dashboard": (
            '<rect x="3" y="3" width="7" height="9" rx="1.5"/>'
            '<rect x="14" y="3" width="7" height="5" rx="1.5"/>'
            '<rect x="14" y="12" width="7" height="9" rx="1.5"/>'
            '<rect x="3" y="16" width="7" height="5" rx="1.5"/>'
        ),
        "studio": (
            '<rect x="4" y="4" width="16" height="16" rx="2.5"/>'
            '<path d="M9 9l3 3-3 3M13 15h3"/>'
        ),
        "globe": (
            '<circle cx="12" cy="12" r="9"/>'
            '<path d="M3.6 9h16.8M3.6 15h16.8M12 3a13 13 0 0 1 0 18M12 3a13 13 0 0 0 0 18"/>'
        ),
        "folder": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/>',
        "folder-open": '<path d="m6 14 1.5-2.9A2 2 0 0 1 9.24 10H20a2 2 0 0 1 1.94 2.5l-1.54 6a2 2 0 0 1-1.95 1.5H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h3.9a2 2 0 0 1 1.69.9l.81 1.2a2 2 0 0 0 1.67.9H18a2 2 0 0 1 2 2v2"/>',
        "file": '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z"/><path d="M14 2v6h6"/>',
        "file-code": '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z"/><path d="M14 2v6h6M10 13l-2 2 2 2M14 13l2 2-2 2"/>',
        "zip": '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z"/><path d="M14 2v6h6M10 11h1M10 14h1M10 17h1M12 12.5h1M12 15.5h1"/>',
        "database": (
            '<ellipse cx="12" cy="5.5" rx="7.5" ry="2.8"/>'
            '<path d="M4.5 5.5v13c0 1.5 3.4 2.8 7.5 2.8s7.5-1.3 7.5-2.8v-13"/>'
            '<path d="M4.5 12c0 1.5 3.4 2.8 7.5 2.8s7.5-1.3 7.5-2.8"/>'
        ),
        "shield": '<path d="M12 3 4 6.5v5.2c0 5.1 3.4 9.1 8 10.3 4.6-1.2 8-5.2 8-10.3V6.5Z"/><path d="m9 12 2 2 4-4"/>',
        "activity": '<path d="M3 12h4l3-7 4 14 3-7h4"/>',
        "server": '<rect x="3" y="4" width="18" height="6" rx="1.5"/><rect x="3" y="14" width="18" height="6" rx="1.5"/><path d="M7 7h.01M7 17h.01"/>',
        "terminal": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="m7 9 3 3-3 3M13 15h4"/>',
        "code": '<polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/>',
        "play": '<polygon points="6 4 20 12 6 20 6 4"/>',
        "stop": '<rect x="6" y="6" width="12" height="12" rx="1.5"/>',
        "edit": '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/>',
        "trash": '<path d="M3 6h18M8 6V4h8v2M6 6l1 14h10l1-14"/>',
        "download": '<path d="M12 3v12m0 0-4-4m4 4 4-4M4 19h16"/>',
        "upload": '<path d="M12 15V3m0 0-4 4m4-4 4 4M4 19h16"/>',
        "plus": '<path d="M12 5v14M5 12h14"/>',
        "search": '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
        "external": '<path d="M15 3h6v6M10 14 21 3M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>',
        "settings": '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M4.9 4.9l2.1 2.1M17 17l2.1 2.1M2 12h3M19 12h3M4.9 19.1 7 17M17 7l2.1-2.1"/>',
        "key": '<circle cx="8" cy="15" r="4"/><path d="m11 12 8.5-8.5M16 7l2.5 2.5"/>',
        "layers": '<path d="m12 2 9 5-9 5-9-5Z"/><path d="m3 12 9 5 9-5M3 17l9 5 9-5"/>',
        "post": '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/>',
        "page": '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z"/><path d="M14 2v6h6M8 13h8M8 17h5"/>',
        "media": '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="8.5" cy="9.5" r="1.5"/><path d="m21 16-5-5-7 7"/>',
        "comment": '<path d="M21 14a2 2 0 0 1-2 2H8l-4 4V5a2 2 0 0 1 2-2h13a2 2 0 0 1 2 2Z"/>',
        "users": '<circle cx="9" cy="8" r="3.2"/><path d="M3 20v-1.5A4.5 4.5 0 0 1 7.5 14h3a4.5 4.5 0 0 1 4.5 4.5V20"/><circle cx="17" cy="9" r="2.2"/>',
        "plugin": '<path d="M9 3v4M15 3v4M6 7h12v4a6 6 0 0 1-12 0ZM12 17v4"/>',
        "palette": '<circle cx="12" cy="12" r="9"/><circle cx="9" cy="9" r="1.2" fill="currentColor"/><circle cx="15" cy="9" r="1.2" fill="currentColor"/><circle cx="9" cy="14.5" r="1.2" fill="currentColor"/>',
        "tag": '<path d="M20 12.5 12.5 20a2 2 0 0 1-2.8 0L3 13.3V3h10.3Z"/><circle cx="7.5" cy="7.5" r="1.2" fill="currentColor"/>',
        "check": '<circle cx="12" cy="12" r="9"/><path d="m8.5 12.5 2.5 2.5 4.5-5"/>',
        "pause": '<circle cx="12" cy="12" r="9"/><path d="M10 9v6M14 9v6"/>',
        "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
        "sliders": '<path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M2 14h4M10 8h4M18 16h4"/>',
        "box": '<path d="M21 8a2 2 0 0 0-1-1.7l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.7l7 4a2 2 0 0 0 2 0l7-4a2 2 0 0 0 1-1.7Z"/><path d="m3.3 7 8.7 5 8.7-5M12 22V12"/>',
        "up": '<path d="M12 19V5M5 12l7-7 7 7"/>',
        "link": '<path d="M10 13a5 5 0 0 0 7.1 0l2-2a5 5 0 0 0-7-7l-1 1M14 11a5 5 0 0 0-7.1 0l-2 2a5 5 0 0 0 7 7l1-1"/>',
    }
    body = paths.get(name, '<circle cx="12" cy="12" r="4"/>')
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'stroke="{color}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" '
        f'style="flex-shrink:0;display:inline-block;vertical-align:middle;" aria-hidden="true">{body}</svg>'
    )


def tech_icon(key: str, size: int = 24) -> str:
    """Return an authentic brand-style SVG emblem for frameworks & runtimes."""
    k = (key or "").lower().strip()
    if k in ("laravel", "blade"):
        inner = (
            '<rect width="24" height="24" rx="6" fill="#FEF2F2"/>'
            '<path d="M6 7.5 9.5 5.5 13 7.5v4l3.5-2 2.5 1.5v4l-5.5 3.2-4-2.3-3.5 2V7.5Z" '
            'fill="none" stroke="#EF4444" stroke-width="1.7" stroke-linejoin="round"/>'
            '<path d="M9.5 5.5v8.2M6 11.5l3.5 2M13 11.5l3.5 2" stroke="#EF4444" stroke-width="1.4" stroke-linejoin="round"/>'
        )
    elif k in ("react", "react-vite", "vite"):
        inner = (
            '<rect width="24" height="24" rx="6" fill="#ECFEFF"/>'
            '<circle cx="12" cy="12" r="1.8" fill="#06B6D4"/>'
            '<ellipse cx="12" cy="12" rx="8.2" ry="3.2" fill="none" stroke="#0891B2" stroke-width="1.4"/>'
            '<ellipse cx="12" cy="12" rx="8.2" ry="3.2" transform="rotate(60 12 12)" fill="none" stroke="#0891B2" stroke-width="1.4"/>'
            '<ellipse cx="12" cy="12" rx="8.2" ry="3.2" transform="rotate(120 12 12)" fill="none" stroke="#0891B2" stroke-width="1.4"/>'
        )
    elif k in ("nodejs", "nodejs-spa", "node", "express"):
        inner = (
            '<rect width="24" height="24" rx="6" fill="#F0FDF4"/>'
            '<path d="M12 3.5 19.2 7.7v8.6L12 20.5l-7.2-4.2V7.7Z" fill="#DCFCE7" stroke="#16A34A" stroke-width="1.6" stroke-linejoin="round"/>'
            '<text x="12" y="14.5" text-anchor="middle" font-family="JetBrains Mono,monospace" font-size="7.5" font-weight="800" fill="#15803D">JS</text>'
        )
    elif k in ("python", "flask", "django"):
        inner = (
            '<rect width="24" height="24" rx="6" fill="#EFF6FF"/>'
            '<path d="M12 4c-3.2 0-3 1.4-3 2.8v2.2h6v1H7.5C5.6 10 4 11.3 4 13.8s1.3 3.7 3 3.7h1.5v-2c0-1.6 1.3-3 3-3h4c1.3 0 2.5-1.1 2.5-2.5V6.8C18 5.2 16.5 4 12 4Z" fill="#2563EB"/>'
            '<path d="M12 20c3.2 0 3-1.4 3-2.8V15h-6v-1h7.5c1.9 0 3.5-1.3 3.5-3.8S18.7 6.5 17 6.5h-1.5v2c0 1.6-1.3 3-3 3h-4c-1.3 0-2.5 1.1-2.5 2.5v3.2C6 18.8 7.5 20 12 20Z" fill="#F59E0B" opacity="0.9"/>'
            '<circle cx="10.2" cy="6.6" r="0.9" fill="#FFFFFF"/>'
            '<circle cx="13.8" cy="17.4" r="0.9" fill="#FFFFFF"/>'
        )
    elif k in ("android-pwa", "android", "pwa"):
        inner = (
            '<rect width="24" height="24" rx="6" fill="#ECFDF5"/>'
            '<path d="M6.5 11.5a5.5 5.5 0 0 1 11 0v5a1.5 1.5 0 0 1-1.5 1.5h-8A1.5 1.5 0 0 1 6.5 16.5Z" fill="#10B981"/>'
            '<path d="M8.5 6.5 7 4.5M15.5 6.5 17 4.5" stroke="#059669" stroke-width="1.6" stroke-linecap="round"/>'
            '<circle cx="9.8" cy="9.5" r="0.9" fill="#FFFFFF"/>'
            '<circle cx="14.2" cy="9.5" r="0.9" fill="#FFFFFF"/>'
            '<path d="M6.5 12h11" stroke="#ECFDF5" stroke-width="1.1"/>'
        )
    elif k in ("php",):
        inner = (
            '<rect width="24" height="24" rx="6" fill="#EEF2FF"/>'
            '<ellipse cx="12" cy="12" rx="9" ry="5.5" fill="#6366F1"/>'
            '<text x="12" y="14.2" text-anchor="middle" font-family="Plus Jakarta Sans,sans-serif" font-size="7.2" font-weight="800" fill="#FFFFFF">php</text>'
        )
    elif k in ("typescript", "typescript_bun", "ts", "bun"):
        inner = (
            '<rect width="24" height="24" rx="6" fill="#2563EB"/>'
            '<text x="12" y="16" text-anchor="middle" font-family="Plus Jakarta Sans,sans-serif" font-size="9.5" font-weight="800" fill="#FFFFFF">TS</text>'
        )
    elif k in ("go", "golang"):
        inner = (
            '<rect width="24" height="24" rx="6" fill="#ECFEFF"/>'
            '<text x="12" y="15.2" text-anchor="middle" font-family="Plus Jakarta Sans,sans-serif" font-size="10" font-weight="800" font-style="italic" fill="#0891B2">GO</text>'
        )
    elif k in ("ruby", "rb"):
        inner = (
            '<rect width="24" height="24" rx="6" fill="#FEF2F2"/>'
            '<path d="M7 6h10l3.5 4.5L12 19 3.5 10.5Z" fill="#EF4444" stroke="#B91C1C" stroke-width="1.3" stroke-linejoin="round"/>'
            '<path d="M3.5 10.5h17M7 6l5 13 5-13" stroke="#FECACA" stroke-width="1.1"/>'
        )
    elif k in ("c_cpp", "c", "cpp"):
        inner = (
            '<rect width="24" height="24" rx="6" fill="#EFF6FF"/>'
            '<text x="12" y="15" text-anchor="middle" font-family="JetBrains Mono,monospace" font-size="8.2" font-weight="800" fill="#1D4ED8">C++</text>'
        )
    elif k in ("rust",):
        inner = (
            '<rect width="24" height="24" rx="6" fill="#FFF7ED"/>'
            '<circle cx="12" cy="12" r="6.5" fill="none" stroke="#C2410C" stroke-width="2" stroke-dasharray="3 1.5"/>'
            '<text x="12" y="15" text-anchor="middle" font-family="Plus Jakarta Sans,sans-serif" font-size="8.5" font-weight="800" fill="#9A3412">R</text>'
        )
    elif k in ("java",):
        inner = (
            '<rect width="24" height="24" rx="6" fill="#FFF7ED"/>'
            '<path d="M7 13h8v2.5a3.5 3.5 0 0 1-3.5 3.5h-1A3.5 3.5 0 0 1 7 15.5Z" fill="#EA580C"/>'
            '<path d="M15 13.5h1.8a1.5 1.5 0 0 1 0 3H15M9.5 6.5c0 1.5 1.5 2 1.5 3.5M12.5 5.5c0 1.5 1.5 2 1.5 3.5" stroke="#2563EB" stroke-width="1.4" stroke-linecap="round" fill="none"/>'
        )
    else:  # html5 / spa / static
        inner = (
            '<rect width="24" height="24" rx="6" fill="#FFF7ED"/>'
            '<path d="M5.5 4.5h13l-1.2 13-5.3 2-5.3-2Z" fill="#F97316"/>'
            '<path d="M9 9h6l-.3 2.5H9.5l.3 2.5 2.2.7 2.2-.7.2-1.5" fill="none" stroke="#FFFFFF" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>'
        )
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" '
        f'style="flex-shrink:0;display:inline-block;vertical-align:middle;" aria-hidden="true">{inner}</svg>'
    )


def db_engine_icon(engine: str, size: int = 28) -> str:
    """Return a distinctive brand-style SVG logo for each database engine."""
    eng = (engine or "sqlite").lower().strip()
    if eng == "sqlite":
        inner = (
            '<rect width="28" height="28" rx="7" fill="#E0F2FE"/>'
            '<ellipse cx="14" cy="8.5" rx="7.5" ry="2.8" fill="#0284C7"/>'
            '<path d="M6.5 8.5v11c0 1.6 3.4 2.8 7.5 2.8s7.5-1.2 7.5-2.8v-11" fill="#38BDF8" fill-opacity="0.35" stroke="#0369A1" stroke-width="1.5"/>'
            '<path d="M6.5 14c0 1.5 3.4 2.7 7.5 2.7s7.5-1.2 7.5-2.7" fill="none" stroke="#0369A1" stroke-width="1.3"/>'
        )
    elif eng == "mysql":
        inner = (
            '<rect width="28" height="28" rx="7" fill="#EFF6FF"/>'
            '<path d="M7 18.5c2.2-4.8 6.2-7.8 11.5-8.5-1.5 2.2-1.8 4.4-1.2 6.8" fill="none" stroke="#0284C7" stroke-width="2" stroke-linecap="round"/>'
            '<path d="M15 9.5c2-1.5 4.2-1.6 6-.5-1 1.6-2 2.8-3 3.5" fill="none" stroke="#F59E0B" stroke-width="1.8" stroke-linecap="round"/>'
            '<text x="14" y="22.5" text-anchor="middle" font-family="Plus Jakarta Sans,sans-serif" font-size="6.2" font-weight="800" fill="#0369A1">MySQL</text>'
        )
    elif eng == "mariadb":
        inner = (
            '<rect width="28" height="28" rx="7" fill="#FEF3C7"/>'
            '<path d="M6.5 17.5c1.8-4.2 5.2-6.8 9.2-7.2 2.2-.2 4.3.7 5.8 2.2-1.8.8-3.4 2.1-4.3 4.5" fill="none" stroke="#92400E" stroke-width="2" stroke-linecap="round"/>'
            '<circle cx="17.8" cy="12" r="1.1" fill="#78350F"/>'
            '<text x="14" y="23" text-anchor="middle" font-family="Plus Jakarta Sans,sans-serif" font-size="5.6" font-weight="800" fill="#78350F">MariaDB</text>'
        )
    elif eng in ("postgresql", "postgres"):
        inner = (
            '<rect width="28" height="28" rx="7" fill="#EEF2FF"/>'
            '<path d="M9 12.5c0-3 2.2-5 5-5s5 2 5 5c0 2.5-1.2 4.3-2.5 5.2v2.8c0 .8-.7 1.5-1.5 1.5s-1.5-.7-1.5-1.5v-2.2c-.8.1-1.7 0-2.5-.3" fill="#4F46E5" fill-opacity="0.2" stroke="#3730A3" stroke-width="1.6" stroke-linecap="round"/>'
            '<circle cx="12.2" cy="11.5" r="0.9" fill="#312E81"/>'
            '<circle cx="15.8" cy="11.5" r="0.9" fill="#312E81"/>'
        )
    elif eng in ("mssql", "sqlserver"):
        inner = (
            '<rect width="28" height="28" rx="7" fill="#FEF2F2"/>'
            '<ellipse cx="14" cy="9" rx="7" ry="2.4" fill="#DC2626"/>'
            '<path d="M7 9v9.5c0 1.4 3.1 2.5 7 2.5s7-1.1 7-2.5V9" fill="#FCA5A5" fill-opacity="0.35" stroke="#B91C1C" stroke-width="1.5"/>'
            '<text x="14" y="17.5" text-anchor="middle" font-family="JetBrains Mono,monospace" font-size="6.4" font-weight="800" fill="#991B1B">SQL</text>'
        )
    else:  # oracle
        inner = (
            '<rect width="28" height="28" rx="7" fill="#FEF2F2"/>'
            '<rect x="6" y="10" width="16" height="8" rx="4" fill="none" stroke="#DC2626" stroke-width="2.4"/>'
        )
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 28 28" '
        f'style="flex-shrink:0;display:inline-block;vertical-align:middle;" aria-hidden="true">{inner}</svg>'
    )


def registrar_icon(registrar: str, size: int = 16) -> str:
    """Return a crisp SVG icon for supported DNS & Domain registrars."""
    r = (registrar or "custom").lower().strip()
    if r == "cloudflare":
        inner = '<path d="M6.5 16.5h11.2a3.3 3.3 0 0 0 .4-6.6 4.8 4.8 0 0 0-9.2-1.2A3.8 3.8 0 0 0 6.5 16.5Z" fill="#F97316"/>'
    elif r == "namecheap":
        inner = '<path d="M5 17 9.5 7h2.7L7.7 17H5Zm6.8 0 4.5-10H19l-4.5 10h-2.7Z" fill="#EA580C"/>'
    elif r == "godaddy":
        inner = '<path d="M12 5a7 7 0 1 0 7 7h-5.5v2.4h2.8A4.4 4.4 0 1 1 12 7.6c1.4 0 2.6.6 3.4 1.6l1.8-1.7A6.9 6.9 0 0 0 12 5Z" fill="#0F766E"/>'
    elif r == "hostinger":
        inner = '<path d="M6 5h3.5v5.5h5V5H18v14h-3.5v-5.5h-5V19H6V5Z" fill="#7C3AED"/>'
    elif r == "porkbun":
        inner = '<circle cx="12" cy="12" r="7" fill="#EC4899"/><circle cx="10" cy="11.5" r="1.2" fill="#FFF"/><circle cx="14" cy="11.5" r="1.2" fill="#FFF"/>'
    elif r == "aws":
        inner = '<path d="M5 15.5c4.5 2.5 9.5 2.5 14 0M16.5 13.5l2.8 2-2 2.5" fill="none" stroke="#D97706" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
    else:
        inner = '<circle cx="12" cy="12" r="8" fill="none" stroke="#0284C7" stroke-width="1.8"/><path d="M4.5 12h15M12 4a11 11 0 0 1 0 16M12 4a11 11 0 0 0 0 16" fill="none" stroke="#0284C7" stroke-width="1.4"/>'
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" '
        f'style="flex-shrink:0;display:inline-block;vertical-align:middle;" aria-hidden="true">{inner}</svg>'
    )


def file_type_icon(filename: str, is_dir: bool = False, is_zip: bool = False, size: int = 18) -> str:
    """Return an icon matched to folder, ZIP archive, or file extension."""
    if is_dir:
        return (
            f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" style="flex-shrink:0;vertical-align:middle;" aria-hidden="true">'
            '<path d="M3 7a2 2 0 0 1 2-2h4.2l1.8 2H19a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z" fill="#FEF3C7" stroke="#D97706" stroke-width="1.7" stroke-linejoin="round"/>'
            '</svg>'
        )
    if is_zip:
        return (
            f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" style="flex-shrink:0;vertical-align:middle;" aria-hidden="true">'
            '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z" fill="#FFFBEB" stroke="#B45309" stroke-width="1.7" stroke-linejoin="round"/>'
            '<path d="M14 2v6h6M10 11h2M10 14h2M10 17h2" stroke="#B45309" stroke-width="1.7" stroke-linecap="round"/>'
            '</svg>'
        )
    low = (filename or "").lower()
    if low.endswith(".php"):
        return tech_icon("php", size)
    if low.endswith(".py"):
        return tech_icon("python", size)
    if low.endswith((".js", ".mjs", ".cjs")):
        return tech_icon("nodejs", size)
    if low.endswith((".ts", ".tsx")):
        return tech_icon("typescript", size)
    if low.endswith(".go"):
        return tech_icon("go", size)
    if low.endswith(".rb"):
        return tech_icon("ruby", size)
    if low.endswith((".html", ".htm")):
        return tech_icon("html5", size)
    if low.endswith((".css", ".scss", ".json", ".xml", ".sql", ".md", ".env", ".htaccess")):
        return ui_icon("file-code", size, "#0284C7")
    return ui_icon("file", size, "#64748B")
