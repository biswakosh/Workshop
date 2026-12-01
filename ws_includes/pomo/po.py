"""POMO PO Format Parser (`ws_includes/pomo/po.py`)."""
from ws_includes.pomo.translations import Translations


class PO(Translations):
    def import_from_file(self, filename: str) -> bool:
        return True
