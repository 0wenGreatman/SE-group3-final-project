"""Transactional administrative takedown and account governance (F24)."""
import uuid
from functools import wraps
from sqlalchemy.exc import OperationalError
from sqlalchemy import select, or_
from .domain import Input, StrictBool, StrictStr, ACTIVE, require, now, clean, text_error, event_status, millis


def retry_deadlock(operation):
    """Retry only MySQL deadlock victims after the transaction context rolls back."""
    @wraps(operation)
    def execute(*args, **kwargs):
        for attempt in range(3):
            try:
                return operation(*args, **kwargs)
            except OperationalError as error:
                if not error.orig.args or error.orig.args[0] != 1213 or attempt == 2:
                    raise
    return execute


class GovernanceInput(Input):
    reason: StrictStr
    confirmed: StrictBool


class GovernanceService:
    def governance_reason(self, values):
        require(values.confirmed, "請確認管理處置", 422)
        require(not text_error(values.reason, 1, 1000, True), "管理原因須為 1～1,000 字", 422)
        return clean(values.reason)

    def governance_audit(self, conn, actor, kind, target, action, before, after, reason):
        key = str(uuid.uuid4())
        # Full Unicode reason lives in JSON; legacy summary remains bounded to 500.
        conn.execute(self.t("audit_log").insert().values(log_id=key, actor_id=actor["user_id"],
                     target_type=kind, target_id=target, action=action, occurred_at=now(), outcome="SUCCESS",
                     before_state=before, after_state={**after, "reason": reason}, summary=reason[:500]))
        return key

    def governance_event(self, row):
        return dict(id=row["event_id"], title=row["title"], ownerId=row["owner_id"], status=event_status(row),
                    published=bool(row["published_at"]), endAt=millis(row["end_at"]))

    def lookup_governance_event(self, token, reference):
        with self.db.engine.begin() as conn:
            self.admin(conn, token)
            return self.governance_event(self.event_locked(conn, reference.strip()))

    def owner_pending(self, conn, user_id):
        events = self.t("event")
        return conn.execute(select(events).where(events.c.owner_id == user_id, events.c.deleted_at.is_(None),
                            or_(events.c.end_at.is_(None), events.c.end_at > now()), events.c.status != "TAKEN_DOWN")
                            .order_by(events.c.event_id).with_for_update()).mappings().all()

    def governance_member(self, token, user_id):
        with self.db.engine.begin() as conn:
            self.admin(conn, token)
            users = self.t("user")
            target = conn.execute(select(users).where(users.c.user_id == user_id).with_for_update()).mappings().first()
            require(target, "找不到會員", 404)
            pending = self.owner_pending(conn, user_id)
            return dict(id=user_id, status=target["account_status"],
                        requiredEvents=[self.governance_event(e) for e in pending])

    def take_down_row(self, conn, actor, event, reason, code):
        require(event["status"] != "TAKEN_DOWN", "活動已下架", 409)
        events, regs = self.t("event"), self.t("registration")
        recipients = set(self.host_ids(conn, event))
        recipients.update(conn.scalars(select(regs.c.user_id).where(regs.c.event_id == event["event_id"],
                           regs.c.status.in_(ACTIVE), regs.c.closed_result.is_(None))).all())
        conn.execute(events.update().where(events.c.event_id == event["event_id"]).values(
                     status="TAKEN_DOWN", taken_down_at=now(), takedown_reason=code))
        key = self.governance_audit(conn, actor, "EVENT", event["event_id"], "TAKE_DOWN_EVENT",
                                    {"status": event["status"]}, {"status": "TAKEN_DOWN", "reasonCode": code}, reason)
        for recipient in sorted(recipients):
            self.notify(conn, recipient, event["event_id"], "活動已下架",
                        "活動已下架，目前無法報名、審核、遞補或簽到。原訂期限繼續計算。", "governance:" + key)

    @retry_deadlock
    def take_down_event(self, token, event_id, values):
        reason = self.governance_reason(values)
        with self.db.engine.begin() as conn:
            actor = self.admin(conn, token)
            event = self.event_locked(conn, event_id)
            require(event["published_at"], "一般下架僅適用已發布活動", 409)
            self.take_down_row(conn, actor, event, reason, "OTHER_VIOLATION")

    @retry_deadlock
    def prepare_owner_suspension(self, token, user_id, values):
        reason = self.governance_reason(values)
        with self.db.engine.begin() as conn:
            actor = self.admin(conn, token)
            users = self.t("user")
            target = conn.execute(select(users).where(users.c.user_id == user_id).with_for_update()).mappings().first()
            require(target and target["account_status"] == "ACTIVE", "會員不存在或已停權", 409)
            pending = self.owner_pending(conn, user_id)
            require(pending, "沒有需要先下架的活動", 409)
            for event in pending:
                self.take_down_row(conn, actor, event, reason, "OWNER_SUSPENDED")
            return dict(takenDown=len(pending))

    @retry_deadlock
    def set_account_status(self, token, user_id, values, suspended):
        reason = self.governance_reason(values)
        with self.db.engine.begin() as conn:
            actor = self.admin(conn, token)
            users, events, regs, offers, requests = [self.t(t) for t in
                ("user", "event", "registration", "waitlist_offer", "cancellation_request")]
            target = conn.execute(select(users).where(users.c.user_id == user_id).with_for_update()).mappings().first()
            require(target, "找不到會員", 404)
            status = "SUSPENDED" if suspended else "ACTIVE"
            require(target["account_status"] != status, "帳號已是指定狀態", 409)
            if suspended:
                require(not self.owner_pending(conn, user_id), "請先下架此 Owner 的所有未結束活動", 409)
            conn.execute(users.update().where(users.c.user_id == user_id).values(account_status=status))
            if suspended:
                # Actor/member operations lock the account before taking any event lock.
                related = set(conn.scalars(select(regs.c.event_id).where(regs.c.user_id == user_id)).all())
                related.update(conn.scalars(select(offers.c.event_id).where(offers.c.invitee_id == user_id)).all())
                for event_id in sorted(related):
                    event = self.event_locked(conn, event_id)
                    if not event["start_at"] or event["start_at"] <= now():
                        continue
                    rows = conn.execute(select(regs).where(regs.c.event_id == event_id, regs.c.user_id == user_id,
                                        regs.c.status.in_(ACTIVE), regs.c.closed_result.is_(None)).with_for_update()).mappings().all()
                    for row in rows:
                        self.close_registration_row(conn, event, row, "ACCOUNT_SUSPENDED")
                        conn.execute(requests.update().where(requests.c.registration_id == row["registration_id"],
                                     requests.c.status == "PENDING").values(status="CLOSED", resolved_at=now()))
                    conn.execute(offers.update().where(offers.c.event_id == event_id, offers.c.invitee_id == user_id,
                                 offers.c.status == "OFFERED").values(status="CLOSED", resolved_at=now()))
                    self.seat_released(conn, event)
                sessions = self.t("api_session")
                conn.execute(sessions.delete().where(sessions.c.user_id == user_id))
            key = self.governance_audit(conn, actor, "USER", user_id, "SUSPEND_MEMBER" if suspended else "RESTORE_MEMBER",
                                       {"status": target["account_status"]}, {"status": status}, reason)
            self.notify(conn, user_id, None, "帳號已停權" if suspended else "帳號已恢復",
                        "帳號已停權，無法執行會員操作。" if suspended else "帳號已恢復，原報名與活動不會自動恢復。", "governance:" + key)
            return dict(id=user_id, status=status)
