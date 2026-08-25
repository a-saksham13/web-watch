import os
import smtplib
from email.message import EmailMessage


SMTP_HOST = os.getenv(
    "SMTP_HOST",
    "smtp.gmail.com"
)

SMTP_PORT = int(
    os.getenv(
        "SMTP_PORT",
        "465"
    )
)

SMTP_USERNAME = os.getenv("SMTP_USERNAME")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD")
FROM_EMAIL = os.getenv("FROM_EMAIL")


class NotificationError(Exception):
    """Raised when a notification cannot be sent."""


def send_email(
    recipient: str,
    subject: str,
    body: str
) -> None:
    """
    Send an email notification using SMTP.
    """

    if not SMTP_USERNAME:
        raise NotificationError(
            "SMTP_USERNAME environment variable is not configured"
        )

    if not SMTP_PASSWORD:
        raise NotificationError(
            "SMTP_PASSWORD environment variable is not configured"
        )

    sender = FROM_EMAIL or SMTP_USERNAME

    message = EmailMessage()

    message["Subject"] = subject
    message["From"] = sender
    message["To"] = recipient

    message.set_content(body)

    try:
        with smtplib.SMTP_SSL(
            SMTP_HOST,
            SMTP_PORT,
            timeout=15
        ) as smtp:

            smtp.login(
                SMTP_USERNAME,
                SMTP_PASSWORD
            )

            smtp.send_message(message)

    except (OSError, smtplib.SMTPException) as exc:
        raise NotificationError(
            f"Failed to send email: {exc}"
        ) from exc