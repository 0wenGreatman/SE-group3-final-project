from email.message import EmailMessage
import logging
import smtplib
from sqlalchemy import select
from .domain import now
from .gmail import GmailDeliveryError, send_gmail

logger = logging.getLogger(__name__)


def deliver_pending(db, settings):
    """A durable outbox: failures leave the message queued for the next attempt."""
    table = db.table("api_mail_outbox")
    sent = 0
    for _ in range(10):
        with db.engine.begin() as conn:
            row = conn.execute(select(table).where(table.c.sent_at.is_(None), table.c.attempts < 20)
                               .order_by(table.c.created_at).limit(1).with_for_update(skip_locked=True)).mappings().first()
            if not row:
                break
            message = EmailMessage()
            sender = f"JoinPal <{settings.gmail_sender}>" if settings.mail_transport == "gmail" else settings.smtp_from
            message["Subject"], message["From"], message["To"] = row["subject"], sender, row["recipient"]
            message.set_content(row["body"])
            try:
                if settings.mail_transport == "gmail":
                    send_gmail(message, settings)
                else:
                    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=5) as smtp:
                        if settings.smtp_starttls:
                            smtp.starttls()
                        if settings.smtp_username:
                            smtp.login(settings.smtp_username, settings.smtp_password)
                        smtp.send_message(message)
            except (OSError, smtplib.SMTPException, GmailDeliveryError):
                conn.execute(table.update().where(table.c.mail_id == row["mail_id"]).values(attempts=row["attempts"] + 1, last_error="Mail delivery failed"))
                logger.warning("Mail delivery failed; message remains in outbox")
                break
            conn.execute(table.update().where(table.c.mail_id == row["mail_id"]).values(sent_at=now(), attempts=row["attempts"] + 1, last_error=None, body="[delivered]"))
            sent += 1
    return sent
