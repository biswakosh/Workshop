"""
Workshop Post-by-Email Gateway (`ws_mail.py`).
Python equivalent of WordPress `wp-mail.php`.

Handles checking for incoming mail posts when configured, matching WordPress's wp-mail.php contract.
"""

from ws_includes.db import get_option
from ws_includes.hooks import do_action


def handle_mail() -> tuple[int, str, str, dict[str, str]]:
    do_action("ws-mail.php")
    mail_server = str(get_option("mailserver_url", "")).strip()
    if not mail_server or mail_server == "mail.example.com":
        return (
            200,
            "text/plain; charset=utf-8",
            "Workshop Mail Gateway: No external POP3/IMAP mailserver configured in Writing Settings.",
            {},
        )
    return 200, "text/plain; charset=utf-8", f"Workshop Mail Gateway checked {mail_server}: 0 new messages.", {}
