"""Sends the 6-digit codes that prove someone owns their email address.

The codes go out through an SMTP mail server (for example Gmail) from the
account in config.py. There is no fallback: if email is not set up, no code
is made, so nobody can sign up with an address they cannot open.
"""

import smtplib
import ssl
from email.message import EmailMessage

import config

SUBJECTS = {
    "signup": "Your FocusList sign-up code",
    "reset": "Your FocusList password reset code",
}

REASONS = {
    "signup": "to finish making your FocusList account",
    "reset": "to choose a new FocusList password",
}


def is_configured():
    return bool(config.MAIL_SERVER and config.MAIL_USERNAME and config.MAIL_PASSWORD)


def send_code(email, code, purpose, minutes):
    """Email the code. Returns False if it could not be sent."""
    if not is_configured():
        return False

    message = EmailMessage()
    message["Subject"] = SUBJECTS[purpose]
    message["From"] = config.MAIL_FROM
    message["To"] = email
    message.set_content(
        f"Your code is {code}\n\n"
        f"Type it on the FocusList page {REASONS[purpose]}. "
        f"It works for {minutes} minutes.\n\n"
        "If you did not ask for this, you can ignore this email."
    )
    try:
        if config.MAIL_PORT == 465:
            server = smtplib.SMTP_SSL(config.MAIL_SERVER, config.MAIL_PORT, timeout=15,
                                      context=ssl.create_default_context())
        else:
            server = smtplib.SMTP(config.MAIL_SERVER, config.MAIL_PORT, timeout=15)
            server.starttls(context=ssl.create_default_context())
        with server:
            server.login(config.MAIL_USERNAME, config.MAIL_PASSWORD)
            server.send_message(message)
        return True
    except (OSError, smtplib.SMTPException) as error:
        # The error goes to the terminal or the host's error log. The page shows a plain message.
        print(f"[FocusList] Could not send email to {email}: {error!r}", flush=True)
        return False
