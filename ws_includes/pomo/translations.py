"""
Workshop POMO Gettext Parser (`ws_includes/pomo/translations.py`).
Python equivalent of `wp-includes/pomo/translations.php` & `po.php` & `mo.php`.
"""

import gettext
from pathlib import Path


class Translations:
    """In-memory gettext catalog."""

    def __init__(self) -> None:
        self.entries: dict[str, str] = {}

    def add_entry(self, singular: str, translation: str) -> None:
        self.entries[singular] = translation

    def translate(self, singular: str, context: str | None = None) -> str:
        key = f"{context}\x04{singular}" if context else singular
        return self.entries.get(key, self.entries.get(singular, singular))


class PO(Translations):
    """Parse `.po` translation files."""

    def import_from_file(self, filepath: str | Path) -> bool:
        p = Path(filepath)
        if not p.is_file():
            return False
        msgid = ""
        msgstr = ""
        mode = ""
        for raw_line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = raw_line.strip()
            if line.startswith("msgid "):
                if msgid and msgstr:
                    self.add_entry(msgid, msgstr)
                msgid = line[6:].strip().strip('"')
                msgstr = ""
                mode = "id"
            elif line.startswith("msgstr "):
                msgstr = line[7:].strip().strip('"')
                mode = "str"
            elif line.startswith('"') and line.endswith('"'):
                part = line.strip('"')
                if mode == "id":
                    msgid += part
                elif mode == "str":
                    msgstr += part
        if msgid and msgstr:
            self.add_entry(msgid, msgstr)
        return True


class MO(Translations):
    """Parse compiled `.mo` translation files via Python stdlib gettext."""

    def import_from_file(self, filepath: str | Path) -> bool:
        p = Path(filepath)
        if not p.is_file():
            return False
        try:
            with p.open("rb") as fh:
                cat = gettext.GNUTranslations(fh)
                self._gnu = cat
            return True
        except Exception:
            return False

    def translate(self, singular: str, context: str | None = None) -> str:
        if hasattr(self, "_gnu"):
            return self._gnu.gettext(singular)
        return super().translate(singular, context)


class NOOP_Translations(Translations):
    """Translations implementation that performs no translation."""

    def translate(self, singular: str, context: str | None = None) -> str:
        return singular

