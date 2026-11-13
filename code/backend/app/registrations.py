"""Participant cancellation (FR-039, FR-070).

Time rules (BR-016～018), all in Asia/Taipei:
- PENDING / WAITLISTED: may be withdrawn any time before check-in opens.
- APPROVED: free cancellation more than 48 hours before the start and not on the event day;
  within 48 hours (still not the event day) only a cancellation request reviewed by the hosts;
  on the event day (from 00:00) or after check-in opens, no new cancellation.
- A pending request is approved automatically at min(request + 12h, event day 00:00, check-in).
"""
from datetime import timedelta
import uuid
from sqlalchemy import select
from .domain import ACTIVE, Input, Problem, StrictBool, StrictStr, require, now, clean, text_error

REQUEST_OPEN = "PENDING"


class CancelRegistrationInput(Input):
    confirmed: StrictBool
    reason: StrictStr = ""


class CancelDecisionInput(Input):
    decision: StrictStr
    note: StrictStr = ""


def event_day(event):
    # "活動當天" is the start date in Taiwan, even when the event runs past midnight.
    return event["start_at"].replace(hour=0, minute=0, second=0)


def check_in_opens(event):
    return event["start_at"] - timedelta(minutes=30)


def cancel_mode(event, registration, at):
    """FREE, REQUEST or None (no new cancellation allowed). The server always decides, never the client."""
    if registration["status"] not in ACTIVE or registration["closed_result"]:
        return None
    if at >= check_in_opens(event):
        return None
    if registration["status"] != "APPROVED":
        return "FREE"
    if at >= event_day(event):
        return None
    return "FREE" if at < event["start_at"] - timedelta(hours=48) else "REQUEST"


def request_deadline(event, at):
    return min(at + timedelta(hours=12), event_day(event), check_in_opens(event))


class RegistrationService:
    def locked_registration(self, conn, registration_id):
        regs = self.t("registration")
        event_id = conn.scalar(select(regs.c.event_id).where(regs.c.registration_id == registration_id))
        require(event_id, "找不到報名紀錄", 404)
        event = self.event_locked(conn, event_id)
        row = conn.execute(select(regs).where(regs.c.registration_id == registration_id).with_for_update()).mappings().one()
        return event, row

    def close_registration_row(self, conn, event, row, result, at=None):
        """Ends one active registration once; callers release the seat afterwards."""
        regs = self.t("registration")
        conn.execute(regs.update().where(regs.c.registration_id == row["registration_id"])
                     .values(status="CANCELLED", closed_at=at or now(), closed_result=result))

    def notify_hosts(self, conn, event, title, body, source):
        for host in self.host_ids(conn, event):
            self.notify(conn, host, event["event_id"], title, body, source)

    def cancel_registration(self, token, registration_id, values):
        require(values.confirmed, "請確認要取消報名", 422)
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            event, row = self.locked_registration(conn, registration_id)
            require(row["user_id"] == user["user_id"], "找不到報名紀錄", 404)
            self.settle_event(conn, event)
            row = conn.execute(select(self.t("registration")).where(
                self.t("registration").c.registration_id == registration_id)).mappings().one()
            require(event["status"] not in ("CANCELLED", "TAKEN_DOWN"), "活動已取消或下架，報名已關閉")
            require(row["status"] in ACTIVE and not row["closed_result"], "這筆報名已經結束", 409)
            require(not self.existing_check_in(conn, event["event_id"], user["user_id"]), "已完成簽到，不能取消報名")
            at = now()
            requests = self.t("cancellation_request")
            existing = conn.execute(select(requests).where(requests.c.registration_id == registration_id)).mappings().first()
            if existing:
                require(existing["status"] != REQUEST_OPEN, "已送出取消申請，請等候主辦回覆", 409)
                require(existing["status"] != "REJECTED", "取消申請已被拒絕，同一筆報名不能再次申請", 409)
            mode = cancel_mode(event, row, at)
            if mode is None:
                require(at < check_in_opens(event), "簽到開始後不能取消報名")
                raise Problem("活動當天不能取消報名")
            if mode == "FREE":
                self.close_registration_row(conn, event, row, "SELF_CANCELLED", at)
                self.notify(conn, user["user_id"], event["event_id"], "已取消報名", f"{event['title']}：你已取消報名。", f"self-cancel:{registration_id}")
                if row["status"] == "APPROVED":
                    self.notify_hosts(conn, event, "參與者已取消報名", f"{user['display_name']} 已取消「{event['title']}」的報名。", f"self-cancel:{registration_id}")
                self.seat_released(conn, event)
                return dict(result="CANCELLED")
            if message := text_error(values.reason, 1, 500, True):
                raise Problem("活動前 48 小時內須提出取消申請：" + message, 422, {"reason": message})
            request_id = str(uuid.uuid4())
            deadline = request_deadline(event, at)
            conn.execute(requests.insert().values(request_id=request_id, registration_id=registration_id, status=REQUEST_OPEN,
                         requested_at=at, deadline_at=deadline, request_reason=clean(values.reason)))
            self.notify(conn, user["user_id"], event["event_id"], "已送出取消申請",
                        f"{event['title']}：主辦回覆前，你的報名仍然有效。", f"cancel-request:{request_id}")
            self.notify_hosts(conn, event, "收到取消申請", f"{user['display_name']} 申請取消「{event['title']}」的報名，請在期限前回覆。",
                              f"cancel-request:{request_id}")
            return dict(result="REQUESTED", deadlineAt=deadline.isoformat())

    def resolve_cancel_request(self, token, request_id, values):
        require(values.decision in ("APPROVED", "REJECTED"), "不支援的審核結果", 422)
        if values.decision == "REJECTED" and (message := text_error(values.note, 1, 500, True)):
            raise Problem(message, 422, {"note": message})
        if values.decision == "APPROVED" and values.note.strip() and (message := text_error(values.note, 0, 500, True)):
            raise Problem(message, 422, {"note": message})
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            requests, regs = self.t("cancellation_request"), self.t("registration")
            registration_id = conn.scalar(select(requests.c.registration_id).where(requests.c.request_id == request_id))
            require(registration_id, "找不到取消申請", 404)
            event, row = self.locked_registration(conn, registration_id)
            require(user["user_id"] in self.host_ids(conn, event), "找不到取消申請", 404)
            self.settle_event(conn, event)
            request = conn.execute(select(requests).where(requests.c.request_id == request_id).with_for_update()).mappings().one()
            require(request["status"] == REQUEST_OPEN, "這筆取消申請已經處理", 409)
            at = now()
            note = clean(values.note)
            conn.execute(requests.update().where(requests.c.request_id == request_id).values(
                status=values.decision, resolved_by=user["user_id"], resolved_at=at, review_note=note or None))
            if values.decision == "APPROVED":
                row = conn.execute(select(regs).where(regs.c.registration_id == registration_id)).mappings().one()
                self.close_registration_row(conn, event, row, "CANCEL_APPROVED", at)
                self.notify(conn, row["user_id"], event["event_id"], "取消申請已核准",
                            f"{event['title']}：你的報名已取消。{note}".strip(), f"cancel-result:{request_id}")
                self.seat_released(conn, event)
            else:
                self.notify(conn, row["user_id"], event["event_id"], "取消申請未通過",
                            f"{event['title']}：{note}。你的報名維持有效，這筆報名不能再次申請取消。", f"cancel-result:{request_id}")
            return values.decision

    def seat_released(self, conn, event):
        """Hook for automatic waitlist promotion; a freed seat is simply open until then."""

    def settle_event(self, conn, event):
        """Applies every deadline that has passed for this event, under the caller's event lock. Idempotent."""
        at = now()
        requests, regs = self.t("cancellation_request"), self.t("registration")
        due = conn.execute(select(requests).join(regs, regs.c.registration_id == requests.c.registration_id).where(
            regs.c.event_id == event["event_id"], requests.c.status == REQUEST_OPEN, requests.c.deadline_at <= at)
            .with_for_update()).mappings().all()
        for request in due:
            conn.execute(requests.update().where(requests.c.request_id == request["request_id"])
                         .values(status="AUTO_APPROVED", resolved_at=request["deadline_at"]))
            row = conn.execute(select(regs).where(regs.c.registration_id == request["registration_id"])).mappings().one()
            if row["status"] in ACTIVE and not row["closed_result"]:
                self.close_registration_row(conn, event, row, "CANCEL_AUTO_APPROVED", request["deadline_at"])
                self.notify(conn, row["user_id"], event["event_id"], "取消申請已自動核准",
                            f"{event['title']}：主辦未在期限前回覆，你的報名已取消。", f"cancel-result:{request['request_id']}")
                self.seat_released(conn, event)

    def due_event_ids(self, conn):
        requests, regs = self.t("cancellation_request"), self.t("registration")
        return set(conn.scalars(select(regs.c.event_id).join(requests, regs.c.registration_id == requests.c.registration_id)
                                .where(requests.c.status == REQUEST_OPEN, requests.c.deadline_at <= now())).all())

    def sweep(self):
        """Background and pre-read pass: settle each event with a passed deadline in its own transaction."""
        with self.db.engine.connect() as conn:
            event_ids = self.due_event_ids(conn)
        for event_id in sorted(event_ids):
            with self.db.engine.begin() as conn:
                event = conn.execute(select(self.t("event")).where(self.t("event").c.event_id == event_id).with_for_update()).mappings().first()
                if event:
                    self.settle_event(conn, event)
        return len(event_ids)
