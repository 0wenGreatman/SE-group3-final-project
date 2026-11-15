"""Member favorites and host in-app announcements."""
from time import sleep
from uuid import uuid4

from pydantic import StrictBool, StrictStr, UUID4
from sqlalchemy import func, select
from sqlalchemy.dialects.mysql import insert

from .domain import ACTIVE, Input, Problem, clean, millis, now, require, text_error


class AnnouncementInput(Input):
    title: StrictStr
    body: StrictStr


class AnnouncementSend(AnnouncementInput):
    confirmed: StrictBool
    confirmationId: UUID4


class RecipientBusy(Exception):
    pass


class EngagementService:
    def can_favorite(self, conn, user, event):
        return (event["published_at"] and not event["deleted_at"] and event["status"] != "TAKEN_DOWN"
                and self.has_access(conn, user, event))

    def set_favorite(self, token, event_id, saved):
        with self.db.engine.begin() as conn:
            actor = self.current(conn, token, verified=True)
            event = self.event_locked(conn, event_id)
            require(self.can_favorite(conn, actor, event), "找不到活動", 404)
            table = self.t("favorite")
            key = dict(user_id=actor["user_id"], event_id=event_id)
            if saved:
                stmt = insert(table).values(**key, created_at=now())
                conn.execute(stmt.on_duplicate_key_update(event_id=stmt.inserted.event_id))
            else:
                conn.execute(table.delete().filter_by(**key))
            return {"isFavorite": saved}

    @staticmethod
    def announcement_open(event):
        return bool(event["published_at"]) and event["status"] not in ("DRAFT", "CANCELLED", "TAKEN_DOWN")

    def announcement_host(self, conn, token, event_id):
        actor = self.current(conn, token, verified=True)
        event = self.event_locked(conn, event_id)
        if actor["user_id"] not in self.host_ids(conn, event):
            require(self.can_favorite(conn, actor, event), "找不到活動", 404)
            raise Problem("你沒有這場活動的公告權限", 403)
        return actor, event

    def announce(self, token, event_id, values, send):
        for attempt in range(4):
            try:
                return self.announcement_transaction(token, event_id, values, send)
            except RecipientBusy:
                if attempt == 3:
                    raise Problem("報名名單更新中，請稍後再次確認發送", 409)
                sleep(0.025 * (attempt + 1))

    def announcement_transaction(self, token, event_id, values, send):
        with self.db.engine.begin() as conn:
            actor, event = self.announcement_host(conn, token, event_id)
            require(self.announcement_open(event), "目前活動狀態無法發送公告", 409)
            title, body = clean(values.title), clean(values.body)
            errors = {"title": text_error(title, 1, 100), "body": text_error(body, 1, 2000, multiline=True)}
            if len(title.splitlines()) > 1:
                errors["title"] = "標題限單行文字"
            errors = {key: message for key, message in errors.items() if message}
            if errors:
                raise Problem("請檢查公告內容", 422, errors)
            posts, notes = self.t("announcement"), self.t("notification")
            announcement_id = str(values.confirmationId if send else uuid4())
            if send:
                previous = conn.execute(select(posts).where(posts.c.announcement_id == announcement_id)).mappings().first()
                if previous:
                    require((previous["event_id"], previous["sender_id"], previous["title"], previous["body"])
                            == (event_id, actor["user_id"], title, body), "公告確認資訊與原紀錄不符", 409)
                    count = conn.scalar(select(func.count()).select_from(notes).where(notes.c.announcement_id == announcement_id))
                    return dict(id=announcement_id, publishedAt=millis(previous["published_at"]), title=title,
                                body=body, recipientCount=count)
            regs = self.t("registration")
            recipients = conn.scalars(select(regs.c.user_id).distinct().where(
                regs.c.event_id == event_id, regs.c.status.in_(ACTIVE))).all()
            result = dict(title=title, body=body, recipientCount=len(recipients))
            if not send:
                return {**result, "confirmationId": announcement_id}
            if recipients:
                # A cancellation can already hold its user's lock while waiting for this event.
                # Release the event and retry instead of waiting in the opposite order.
                users = self.t("user")
                acquired = conn.scalars(select(users.c.user_id).where(users.c.user_id.in_(recipients))
                                        .order_by(users.c.user_id).with_for_update(skip_locked=True)).all()
                if len(acquired) != len(recipients):
                    raise RecipientBusy()
            sent_at = now()
            conn.execute(posts.insert().values(announcement_id=announcement_id, event_id=event_id,
                         sender_id=actor["user_id"], title=title, body=body, published_at=sent_at))
            if recipients:
                conn.execute(notes.insert(), [
                    dict(notification_id=str(uuid4()), user_id=user_id, announcement_id=announcement_id,
                         event_id=event_id, source_event_key=f"announcement:{announcement_id}",
                         title=title, body=body, created_at=sent_at) for user_id in recipients])
            return {**result, "id": announcement_id, "publishedAt": millis(sent_at)}

    def announcements(self, token, event_id):
        with self.db.engine.begin() as conn:
            self.announcement_host(conn, token, event_id)
            posts, notes, users = (self.t(name) for name in ("announcement", "notification", "user"))
            rows = conn.execute(select(posts, users.c.display_name, func.count(notes.c.notification_id).label("delivered"),
                                       func.count(notes.c.read_at).label("seen"))
                                .join(users, posts.c.sender_id == users.c.user_id)
                                .outerjoin(notes, posts.c.announcement_id == notes.c.announcement_id)
                                .where(posts.c.event_id == event_id).group_by(posts.c.announcement_id, users.c.display_name)
                                .order_by(posts.c.published_at.desc(), posts.c.announcement_id)).mappings()
            return {"records": [dict(id=row["announcement_id"], title=row["title"], body=row["body"],
                                     sender=row["display_name"], publishedAt=millis(row["published_at"]),
                                     delivered=row["delivered"], read=row["seen"]) for row in rows]}
