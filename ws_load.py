"""
Workshop Bootstrap File (`ws_load.py`).
Python equivalent of WordPress `wp-load.php`.

Defines ABSPATH, verifies `ws_config.py`, and loads `ws_settings.py`.
"""

from pathlib import Path

ABSPATH = Path(__file__).resolve().parent


def load_workshop(force: bool = False) -> None:
    """Locate ws_config.py and bootstrap the Workshop CMS runtime."""
    config_file = ABSPATH / "ws_config.py"
    if not config_file.exists():
        raise FileNotFoundError(
            "Workshop configuration file `ws_config.py` is missing. "
            "Copy `ws_config_sample.py` to `ws_config.py` to configure Workshop CMS."
        )
    import ws_settings
    ws_settings.bootstrap_workshop(force=force)
