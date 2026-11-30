"""
Workshop Mail System (`ws_includes/mail.py`).
Python equivalent of WordPress mail handler.
"""

def send_ws_mail(to: str, subject: str, message: str) -> bool:
    """Log or transmit email."""
    print(f"[Workshop Mail] To: {to} | Subject: {subject} | Body: {message[:80]}...")
    return True
