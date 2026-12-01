"""
Workshop Cryptographic Compatibility (`ws_includes/crypto/compat.py`).
Python equivalent of `wp-includes/sodium_compat/`.
"""

import base64
import hashlib
import hmac
import secrets


def random_bytes(length: int = 32) -> bytes:
    return secrets.token_bytes(length)


def bin2hex(data: bytes) -> str:
    return data.hex()


def hex2bin(hex_str: str) -> bytes:
    return bytes.fromhex(hex_str)


def crypto_generichash(message: bytes | str, key: bytes | str = b"", length: int = 32) -> bytes:
    msg_b = message.encode("utf-8") if isinstance(message, str) else message
    key_b = key.encode("utf-8") if isinstance(key, str) else key
    return hashlib.blake2b(msg_b, key=key_b, digest_size=min(max(length, 1), 64)).digest()


def crypto_auth(message: bytes | str, key: bytes | str) -> bytes:
    msg_b = message.encode("utf-8") if isinstance(message, str) else message
    key_b = key.encode("utf-8") if isinstance(key, str) else key
    return hmac.new(key_b, msg_b, hashlib.sha256).digest()


def crypto_auth_verify(mac: bytes, message: bytes | str, key: bytes | str) -> bool:
    expected = crypto_auth(message, key)
    return hmac.compare_digest(mac, expected)


def base64_urlsafe_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")
