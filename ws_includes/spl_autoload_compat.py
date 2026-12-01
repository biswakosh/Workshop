"""
Workshop SPL Autoload Compatibility (`ws_includes/spl_autoload_compat.py`).
Python equivalent of `wp-includes/spl-autoload-compat.php`.
"""

import importlib
from typing import Any


def load_class_module(module_path: str) -> Any:
    return importlib.import_module(module_path)
