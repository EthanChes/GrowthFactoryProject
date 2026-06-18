"""Email delivery for verification and password-reset links.

If SMTP is configured (SMTP_HOST set), sends a real email via STARTTLS.
Otherwise logs the link to the backend console so signup/reset still works in
local dev without any mail infrastructure. Returns True if a real email was
sent, False if it was only logged.
"""
from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage

from flask import current_app


def _send(to_email: str, subject: str, body: str) -> bool:
    cfg = current_app.config
    host = cfg.get("SMTP_HOST")

    if not host:
        current_app.logger.warning("SMTP not configured — email to %s: %s", to_email, body)
        return False

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = cfg["MAIL_FROM"]
    msg["To"] = to_email
    msg.set_content(body)

    with smtplib.SMTP(host, cfg["SMTP_PORT"], timeout=15) as server:
        server.starttls(context=ssl.create_default_context())
        if cfg.get("SMTP_USER"):
            # SMTP_PASSWORD is an app-specific 16-char code (e.g. a Gmail App
            # Password), not your account password. Strip any display spaces.
            app_code = "".join((cfg["SMTP_PASSWORD"] or "").split())
            server.login(cfg["SMTP_USER"], app_code)
        server.send_message(msg)

    current_app.logger.info("Email sent to %s (%s)", to_email, subject)
    return True


def send_verification_email(to_email: str, verify_url: str) -> bool:
    return _send(
        to_email,
        "Verify your VentureScope account",
        "Welcome to VentureScope!\n\n"
        f"Confirm your email and sign in by opening this link:\n{verify_url}\n\n"
        "This single-use link expires in 24 hours.",
    )


def send_password_reset_email(to_email: str, reset_url: str) -> bool:
    return _send(
        to_email,
        "Reset your VentureScope password",
        "We received a request to reset your VentureScope password.\n\n"
        f"Set a new password here:\n{reset_url}\n\n"
        "This single-use link expires in 1 hour. If you didn't request this, "
        "you can ignore this email.",
    )
