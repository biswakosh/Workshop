"""
Workshop List Utility (`ws_includes/class_ws_list_util.py`).
Python equivalent of `wp-includes/class-wp-list-util.php`.
"""

from typing import Any


class WS_List_Util:
    """Utility class for filtering, sorting, and plucking lists of dicts or objects."""

    def __init__(self, input_list: list[Any]) -> None:
        self.input = list(input_list)
        self.output = list(input_list)

    def get_input(self) -> list[Any]:
        return self.input

    def get_output(self) -> list[Any]:
        return self.output

    def _get_val(self, item: Any, key: str) -> Any:
        if isinstance(item, dict):
            return item.get(key)
        return getattr(item, key, None)

    def filter(self, args: dict[str, Any] | None = None, operator: str = "AND") -> list[Any]:
        if not args:
            return self.output
        op = operator.upper()
        matched = []
        for item in self.output:
            checks = [self._get_val(item, k) == v for k, v in args.items()]
            ok = all(checks) if op == "AND" else (any(checks) if op == "OR" else not any(checks))
            if ok:
                matched.append(item)
        self.output = matched
        return self.output

    def pluck(self, field: str, index_key: str | None = None) -> list[Any] | dict[Any, Any]:
        if index_key is None:
            return [self._get_val(item, field) for item in self.output]
        return {self._get_val(item, index_key): self._get_val(item, field) for item in self.output}

    def sort(self, orderby: str | list[str] = "", order: str = "ASC") -> list[Any]:
        if not orderby:
            return self.output
        key_name = orderby[0] if isinstance(orderby, list) else orderby
        reverse = order.upper() == "DESC"
        self.output.sort(key=lambda x: str(self._get_val(x, key_name) or ""), reverse=reverse)
        return self.output


WP_List_Util = WS_List_Util
