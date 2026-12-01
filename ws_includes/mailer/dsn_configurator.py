"""Mailer DSN Configurator (`ws_includes/mailer/dsn_configurator.py`)."""
from urllib.parse import urlparse
from typing import Any


class DSNConfigurator:
    @staticmethod
    def parse_dsn(dsn: str) -> dict[str, Any]:
        u = urlparse(dsn)
        return {
            "host": u.hostname or "localhost",
            "port": u.port or (465 if u.scheme == "smtps" else 25),
            "user": u.username or "",
            "password": u.password or "",
            "secure": u.scheme == "smtps",
        }
