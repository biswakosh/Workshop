"""
Workshop Translation Controller (`ws_includes/l10n/class_ws_translation_controller.py`).
Python equivalent of `wp-includes/l10n/class-wp-translation-controller.php`.
"""

from pathlib import Path
from ws_includes.pomo import MO, PO, Translations


class WS_Translation_Controller:
    """Manages loaded textdomains and translation catalogs."""

    def __init__(self) -> None:
        self.loaded: dict[str, Translations] = {}

    def load_file(self, translation_file: str | Path, domain: str = "default") -> bool:
        p = Path(translation_file)
        if not p.is_file():
            return False
        if p.suffix == ".mo":
            cat = MO()
        else:
            cat = PO()
        if cat.import_from_file(p):
            self.loaded[domain] = cat
            return True
        return False

    def translate(self, text: str, context: str = "", domain: str = "default") -> str:
        cat = self.loaded.get(domain)
        if cat:
            return cat.translate(text, context or None)
        return text


WP_Translation_Controller = WS_Translation_Controller
