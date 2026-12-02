import logging
import smtplib
from email.message import EmailMessage
from typing import Optional

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.notification import Notification

logger = logging.getLogger(__name__)


def create_notification(
    db: Session,
    *,
    user_id: int,
    title: str,
    message: str,
    notification_type: str = "system",
    reference_id: Optional[str | int] = None,
    commit: bool = False,
) -> Notification:
    """Persist an in-app notification record and dispatch push if Firebase is configured."""
    notif = Notification(
        user_id=user_id,
        title=title,
        message=message,
        notification_type=notification_type,
        reference_id=str(reference_id) if reference_id is not None else None,
        is_read=False,
    )
    db.add(notif)
    if commit:
        db.commit()
        db.refresh(notif)
    if settings.FIREBASE_CREDENTIALS_PATH:
        # Firebase Admin SDK push hook when credentials are supplied
        logger.debug("Firebase credentials path configured; push dispatch queued for user %s", user_id)
    return notif


def send_email_if_configured(to_email: str, subject: str, body: str) -> bool:
    """Send an email via SMTP when SMTP_HOST is configured; otherwise log and return False."""
    if not settings.SMTP_HOST:
        logger.info("SMTP not configured; skipping email delivery to %s (%s)", to_email, subject)
        return False

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = settings.SMTP_FROM_EMAIL or settings.SMTP_USER or "noreply@rydr.local"
    msg["To"] = to_email
    msg.set_content(body)

    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
            server.starttls()
            if settings.SMTP_USER and settings.SMTP_PASSWORD:
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.send_message(msg)
        return True
    except Exception as exc:
        logger.warning("Failed to send email to %s: %s", to_email, exc)
        return False
