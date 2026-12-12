"""Host-only event lifecycle: delete draft (FR-019), cancel event (FR-018), close registration early (FR-069)."""
import json
import uuid
from sqlalchemy import select
from .domain import ACTIVE, Input, Problem, StrictBool, StrictStr, require, now, clean, text_error, event_status
from .governance import retry_deadlock

EVENT_CANCELLED = "EVENT_CANCELLED"
CANCELLABLE = ("SCHEDULED", "OPEN", "CLOSED")


class CancelEventInput(Input):
    reason: StrictStr
    confirmed: StrictBool


class ConfirmInput(Input):
    confirmed: StrictBool


class HostingService:
    def hosted_event(self, conn, user, event_id):
        event = self.event_locked(conn, event_id)
        # Outsiders learn nothing; co-hosts are told the action is not theirs.
        require(user["user_id"] in self.host_ids(conn, event), "找不到活動", 404)
        return event

    def audit(self, conn, user, event_id, action, after, summary=None):
        # user is None for system actions (deadlines, automatic waitlist offers).
        conn.execute(self.t("audit_log").insert().values(log_id=str(uuid.uuid4()), actor_id=user["user_id"] if user else None, target_type="EVENT",
                     target_id=event_id, action=action, occurred_at=now(), outcome="SUCCESS",
                     after_state=json.dumps(after, ensure_ascii=False), summary=summary))

    def delete_draft(self, token, event_id, confirmed):
        require(confirmed, "請確認要刪除這份草稿", 422)
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            event = self.event_locked(conn, event_id)
            # The creator keeps this right even after an admin hands the draft to a successor and the
            # creator leaves the team (FR-019). Outsiders learn nothing; the team is told it is not theirs.
            creator = user["user_id"] == event["created_by"]
            require(creator or user["user_id"] in self.host_ids(conn, event), "找不到活動", 404)
            require(creator, "只有建立草稿的主辦人可以刪除草稿", 403)
            require(not event["published_at"], "已發布的活動不能刪除，請改用取消活動")
            table = self.t("event")
            conn.execute(table.update().where(table.c.event_id == event_id).values(deleted_at=now()))
            self.audit(conn, user, event_id, "DELETE_DRAFT", {"deleted": True})

    @retry_deadlock
    def cancel_event(self, token, event_id, values):
        if message := text_error(values.reason, 1, 500, True):
            raise Problem(message, 422, {"reason": message})
        require(values.confirmed, "請確認要取消這場活動", 422)
        reason = clean(values.reason)
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            event = self.hosted_event(conn, user, event_id)
            # Successor Owners keep this right; co-hosts never have it (FR-018, FR-021).
            require(user["user_id"] == event["owner_id"], "只有活動 Owner 可以取消活動", 403)
            status = event_status(event)
            require(status != "DRAFT", "草稿尚未發布，請直接刪除草稿")
            require(status != "CANCELLED", "這場活動已經取消", 409)
            require(status != "TAKEN_DOWN", "已下架的活動不能取消")
            require(status != "ENDED", "已結束的活動不能取消")
            require(status in CANCELLABLE, "簽到開始後不能取消活動")
            at = now()
            events, regs, invitations = self.t("event"), self.t("registration"), self.t("invitation")
            conn.execute(events.update().where(events.c.event_id == event_id).values(status="CANCELLED", cancelled_at=at, cancel_reason=reason))
            registrants = conn.scalars(select(regs.c.user_id).where(regs.c.event_id == event_id, regs.c.status.in_(ACTIVE))).all()
            conn.execute(regs.update().where(regs.c.event_id == event_id, regs.c.status.in_(ACTIVE))
                         .values(status="CANCELLED", closed_at=at, closed_result=EVENT_CANCELLED))
            # Unanswered or accepted-but-unused invitations close with the event: no one can respond or apply any more.
            invitees = conn.scalars(select(invitations.c.invitee_id).where(invitations.c.event_id == event_id,
                                    invitations.c.status.in_(("ISSUED", "ACCEPTED")))).all()
            # Pending cancellation requests and waitlist offers end with the event, once.
            requests, offers = self.t("cancellation_request"), self.t("waitlist_offer")
            conn.execute(requests.update().where(requests.c.status == "PENDING", requests.c.registration_id.in_(
                select(regs.c.registration_id).where(regs.c.event_id == event_id))).values(status="CLOSED", resolved_at=at))
            conn.execute(offers.update().where(offers.c.event_id == event_id, offers.c.resolved_at.is_(None))
                         .values(status="CLOSED", resolved_at=at))
            recipients = {*registrants, *invitees, *self.host_ids(conn, event)} - {user["user_id"]}
            for recipient in sorted(recipients):
                self.notify(conn, recipient, event_id, "活動已取消", f"{event['title']}：主辦已取消這場活動。原因：{reason}", f"event-cancelled:{event_id}")
            self.audit(conn, user, event_id, "CANCEL_EVENT", {"status": "CANCELLED", "closedRegistrations": len(registrants)}, reason)

    def close_registration(self, token, event_id, confirmed):
        require(confirmed, "請確認要提前截止報名", 422)
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            event = self.hosted_event(conn, user, event_id)
            # The original creator while still Owner; successors and co-hosts do not inherit it (FR-069).
            require(user["user_id"] == event["owner_id"] == event["created_by"], "只有建立活動的現任主辦可以提前截止報名", 403)
            require(event_status(event) == "OPEN", "只有開放報名中的活動可以提前截止")
            table = self.t("event")
            # The original deadline stays; only the actual closing time is added and it can never be reopened.
            conn.execute(table.update().where(table.c.event_id == event_id).values(registration_closed_early_at=now()))
            self.audit(conn, user, event_id, "CLOSE_REGISTRATION_EARLY", {"registrationClosedEarly": True})
