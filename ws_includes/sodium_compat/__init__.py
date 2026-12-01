"""
Workshop Sodium Compat Package (`ws_includes/sodium_compat/__init__.py`).
Python equivalent of `wp-includes/sodium_compat/` wrapping `ws_includes/crypto/compat.py`.
"""

from ws_includes.crypto.compat import (
    base64_urlsafe_encode,
    bin2hex,
    crypto_auth,
    crypto_auth_verify,
    crypto_generichash,
    hex2bin,
    random_bytes,
)

__all__ = [
    "random_bytes",
    "bin2hex",
    "hex2bin",
    "crypto_generichash",
    "crypto_auth",
    "crypto_auth_verify",
    "base64_urlsafe_encode",
]
