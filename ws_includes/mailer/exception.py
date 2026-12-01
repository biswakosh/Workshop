"""Mailer Exception (`ws_includes/mailer/exception.py`)."""
class MailerException(Exception):
    def errorMessage(self) -> str:
        return str(self)


phpmailerException = MailerException
