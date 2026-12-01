"""
Workshop PasswordHash Compatibility (`ws_includes/class_phpass.py`).
Python equivalent of `wp-includes/class-phpass.php`.
"""

from ws_includes.auth import hash_password, verify_password


class PasswordHash:
    """Provides WordPress-compatible PasswordHash methods backed by Workshop auth."""

    def __init__(self, iteration_count_log2: int = 8, portable_hashes: bool = True) -> None:
        self.iteration_count_log2 = iteration_count_log2
        self.portable_hashes = portable_hashes

    def HashPassword(self, password: str) -> str:
        return hash_password(password)

    def CheckPassword(self, password: str, stored_hash: str) -> bool:
        return verify_password(password, stored_hash)
