"""Transactional administrative takedown and account governance (F24)."""
import uuid
from contextlib import contextmanager
from functools import wraps
from typing import Literal
from sqlalchemy.exc import OperationalError
from sqlalchemy import select, or_
from .domain import Input, StrictBool, StrictInt, StrictStr, ACTIVE, require, now, clean, text_error, event_status, millis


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


class ReopenInput(GovernanceInput):
    resolution: Literal["REASON_RESOLVED", "ORIGINAL_DECISION_INCORRECT"]
    version: StrictInt


def eligible_owner(user):
    return bool(user and user["account_status"] == "ACTIVE" and user["email_verified_at"])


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
                    published=bool(row["published_at"]), endAt=millis(row["end_at"]), version=row["version"])

    def admin_events(self, token):
        with self.db.engine.connect() as conn:
            self.admin(conn, token)
            events, users = self.t("event"), self.t("user")
            rows = conn.execute(
                select(events, users.c.display_name.label("owner_nickname"))
                .select_from(events.join(users, users.c.user_id == events.c.owner_id))
                .where(events.c.deleted_at.is_(None))
                .order_by(events.c.start_at.desc(), events.c.published_at.desc(), events.c.event_id)
            ).mappings().all()
            return dict(events=[{
                **self.governance_event(r),
                "ownerNickname": r["owner_nickname"],
                "takedownReason": r["takedown_reason"],
            } for r in rows])

    def admin_members(self, token):
        with self.db.engine.connect() as conn:
            self.admin(conn, token)
            users = self.t("user")
            rows = conn.execute(select(users).order_by(users.c.display_name, users.c.user_id)).mappings().all()
            return dict(members=[dict(
                id=r["user_id"],
                nickname=r["display_name"],
                email=r["email"],
                status=r["account_status"],
                verified=bool(r["email_verified_at"]),
                role=r["platform_role"],
                gender=r["gender"],
                birthday=r["birth_date"].isoformat(),
            ) for r in rows])

    def lookup_governance_event(self, token, reference):
        with self.db.engine.begin() as conn:
            self.admin(conn, token)
            events = self.t("event")
            event = conn.execute(select(events).where(
                events.c.event_id == reference.strip(), events.c.deleted_at.is_(None),
            )).mappings().first()
            require(event, "找不到活動", 404)
            details = {**self.governance_event(event), "takedownReason": event["takedown_reason"],
                       "ownerEligible": eligible_owner(self.governance_user(conn, event["owner_id"])),
                       **self.ownership_admin_details(conn, event)}
            if event["status"] == "TAKEN_DOWN":
                audit = self.t("audit_log")
                takedown = conn.scalar(select(audit.c.after_state).where(
                    audit.c.target_type == "EVENT", audit.c.target_id == event["event_id"],
                    audit.c.action == "TAKE_DOWN_EVENT", audit.c.outcome == "SUCCESS",
                ).order_by(audit.c.occurred_at.desc(), audit.c.after_state["version"].as_integer().desc(),
                           audit.c.log_id).limit(1))
                details["takedownExplanation"] = (takedown or {}).get("reason")
            return details

    def governance_user(self, conn, user_id, *, lock=False):
        users = self.t("user")
        stmt = select(users).where(users.c.user_id == user_id)
        return conn.execute(stmt.with_for_update() if lock else stmt).mappings().first()

    @contextmanager
    def governance_attempt(self, token, event_id, action, evidence):
        # Authenticate before capturing failure evidence; never log unknown callers or private payloads.
        with self.db.engine.begin() as conn:
            actor = dict(self.admin(conn, token))
        try:
            yield
        except Exception:
            # Observe state after rollback; another attempt may have committed meanwhile.
            with self.db.engine.begin() as conn:
                events = self.t("event")
                retained = conn.execute(select(events.c.owner_id, events.c.status).where(events.c.event_id == event_id)).mappings().first()
                observed = dict(retained) if retained else {}
                conn.execute(self.t("audit_log").insert().values(log_id=str(uuid.uuid4()), actor_id=actor["user_id"],
                    target_type="EVENT", target_id=event_id[:128], action=action, occurred_at=now(), outcome="FAILED",
                    before_state=None, after_state={"observedAfterFailure": observed, **evidence},
                    summary="本次管理處置未提交變更"))
            raise

    def reopen_event(self, token, event_id, values):
        reason = clean(values.reason) if not text_error(values.reason, 1, 1000, True) else "管理原因未通過驗證"
        with self.governance_attempt(token, event_id, "REOPEN_EVENT", {"reason": reason, "resolution": values.resolution}):
            validated_reason = self.governance_reason(values)
            return self._reopen_event(token, event_id, validated_reason, values.resolution, values.version)

    @retry_deadlock
    def _reopen_event(self, token, event_id, reason, resolution, version):
        with self.db.engine.begin() as conn:
            actor = self.admin(conn, token)
            events, regs = self.t("event"), self.t("registration")
            owner_id = conn.scalar(select(events.c.owner_id).where(
                events.c.event_id == event_id, events.c.deleted_at.is_(None),
            ))
            require(owner_id, "找不到活動", 404)
            # Use the same account-before-event lock order as normal owner operations.
            owner = self.governance_user(conn, owner_id, lock=True)
            event = self.event_locked(conn, event_id)
            event_id = event["event_id"]
            require(event["version"] == version and event["owner_id"] == owner_id,
                    "活動治理狀態已更新，請重新載入後確認", 409)
            require(event["status"] == "TAKEN_DOWN", "只有已下架活動可以重新開啟", 409)
            at = now()
            require(not event["end_at"] or at < event["end_at"], "活動已到原訂結束時間，不能復開", 409)
            require(eligible_owner(owner), "現任主辦不具管理資格，不能復開", 409)
            if event["published_at"] and not event["cancelled_at"]:
                # Settle under TAKEN_DOWN so seat releases cannot issue new offers.
                self.settle_event(conn, event, at=at)
                if event["capacity"] is not None:
                    occupied = self.approved_count(conn, event_id) + self.reserved_count(conn, event_id, at=at)
                    require(occupied <= event["capacity"], "目前有效報名與保留名額超過活動容量，不能復開", 409)
            prior_status = "CANCELLED" if event["cancelled_at"] else "SCHEDULED"
            status = event_status({**event, "status": prior_status}, at)
            conn.execute(events.update().where(events.c.event_id == event_id)
                         .values(status=status, taken_down_at=None, takedown_reason=None, version=event["version"] + 1))
            before = dict(status="TAKEN_DOWN", ownerId=owner_id, takedownReason=event["takedown_reason"])
            after = dict(status=status, ownerId=owner_id, resolution=resolution)
            key = self.governance_audit(conn, actor, "EVENT", event_id, "REOPEN_EVENT", before, after, reason)
            recipients = set(self.host_ids(conn, event))
            recipients.update(conn.scalars(select(regs.c.user_id).where(regs.c.event_id == event_id,
                              regs.c.status.in_(ACTIVE), regs.c.closed_result.is_(None))).all())
            title, body = ("活動下架處置已解除", "已解除活動的下架處置，原取消狀態維持。") if status == "CANCELLED" else (
                "活動已重新開啟", "活動已重新開啟，沿用原訂時間。報名與參加資格依原期限及狀態判定。")
            for recipient in sorted(recipients):
                self.notify(conn, recipient, event_id, title, body, "governance:" + key)
            return dict(id=event_id, status=status, ownerId=owner_id)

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
                     status="TAKEN_DOWN", taken_down_at=now(), takedown_reason=code, version=event["version"] + 1))
        key = self.governance_audit(conn, actor, "EVENT", event["event_id"], "TAKE_DOWN_EVENT",
                                    {"status": event["status"]}, {"status": "TAKEN_DOWN", "reasonCode": code, "version": event["version"] + 1}, reason)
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
