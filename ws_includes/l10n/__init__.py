"""
Workshop Localization and Translation APIs (`ws_includes/l10n/__init__.py`).
Python equivalent of `wp-includes/l10n.php` and `wp-includes/l10n/`.
"""

from ws_includes.formatting import esc_attr, esc_html
from ws_includes.hooks import apply_filters
from ws_includes.l10n.class_ws_translation_controller import (
    WP_Translation_Controller,
    WS_Translation_Controller,
)

_controller = WS_Translation_Controller()
_translations: dict[str, dict[str, str]] = {}


def get_locale() -> str:
    """Retrieve the current locale."""
    from ws_includes.db import get_option
    return str(get_option("WPLANG", "en_US")) or "en_US"


def __(text: str, domain: str = "default") -> str:
    """Retrieve the translation of text."""
    if domain in _translations and text in _translations[domain]:
        return _translations[domain][text]
    translated = _controller.translate(text, domain=domain)
    return apply_filters("gettext", translated, text, domain)


def _e(text: str, domain: str = "default") -> None:
    """Display translated text."""
    print(__(text, domain), end="")


def _x(text: str, context: str, domain: str = "default") -> str:
    """Retrieve translated string with gettext context."""
    translated = _controller.translate(text, context=context, domain=domain)
    return apply_filters("gettext_with_context", translated, text, context, domain)


def _n(single: str, plural: str, number: int, domain: str = "default") -> str:
    """Retrieve the plural or single form based on the amount."""
    text = single if number == 1 else plural
    return apply_filters("ngettext", text, single, plural, number, domain)


def _nx(single: str, plural: str, number: int, context: str, domain: str = "default") -> str:
    """A hybrid of _n() and _x()."""
    text = single if number == 1 else plural
    return apply_filters("ngettext_with_context", text, single, plural, number, context, domain)


def esc_html__(text: str, domain: str = "default") -> str:
    """Retrieve the translation of text and escapes it for safe use in HTML output."""
    return esc_html(__(text, domain))


def esc_html_e(text: str, domain: str = "default") -> None:
    """Display translated text that has been escaped for safe use in HTML output."""
    print(esc_html__(text, domain), end="")


def esc_attr__(text: str, domain: str = "default") -> str:
    """Retrieve the translation of text and escapes it for safe use in an attribute."""
    return esc_attr(__(text, domain))


def esc_attr_e(text: str, domain: str = "default") -> None:
    """Display translated text that has been escaped for safe use in an attribute."""
    print(esc_attr__(text, domain), end="")


def load_textdomain(domain: str, mofile: str) -> bool:
    """Load a .mo or .po translation file for a domain."""
    return _controller.load_file(mofile, domain)


def load_plugin_textdomain(domain: str, deprecated: bool = False, plugin_rel_path: str = "") -> bool:
    """Load the plugin's translated strings."""
    return True


def load_theme_textdomain(domain: str, path: str = "") -> bool:
    """Load the theme's translated strings."""
    return True
