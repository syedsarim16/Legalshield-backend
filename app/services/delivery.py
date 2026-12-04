from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from typing import Protocol

from ..core.config import get_settings


class EmailDelivery(Protocol):
    def send_verification_code(
        self, *, email: str, code: str, expires_minutes: int, purpose: str = "signup"
    ) -> None:
        """Send a verification code without returning it to the API client."""

    def send_admin_decision(self, *, email: str, approved: bool, reason: str | None) -> None:
        """Notify an applicant about an administrator decision."""


class SmtpEmailDelivery:
    """SMTP adapter for Gmail, an institutional mailbox, or another provider."""

    def __init__(self) -> None:
        settings = get_settings()
        if not all((settings.smtp_host, settings.smtp_username, settings.smtp_password, settings.smtp_from_email)):
            raise RuntimeError("SMTP_HOST, SMTP_USERNAME, SMTP_PASSWORD, and SMTP_FROM_EMAIL are required")
        self.host = settings.smtp_host
        self.port = settings.smtp_port
        self.username = settings.smtp_username
        self.password = settings.smtp_password
        self.sender = settings.smtp_from_email
        self.starttls = settings.smtp_starttls

    def _send(self, message: EmailMessage) -> None:
        # Gmail and other providers penalise mail without these standard headers.
        if "Date" not in message:
            message["Date"] = formatdate(localtime=True)
        if "Message-ID" not in message:
            message["Message-ID"] = make_msgid(domain=self.sender.rsplit("@", 1)[-1])
        if self.port == 465:
            with smtplib.SMTP_SSL(self.host, self.port, context=ssl.create_default_context(), timeout=20) as smtp:
                smtp.login(self.username, self.password)
                smtp.send_message(message)
            return
        with smtplib.SMTP(self.host, self.port, timeout=20) as smtp:
            smtp.ehlo()
            if self.starttls:
                smtp.starttls(context=ssl.create_default_context())
                smtp.ehlo()
            smtp.login(self.username, self.password)
            smtp.send_message(message)

    def send_verification_code(
        self, *, email: str, code: str, expires_minutes: int, purpose: str = "signup"
    ) -> None:
        # A distinct subject per purpose, with the code in it, so Gmail does not
        # fold a new code into an older conversation the user has already read.
        if purpose == "password_reset":
            subject = f"{code} is your LegalShield password reset code"
            body = (
                f"Your LegalShield password reset code is: {code}\n\n"
                f"This code expires in {expires_minutes} minutes.\n"
                "If you did not ask to reset your password, ignore this message; "
                "your password has not been changed."
            )
        else:
            subject = f"{code} is your LegalShield verification code"
            body = (
                f"Your LegalShield email verification code is: {code}\n\n"
                f"This code expires in {expires_minutes} minutes.\n"
                "If you did not create this account, ignore this message."
            )
        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = self.sender
        message["To"] = email
        message.set_content(body)
        self._send(message)

    def send_admin_decision(self, *, email: str, approved: bool, reason: str | None) -> None:
        decision = "approved" if approved else "rejected"
        message = EmailMessage()
        message["Subject"] = f"LegalShield account registration {decision}"
        message["From"] = self.sender
        message["To"] = email
        body = f"Your LegalShield account registration was {decision}."
        if reason:
            body += f"\n\nMessage from the administrator: {reason}"
        if approved:
            body += "\n\nYour account has been verified."
        message.set_content(body)
        self._send(message)


def get_email_delivery() -> EmailDelivery:
    return SmtpEmailDelivery()
