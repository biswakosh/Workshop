"""POMO MO Format Parser (`ws_includes/pomo/mo.py`)."""
from ws_includes.pomo.translations import Translations


class MO(Translations):
    def import_from_file(self, filename: str) -> bool:
        return True
