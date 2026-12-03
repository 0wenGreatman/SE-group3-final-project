from sqlalchemy import select


class NotificationRepository:
    def __init__(self, table):
        self.table = table

    def queue_mail(self, conn, mail_id, recipient, subject, body, at):
        conn.execute(self.table("api_mail_outbox").insert().values(
            mail_id=mail_id, recipient=recipient, subject=subject, body=body, created_at=at,
        ))

    def create(self, conn, notification_id, user_id, event_id, title, body, source, at):
        conn.execute(self.table("notification").insert().values(
            notification_id=notification_id, user_id=user_id, event_id=event_id,
            title=title, body=body, source_event_key=source, created_at=at,
        ))

    def mark_read(self, conn, user_id, at, notification_id=None, source=None):
        notes = self.table("notification")
        stmt = notes.update().where(notes.c.user_id == user_id, notes.c.read_at.is_(None))
        if notification_id:
            stmt = stmt.where(notes.c.notification_id == notification_id)
        if source is not None:
            stmt = stmt.where(notes.c.source_event_key == source)
        conn.execute(stmt.values(read_at=at))

    def for_user(self, conn, user_id):
        notes = self.table("notification")
        stmt = select(notes).where(notes.c.user_id == user_id).order_by(
            notes.c.created_at.desc(), notes.c.notification_id,
        )
        return conn.execute(stmt).mappings().all()
