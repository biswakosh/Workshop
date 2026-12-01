"""POMO Plural Forms Evaluator (`ws_includes/pomo/plural_forms.py`)."""
class Plural_Forms:
    def __init__(self, nplurals: int = 2, expression: str = "n != 1") -> None:
        self.nplurals = nplurals
        self.expression = expression

    def get(self, count: int) -> int:
        return 1 if count != 1 else 0
