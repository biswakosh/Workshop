"""
Workshop Certificates Package (`ws_includes/certificates/__init__.py`).
Python equivalent of `wp-includes/certificates/`.
"""

from ws_includes.certificates.ca_bundle import get_ca_bundle_path, get_ssl_context

__all__ = ["get_ca_bundle_path", "get_ssl_context"]
