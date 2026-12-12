from ..domain import millis
from .credentials import uid


class NotificationWorkflows:
    def notify(self, conn, user_id, event_id, title, body, source):
        self.notices.create(conn, uid(), user_id, event_id, title, body, source, self._now())

    def mark_read(self, token, notification_id=None):
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            self.notices.mark_read(conn, user["user_id"], self._now(), notification_id=notification_id)

    def notifications(self, token):
        with self.db.engine.connect() as conn:
            user = self.current(conn, token, verified=True, lock=False)
            return dict(userId=user["user_id"], notifications=self.own_notifications(conn, user["user_id"]))

    def own_notifications(self, conn, user_id):
        rows = self.notices.for_user(conn, user_id)
        extra = self.poll_note_fields(conn, rows)
        return [dict(**extra.get(n["notification_id"], {}), id=n["notification_id"], userId=n["user_id"], eventId=n["event_id"], announcementId=n["announcement_id"], title=n["title"], body=n["body"],
                     invitationId=n["source_event_key"].removeprefix("invitation:") if n["source_event_key"].startswith("invitation:") else None,
                     offerId=n["source_event_key"].removeprefix("offer:") if n["source_event_key"].startswith("offer:") else None,
                     createdAt=millis(n["created_at"]), readAt=millis(n["read_at"])) for n in rows]
