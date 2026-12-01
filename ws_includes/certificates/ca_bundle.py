"""
Workshop TLS Certificates & CA Bundle Helper (`ws_includes/certificates/ca_bundle.py`).
Python equivalent of `wp-includes/certificates/ca-bundle.crt`.
"""

import ssl
from pathlib import Path


def get_ca_bundle_path() -> str:
    """Return system or certifi CA bundle path for outbound HTTPS requests."""
    for candidate in ("/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt"):
        if Path(candidate).exists():
            return candidate
    return ""


def get_ssl_context() -> ssl.SSLContext:
    """Create a verified SSL context for Workshop HTTP requests."""
    ca_path = get_ca_bundle_path()
    if ca_path:
        return ssl.create_default_context(cafile=ca_path)
    return ssl.create_default_context()
