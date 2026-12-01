"""
Workshop Legacy PHPMailer Loader (`ws_includes/class_phpmailer.py`).
Python equivalent of `wp-includes/class-phpmailer.php`.
"""

from ws_includes.class_ws_phpmailer import WP_PHPMailer, WS_Mailer, WS_PHPMailer

PHPMailer = WS_Mailer
__all__ = ["PHPMailer", "WS_PHPMailer", "WP_PHPMailer"]
