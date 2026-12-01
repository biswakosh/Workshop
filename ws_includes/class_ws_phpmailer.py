"""
Workshop Mailer Compatibility (`ws_includes/class_ws_phpmailer.py`).
Python equivalent of `wp-includes/class-wp-phpmailer.php`.
"""

from ws_includes.mailer.class_ws_mailer import WS_Mailer

WS_PHPMailer = WS_Mailer
WP_PHPMailer = WS_Mailer
__all__ = ["WS_PHPMailer", "WP_PHPMailer", "WS_Mailer"]
