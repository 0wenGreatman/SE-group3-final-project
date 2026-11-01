from email.message import EmailMessage
import logging
import smtplib
from sqlalchemy import select
from .domain import now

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
            message["Subject"], message["From"], message["To"] = row["subject"], settings.smtp_from, row["recipient"]
            message.set_content(row["body"])
            try:
                with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=5) as smtp:
                    if settings.smtp_starttls:
                        smtp.starttls()
                    if settings.smtp_username:
                        smtp.login(settings.smtp_username, settings.smtp_password)
                    smtp.send_message(message)
            except (OSError, smtplib.SMTPException):
                conn.execute(table.update().where(table.c.mail_id == row["mail_id"]).values(attempts=row["attempts"] + 1, last_error="SMTP delivery failed"))
                logger.warning("SMTP delivery failed; message remains in outbox")
                break
            conn.execute(table.update().where(table.c.mail_id == row["mail_id"]).values(sent_at=now(), attempts=row["attempts"] + 1, last_error=None, body="[delivered]"))
            sent += 1
    return sent
