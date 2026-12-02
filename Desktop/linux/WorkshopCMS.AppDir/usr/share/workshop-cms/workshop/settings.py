"""
Workshop CMS Settings (`workshop/settings.py`).
Django-style project settings wrapping ws_config.
"""

import ws_config

BASE_DIR = ws_config.BASE_DIR
SECRET_KEY = ws_config.WS_SECRET_KEY
DEBUG = ws_config.WS_DEBUG
ALLOWED_HOSTS = ["*"]

INSTALLED_APPS = [
    "ws_includes",
    "ws_compat",
    "ws_admin",
]

DATABASES = {
    "default": {
        "ENGINE": "sqlite3",
        "NAME": ws_config.WS_DB_PATH,
    }
}

STATIC_URL = "/ws-content/"
ROOT_URLCONF = "workshop.urls"
WSGI_APPLICATION = "workshop.wsgi.application"
