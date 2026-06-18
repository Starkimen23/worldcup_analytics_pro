"""Zoho SMTP delivery service used by queue workers and test scripts."""

from __future__ import annotations

import os
import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage
from typing import Any


class EmailConfigError(RuntimeError):
    """Raised when SMTP configuration is incomplete."""


class EmailDeliveryError(RuntimeError):
    """Raised when the SMTP provider rejects or cannot deliver a message."""


@dataclass(frozen=True)
class SmtpConfig:
    host: str
    port: int
    username: str
    password: str
    from_name: str
    from_address: str


def get_smtp_config() -> SmtpConfig:
    """Load backend-only SMTP configuration without logging secret values."""
    values = {
        "host": os.getenv("ZOHO_SMTP_HOST", "smtp.zoho.com").strip(),
        "port": os.getenv("ZOHO_SMTP_PORT", "587").strip(),
        "username": os.getenv("ZOHO_SMTP_USER", "").strip(),
        "password": os.getenv("ZOHO_SMTP_PASSWORD", "").strip(),
        "from_name": os.getenv("EMAIL_FROM_NAME", "Draft Analytica").strip(),
        "from_address": os.getenv("EMAIL_FROM_ADDRESS", "").strip(),
    }
    missing = [
        env_name
        for env_name, value in {
            "ZOHO_SMTP_USER": values["username"],
            "ZOHO_SMTP_PASSWORD": values["password"],
            "EMAIL_FROM_ADDRESS": values["from_address"],
        }.items()
        if not value
    ]
    if missing:
        raise EmailConfigError("Missing SMTP environment variables: " + ", ".join(missing))
    try:
        port = int(values["port"])
    except ValueError as exc:
        raise EmailConfigError("ZOHO_SMTP_PORT must be an integer.") from exc
    return SmtpConfig(port=port, **{key: value for key, value in values.items() if key != "port"})  # type: ignore[arg-type]


def send_email(
    *,
    to_email: str,
    subject: str,
    text_body: str,
    html_body: str,
    test_mode: bool = False,
    config: SmtpConfig | None = None,
) -> dict[str, Any]:
    """Send one multipart email through Zoho using STARTTLS."""
    recipient = str(to_email or "").strip().lower()
    if "@" not in recipient:
        raise EmailDeliveryError("Recipient email is invalid.")
    if test_mode:
        return {"sent": False, "test_mode": True, "recipient": recipient, "subject": subject}

    smtp = config or get_smtp_config()
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = f"{smtp.from_name} <{smtp.from_address}>"
    message["To"] = recipient
    message.set_content(text_body)
    message.add_alternative(html_body, subtype="html")

    try:
        with smtplib.SMTP(smtp.host, smtp.port, timeout=20) as client:
            client.ehlo()
            client.starttls(context=ssl.create_default_context())
            client.ehlo()
            client.login(smtp.username, smtp.password)
            client.send_message(message)
    except (OSError, smtplib.SMTPException) as exc:
        raise EmailDeliveryError("Zoho SMTP delivery failed.") from exc
    return {"sent": True, "test_mode": False, "recipient": recipient, "subject": subject}
