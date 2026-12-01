"""Workshop Mailer Package (`ws_includes/mailer/__init__.py`)."""
from ws_includes.mailer.class_ws_mailer import WS_Mailer
from ws_includes.mailer.dsn_configurator import DSNConfigurator
from ws_includes.mailer.exception import MailerException, phpmailerException
from ws_includes.mailer.oauth import OAuth
from ws_includes.mailer.oauth_token_provider import OAuthTokenProvider
from ws_includes.mailer.phpmailer import PHPMailer
from ws_includes.mailer.pop3 import POP3
from ws_includes.mailer.smtp import SMTP

__all__ = [
    "WS_Mailer",
    "PHPMailer",
    "MailerException",
    "phpmailerException",
    "DSNConfigurator",
    "OAuth",
    "OAuthTokenProvider",
    "POP3",
    "SMTP",
]
