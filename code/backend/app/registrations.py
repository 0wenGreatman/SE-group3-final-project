"""Participant cancellation (FR-039, FR-070), waitlist promotion (FR-035～037, FR-040, FR-071, FR-072)
and closing unfinished items when check-in opens (FR-076).

Time rules (BR-016～018), all in Asia/Taipei:
- PENDING / WAITLISTED: may be withdrawn any time before check-in opens.
- APPROVED: free cancellation more than 48 hours before the start and not on the event day;
  within 48 hours (still not the event day) only a cancellation request reviewed by the hosts;
  on the event day (from 00:00) or after check-in opens, no new cancellation.
- A pending request is approved automatically at min(request + 12h, event day 00:00, check-in).

Waitlist (BR-020～024, BR-027):
- A freed seat goes to the earliest WAITLISTED registration (original registration time; PENDING is skipped)
  as an offer that reserves the seat, until 24 hours before the start.
- An automatic offer expires at min(issue + 12h, event day 00:00); only the invitee's acceptance approves.
- Declining or expiry ends that waitlist registration (it loses its place) and offers the seat to the next one.
- From 24 hours before the start until check-in, hosts may offer a free seat to any waitlisted registration
  (not necessarily in order) or to an eligible member; it expires at min(issue + 12h, check-in).
- When check-in opens, unfinished PENDING / WAITLISTED registrations and open offers close, once.
"""
from datetime import timedelta
import uuid
from sqlalchemy import select, and_, union
from .governance import retry_deadlock
from .domain import ACTIVE, Input, Problem, StrictBool, StrictStr, require, now, clean, text_error

REQUEST_OPEN = "PENDING"
OFFER_OPEN = "OFFERED"
# FR-038: the participant keeps seeing these closed registrations (read-only history).
# INVITATION_REVOKED is excluded here because this list also grants access to the event, and revoking an invitation
# removes access (FR-029). The member still sees that cancellation through a registration-only row in the snapshot.
HISTORY_RESULTS = ("SELF_CANCELLED", "CANCEL_APPROVED", "CANCEL_AUTO_APPROVED", "OFFER_DECLINED", "OFFER_EXPIRED",
                   "CHECKIN_CLOSED", "EVENT_CANCELLED", "ACCOUNT_SUSPENDED")


class CancelRegistrationInput(Input):
    confirmed: StrictBool
    reason: StrictStr = ""


class CancelDecisionInput(Input):
    decision: StrictStr
    note: StrictStr = ""


class ManualOfferInput(Input):
    registrationId: StrictStr | None = None
    userId: StrictStr | None = None


class MemberLookupInput(Input):
    reference: StrictStr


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


def auto_offer_cutoff(event):
    # FR-040: independent of the registration deadline.
    return event["start_at"] - timedelta(hours=24)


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
        regs, offers = self.t("registration"), self.t("waitlist_offer")
        conn.execute(regs.update().where(regs.c.registration_id == row["registration_id"])
                     .values(status="CANCELLED", closed_at=at or now(), closed_result=result))
        # Withdrawing while holding an offer gives the reserved seat back as well.
        conn.execute(offers.update().where(offers.c.registration_id == row["registration_id"], offers.c.resolved_at.is_(None))
                     .values(status="CLOSED", resolved_at=at or now()))

    def notify_hosts(self, conn, event, title, body, source):
        for host in self.host_ids(conn, event):
            self.notify(conn, host, event["event_id"], title, body, source)

    @retry_deadlock
    def cancel_registration(self, token, registration_id, values):
        require(values.confirmed, "請確認要取消報名", 422)
        # Commit passed deadlines first: a refused request below must not roll them back.
        self.sweep()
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
                self.governance_audit(conn, user, "EVENT", event["event_id"], "SELF_CANCEL_REGISTRATION",
                           {"registrationId": registration_id, "status": row["status"]},
                           {"registrationId": registration_id, "status": "CANCELLED", "closedResult": "SELF_CANCELLED"},
                           "參與者自行取消報名")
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

    @retry_deadlock
    def resolve_cancel_request(self, token, request_id, values):
        # Commit passed deadlines first: a refused request below must not roll them back.
        self.sweep()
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
            require(event["status"] not in ("CANCELLED", "TAKEN_DOWN"), "活動已取消或下架，不能審核取消申請", 409)
            self.settle_event(conn, event)
            request = conn.execute(select(requests).where(requests.c.request_id == request_id).with_for_update()).mappings().one()
            require(request["status"] == REQUEST_OPEN, "這筆取消申請已經處理", 409)
            # A registration that already ended keeps the result it ended with (as with the automatic approval).
            require(row["status"] in ACTIVE and not row["closed_result"], "這筆報名已結束，不能再審核取消申請", 409)
            at = now()
            note = clean(values.note)
            conn.execute(requests.update().where(requests.c.request_id == request_id).values(
                status=values.decision, resolved_by=user["user_id"], resolved_at=at, review_note=note or None))
            self.audit(conn, user, event["event_id"], f"CANCEL_REQUEST_{values.decision}",
                       {"requestId": request_id, "registrationId": registration_id})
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
        self.promote(conn, event)

    def promote(self, conn, event):
        """Offers every free seat to the next waitlisted registration while the automatic period lasts."""
        if event["capacity"] is None or not event["published_at"] or event["status"] in ("CANCELLED", "TAKEN_DOWN"):
            return
        at = now()
        if at >= auto_offer_cutoff(event):
            return
        regs, offers = self.t("registration"), self.t("waitlist_offer")
        users = self.t("user")
        active_member = select(users.c.user_id).where(users.c.user_id == regs.c.user_id, users.c.account_status == "ACTIVE", users.c.email_verified_at.is_not(None)).exists()
        holding = select(offers.c.offer_id).where(offers.c.registration_id == regs.c.registration_id, offers.c.resolved_at.is_(None)).exists()
        while self.approved_count(conn, event["event_id"]) + self.reserved_count(conn, event["event_id"]) < event["capacity"]:
            candidate = conn.execute(select(regs).where(regs.c.event_id == event["event_id"], regs.c.status == "WAITLISTED",
                                     regs.c.closed_result.is_(None), ~holding, active_member)
                                     .order_by(regs.c.registered_at, regs.c.registration_id).limit(1).with_for_update()).mappings().first()
            if not candidate:
                return
            self.issue_offer(conn, event, candidate["user_id"], candidate["registration_id"], None, "WAITLIST",
                             min(at + timedelta(hours=12), event_day(event)))

    def issue_offer(self, conn, event, user_id, registration_id, issued_by, offer_type, expires):
        offer_id = str(uuid.uuid4())
        conn.execute(self.t("waitlist_offer").insert().values(offer_id=offer_id, event_id=event["event_id"], invitee_id=user_id,
                     registration_id=registration_id, issued_by=issued_by, offer_type=offer_type, status=OFFER_OPEN,
                     issued_at=now(), expires_at=expires))
        self.audit(conn, {"user_id": issued_by} if issued_by else None, event["event_id"], "MANUAL_OFFER" if issued_by else "AUTO_OFFER",
                   {"offerId": offer_id, "type": offer_type, "registrationId": registration_id})
        self.notify(conn, user_id, event["event_id"], "遞補邀請",
                    f"{event['title']}：有名額為你保留，請在 {expires:%m/%d %H:%M} 前接受，逾期視同放棄。", f"offer:{offer_id}")
        return offer_id

    def manual_offer_event(self, conn, user, event_id):
        event = self.event_locked(conn, event_id)
        require(user["user_id"] in self.host_ids(conn, event), "找不到活動", 404)
        self.settle_event(conn, event)
        require(event["capacity"] is not None, "指定名單活動沒有名額與候補")
        require(event["published_at"] and event["status"] not in ("CANCELLED", "TAKEN_DOWN"), "活動目前無法邀請加入")
        at = now()
        require(at >= auto_offer_cutoff(event), "活動開始前 24 小時起才能人工遞補，在這之前由系統自動遞補")
        require(at < check_in_opens(event), "簽到開始後不能再邀請加入")
        return event

    def eligible_member(self, conn, user, event, reference, by_id=False):
        member = self.find_invitee(conn, user, event, reference, by_id=by_id)
        regs, offers = self.t("registration"), self.t("waitlist_offer")
        require(self.has_access(conn, member, event), "找不到可邀請的會員", 404)
        require(not conn.scalar(select(regs.c.registration_id).where(regs.c.event_id == event["event_id"], regs.c.user_id == member["user_id"],
                regs.c.status.in_(ACTIVE), regs.c.closed_result.is_(None)).limit(1)), "這位會員已有有效報名，請從報名名單邀請遞補", 409)
        require(not conn.scalar(select(offers.c.offer_id).where(offers.c.event_id == event["event_id"], offers.c.invitee_id == member["user_id"],
                offers.c.status == OFFER_OPEN).limit(1)), "這位會員已有尚未回覆的邀請", 409)
        return member

    @retry_deadlock
    def preview_offer_member(self, token, event_id, reference):
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            event = self.manual_offer_event(conn, user, event_id)
            member = self.eligible_member(conn, user, event, reference)
            return dict(id=member["user_id"], nickname=member["display_name"])

    @retry_deadlock
    def create_manual_offer(self, token, event_id, values):
        require(bool(values.registrationId) != bool(values.userId), "請選擇一位候補或會員", 422)
        self.sweep()
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            event = self.manual_offer_event(conn, user, event_id)
            require(self.approved_count(conn, event_id) + self.reserved_count(conn, event_id) < event["capacity"], "目前沒有空出的名額", 409)
            regs, offers = self.t("registration"), self.t("waitlist_offer")
            if values.registrationId:
                row = conn.execute(select(regs).where(regs.c.registration_id == values.registrationId, regs.c.event_id == event_id)
                                   .with_for_update()).mappings().first()
                require(row and row["status"] == "WAITLISTED" and not row["closed_result"], "只能邀請候補中的報名", 409)
                require(not conn.scalar(select(offers.c.offer_id).where(offers.c.registration_id == row["registration_id"],
                        offers.c.resolved_at.is_(None)).limit(1)), "這位候補已有尚未回覆的邀請", 409)
                target, registration_id, kind = row["user_id"], row["registration_id"], "WAITLIST"
            else:
                member = self.eligible_member(conn, user, event, values.userId, by_id=True)
                target, registration_id, kind = member["user_id"], None, "MANUAL_JOIN"
            at = now()
            offer_id = self.issue_offer(conn, event, target, registration_id, user["user_id"], kind,
                                        min(at + timedelta(hours=12), check_in_opens(event)))
            return dict(id=offer_id)

    @retry_deadlock
    def respond_offer(self, token, offer_id, accept):
        # Commit passed deadlines first: a refused request below must not roll them back.
        self.sweep()
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            offers, regs = self.t("waitlist_offer"), self.t("registration")
            row = conn.execute(select(offers).where(offers.c.offer_id == offer_id, offers.c.invitee_id == user["user_id"])).mappings().first()
            require(row, "找不到這份遞補邀請", 404)
            event = self.event_locked(conn, row["event_id"])
            require(event["status"] not in ("CANCELLED", "TAKEN_DOWN"), "活動已取消或下架，不能回覆遞補邀請", 409)
            self.settle_event(conn, event)
            offer = conn.execute(select(offers).where(offers.c.offer_id == offer_id).with_for_update()).mappings().one()
            require(offer["status"] == OFFER_OPEN, "這份遞補邀請已結束，不能再回覆", 409)
            at = now()
            conn.execute(offers.update().where(offers.c.offer_id == offer_id).values(
                status="ACCEPTED" if accept else "DECLINED", resolved_at=at))
            notes = self.t("notification")
            conn.execute(notes.update().where(notes.c.user_id == user["user_id"], notes.c.source_event_key == f"offer:{offer_id}",
                         notes.c.read_at.is_(None)).values(read_at=at))
            registration = offer["registration_id"] and conn.execute(
                select(regs).where(regs.c.registration_id == offer["registration_id"]).with_for_update()).mappings().one()
            if not accept:
                if registration and registration["status"] == "WAITLISTED" and not registration["closed_result"]:
                    self.close_registration_row(conn, event, registration, "OFFER_DECLINED", at)
                self.seat_released(conn, event)
                return "DECLINED"
            if registration:
                require(registration["status"] == "WAITLISTED" and not registration["closed_result"], "這筆候補已結束", 409)
                conn.execute(regs.update().where(regs.c.registration_id == registration["registration_id"]).values(status="APPROVED", reviewed_at=at))
                registration_id = registration["registration_id"]
            else:
                # A manual join offer creates the registration only once accepted (FR-072).
                require(not conn.scalar(select(regs.c.registration_id).where(regs.c.event_id == event["event_id"],
                        regs.c.user_id == user["user_id"], regs.c.status.in_(ACTIVE)).limit(1)), "你已經報名此活動", 409)
                registration_id = str(uuid.uuid4())
                conn.execute(regs.insert().values(registration_id=registration_id, event_id=event["event_id"], user_id=user["user_id"],
                             status="APPROVED", registered_at=at, reviewed_at=at, reviewed_by=offer["issued_by"]))
                conn.execute(offers.update().where(offers.c.offer_id == offer_id).values(registration_id=registration_id))
            self.notify(conn, user["user_id"], event["event_id"], "報名已核准", f"{event['title']}：你已接受遞補，正式加入活動。", f"offer-accepted:{offer_id}")
            self.notify_hosts(conn, event, "候補已接受遞補", f"{user['display_name']} 已接受「{event['title']}」的遞補邀請。", f"offer-accepted:{offer_id}")
            return "ACCEPTED"

    def settle_event(self, conn, event, *, at=None):
        """Applies every deadline that has passed for this event, under the caller's event lock. Idempotent."""
        at = at or now()
        requests, regs = self.t("cancellation_request"), self.t("registration")
        due = conn.execute(select(requests).join(regs, regs.c.registration_id == requests.c.registration_id).where(
            regs.c.event_id == event["event_id"], requests.c.status == REQUEST_OPEN, requests.c.deadline_at <= at)
            .with_for_update()).mappings().all()
        for request in due:
            conn.execute(requests.update().where(requests.c.request_id == request["request_id"])
                         .values(status="AUTO_APPROVED", resolved_at=request["deadline_at"]))
            self.audit(conn, None, event["event_id"], "CANCEL_REQUEST_AUTO_APPROVED",
                       {"requestId": request["request_id"], "registrationId": request["registration_id"]})
            row = conn.execute(select(regs).where(regs.c.registration_id == request["registration_id"])).mappings().one()
            if row["status"] in ACTIVE and not row["closed_result"]:
                self.close_registration_row(conn, event, row, "CANCEL_AUTO_APPROVED", request["deadline_at"])
                self.notify(conn, row["user_id"], event["event_id"], "取消申請已自動核准",
                            f"{event['title']}：主辦未在期限前回覆，你的報名已取消。", f"cancel-result:{request['request_id']}")
                self.seat_released(conn, event)
        offers = self.t("waitlist_offer")
        expired = conn.execute(select(offers).where(offers.c.event_id == event["event_id"], offers.c.status == OFFER_OPEN,
                               offers.c.expires_at <= at).order_by(offers.c.expires_at).with_for_update()).mappings().all()
        for offer in expired:
            conn.execute(offers.update().where(offers.c.offer_id == offer["offer_id"]).values(status="EXPIRED", resolved_at=offer["expires_at"]))
            self.notify(conn, offer["invitee_id"], event["event_id"], "遞補邀請已過期",
                        f"{event['title']}：你沒有在期限前接受，已退出候補。若仍想參加，請在報名期間重新報名。", f"offer-expired:{offer['offer_id']}")
            if offer["registration_id"]:
                row = conn.execute(select(regs).where(regs.c.registration_id == offer["registration_id"])).mappings().one()
                if row["status"] == "WAITLISTED" and not row["closed_result"]:
                    self.close_registration_row(conn, event, row, "OFFER_EXPIRED", offer["expires_at"])
            self.seat_released(conn, event)

        if at >= check_in_opens(event) and event["published_at"] and event["status"] != "CANCELLED":
            self.close_at_check_in(conn, event)

    def close_at_check_in(self, conn, event):
        """FR-076: nothing unfinished can be approved or accepted once check-in opens; history stays."""
        regs, offers = self.t("registration"), self.t("waitlist_offer")
        closing = check_in_opens(event)
        conn.execute(offers.update().where(offers.c.event_id == event["event_id"], offers.c.status == OFFER_OPEN)
                     .values(status="CLOSED", resolved_at=closing))
        rows = conn.execute(select(regs).where(regs.c.event_id == event["event_id"], regs.c.status.in_(("PENDING", "WAITLISTED")),
                            regs.c.closed_result.is_(None)).with_for_update()).mappings().all()
        for row in rows:
            conn.execute(regs.update().where(regs.c.registration_id == row["registration_id"])
                         .values(closed_at=closing, closed_result="CHECKIN_CLOSED"))
            if now() >= event["end_at"]:
                continue  # Rows from events that ended before this rule existed close quietly.
            self.notify(conn, row["user_id"], event["event_id"], "報名已關閉",
                        f"{event['title']}：簽到已開始，{'待審核' if row['status'] == 'PENDING' else '候補'}的報名不能再加入活動。",
                        f"checkin-closed:{row['registration_id']}")

    def due_event_ids(self, conn):
        requests, regs, offers, events = (self.t(t) for t in ("cancellation_request", "registration", "waitlist_offer", "event"))
        at = now()
        checking_in = and_(events.c.published_at.is_not(None), events.c.status != "CANCELLED",
                           events.c.start_at <= at + timedelta(minutes=30))
        # One round trip: this check runs before every read of the state.
        return set(conn.scalars(union(
            select(regs.c.event_id).join(requests, regs.c.registration_id == requests.c.registration_id)
            .where(requests.c.status == REQUEST_OPEN, requests.c.deadline_at <= at),
            select(offers.c.event_id).where(offers.c.status == OFFER_OPEN, offers.c.expires_at <= at),
            select(regs.c.event_id).join(events, events.c.event_id == regs.c.event_id).where(
                checking_in, regs.c.status.in_(("PENDING", "WAITLISTED")), regs.c.closed_result.is_(None)),
            select(offers.c.event_id).join(events, events.c.event_id == offers.c.event_id).where(
                checking_in, offers.c.status == OFFER_OPEN),
        )))

    @retry_deadlock
    def sweep(self, conn=None):
        """Background and pre-read pass: settle each event with a passed deadline in its own transaction.
        Given the caller's idle connection, it works on that one, so a read needs one pooled connection, not two."""
        if conn is not None:
            return self._settle_due(conn)
        with self.db.engine.connect() as conn:
            return self._settle_due(conn)

    def _settle_due(self, conn):
        event_ids = self.due_event_ids(conn)
        conn.rollback()
        events = self.t("event")
        for event_id in sorted(event_ids):
            with conn.begin():
                event = conn.execute(select(events).where(events.c.event_id == event_id).with_for_update()).mappings().first()
                if event:
                    self.settle_event(conn, event)
        return len(event_ids)
