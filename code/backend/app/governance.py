"""Transactional administrative takedown and account governance (F24)."""
import uuid
from functools import wraps
from sqlalchemy.exc import OperationalError
from sqlalchemy import select, or_
from .domain import Input, StrictBool, StrictStr, ACTIVE, require, now, clean, text_error, event_status, millis


class SuccessionInput(Input):
    successorId: StrictStr
    reason: StrictStr
    confirmed: StrictBool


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
            event = self.event_locked(conn, reference.strip())
            return {**self.governance_event(event), "takedownReason": event["takedown_reason"],
                    "successors": self.successor_candidates(conn, event)}

    def successor_candidates(self, conn, event):
        orgs, users, regs, offers, checks = [self.t(t) for t in ("event_organizer", "user", "registration", "waitlist_offer", "check_in")]
        candidates = conn.execute(select(users.c.user_id, users.c.display_name).distinct().join(orgs, orgs.c.user_id == users.c.user_id)
            .where(orgs.c.event_id == event["event_id"], orgs.c.removed_at.is_(None), users.c.account_status == "ACTIVE",
                   users.c.email_verified_at.is_not(None), users.c.user_id != event["owner_id"])).mappings().all()
        result = []
        for c in candidates:
            member = c["user_id"]
            participating = conn.scalar(select(regs.c.registration_id).where(regs.c.event_id == event["event_id"], regs.c.user_id == member,
                          regs.c.status.in_(ACTIVE), regs.c.closed_result.is_(None)).limit(1))
            checked = conn.scalar(select(checks.c.checkin_id).join(regs, regs.c.registration_id == checks.c.registration_id)
                          .where(regs.c.event_id == event["event_id"], regs.c.user_id == member).limit(1))
            offered = conn.scalar(select(offers.c.offer_id).where(offers.c.event_id == event["event_id"], offers.c.invitee_id == member,
                          offers.c.status == "OFFERED", offers.c.expires_at > now()).limit(1))
            if not participating and not checked and not offered:
                result.append(dict(id=member, nickname=c["display_name"]))
        return result

    def reopen_event(self, token, event_id, values):
        # Authenticate before capturing failure evidence; never log unknown callers or private payloads.
        with self.db.engine.begin() as conn:
            actor = dict(self.admin(conn, token))
        try:
            return self._reopen_event(token, event_id, values)
        except Exception:
            # Observe state after rollback; another attempt may have committed meanwhile.
            with self.db.engine.begin() as conn:
                events = self.t("event")
                retained = conn.execute(select(events.c.owner_id, events.c.status).where(events.c.event_id == event_id)).mappings().first()
                observed = dict(retained) if retained else {}
                conn.execute(self.t("audit_log").insert().values(log_id=str(uuid.uuid4()), actor_id=actor["user_id"],
                    target_type="EVENT", target_id=event_id[:128], action="REOPEN_EVENT", occurred_at=now(), outcome="FAILED",
                    before_state=None, after_state={"observedAfterFailure": observed, "successorId": values.successorId[:128],
                    "reason": clean(values.reason) if not text_error(values.reason, 1, 1000, True) else "管理原因未通過驗證"},
                    summary="本次指派與復開未提交變更；記錄失敗後觀察狀態"))
            raise

    @retry_deadlock
    def _reopen_event(self, token, event_id, values):
        reason = self.governance_reason(values)
        with self.db.engine.begin() as conn:
            actor = self.admin(conn, token)
            users, orgs, events, regs = [self.t(t) for t in ("user", "event_organizer", "event", "registration")]
            successor = conn.execute(select(users).where(users.c.user_id == values.successorId).with_for_update()).mappings().first()
            event = self.event_locked(conn, event_id)
            require(event["status"] == "TAKEN_DOWN" and event["takedown_reason"] == "OWNER_SUSPENDED", "僅 Owner 停權原因下架的活動可指派復開", 409)
            require(not event["end_at"] or now() < event["end_at"], "活動已到原訂結束時間，不能復開", 409)
            require(successor and values.successorId in {c["id"] for c in self.successor_candidates(conn, event)}, "請選擇有效的既有共同主辦人", 409)
            team = conn.execute(select(orgs).where(orgs.c.event_id == event_id, orgs.c.removed_at.is_(None)).with_for_update()).mappings().all()
            require(len(team) <= 4 and len({r["user_id"] for r in team}) == len(team), "主辦團隊資料不符合人數或唯一性限制", 409)
            if event["start_at"] and event["end_at"]:
                self.settle_event(conn, event)  # Still TAKEN_DOWN: expiration cannot promote new offers.
            status = event_status({**event, "status": "DRAFT" if not event["published_at"] else "SCHEDULED"})
            conn.execute(orgs.update().where(orgs.c.event_id == event_id, orgs.c.user_id == values.successorId,
                         orgs.c.removed_at.is_(None)).values(removed_at=now()))
            conn.execute(events.update().where(events.c.event_id == event_id).values(owner_id=values.successorId,
                         status=status, taken_down_at=None, takedown_reason=None))
            conn.execute(self.t("ownership_transfer").insert().values(transfer_id=str(uuid.uuid4()), event_id=event_id,
                         from_owner=event["owner_id"], to_owner=values.successorId, admin_id=actor["user_id"], transferred_at=now(), outcome="SUCCESS"))
            before = dict(status=event["status"], ownerId=event["owner_id"], cohostIds=[r["user_id"] for r in team])
            after = dict(status=status, ownerId=values.successorId, cohostIds=[r["user_id"] for r in team if r["user_id"] != values.successorId])
            key = self.governance_audit(conn, actor, "EVENT", event_id, "REOPEN_EVENT", before, after, reason)
            recipients = {event["owner_id"], values.successorId, *after["cohostIds"]}
            recipients.update(conn.scalars(select(regs.c.user_id).where(regs.c.event_id == event_id,
                              regs.c.status.in_(ACTIVE), regs.c.closed_result.is_(None))).all())
            for recipient in sorted(recipients):
                self.notify(conn, recipient, event_id, "活動已重新開啟", "活動已由新主辦接任並重新開啟，沿用原訂時間；報名與參加資格仍依原期限及狀態判定。", "governance:" + key)
            return dict(id=event_id, status=status, ownerId=values.successorId)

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
