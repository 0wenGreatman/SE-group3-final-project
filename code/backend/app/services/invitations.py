import secrets

from ..domain import event_status, invitation_window_open, require
from ..governance import retry_deadlock
from .credentials import digest, uid

NOT_INVITABLE = "找不到可邀請的會員"
INVITATION_NOT_FOUND = "找不到這筆邀請"
LIVE_INVITATION = ("ISSUED", "ACCEPTED")


class InvitationWorkflows:
    def invitable_event(self, conn, user, event_id):
        event = self.event_locked(conn, event_id)
        require(self.has_access(conn, user, event), "找不到活動", 404)
        # A successor Owner does not inherit this right (FR-027).
        require(user["user_id"] == event["owner_id"] == event["created_by"], "只有建立活動的現任主辦可以管理邀請", 403)
        require(event["visibility"] == "INVITATION_ONLY", "只有指定名單活動可以發送邀請")
        require(invitation_window_open(event), "簽到開啟後不能再管理邀請")
        return event

    def find_invitee(self, conn, user, event, reference, by_id=False):
        require(self.rate(f"invite:{user['user_id']}", 30, 300), "操作太頻繁，請稍後再試", 429)
        reference = reference.strip()
        if by_id or "@" not in reference:
            invitee = self.accounts.lock_user_by_exact_id(conn, reference)
        else:
            invitee = self.accounts.lock_user_by_exact_email(conn, reference)
        # One message for every refusal, so this cannot be used to probe accounts.
        require(invitee and invitee["email_verified_at"] and invitee["account_status"] == "ACTIVE"
                and invitee["user_id"] not in self.host_ids(conn, event), NOT_INVITABLE, 404)
        return invitee

    @retry_deadlock
    def preview_invitee(self, token, event_id, address):
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            event = self.invitable_event(conn, user, event_id)
            invitee = self.find_invitee(conn, user, event, address)
            return dict(id=invitee["user_id"], nickname=invitee["display_name"])

    def notify_invited(self, conn, invitation_id, invitee_id, event):
        self.notify(conn, invitee_id, event["event_id"], "活動邀請", f"{event['title']}：邀請你參加，請同意或拒絕。", f"invitation:{invitation_id}")

    @retry_deadlock
    def invite(self, token, event_id, user_id):
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            event = self.invitable_event(conn, user, event_id)
            invitee = self.find_invitee(conn, user, event, user_id, by_id=True)
            # An accepted invitation stops counting once its application was rejected (BR-008).
            require(not self.invitations.live_unrejected_id(conn, event_id, invitee["user_id"], LIVE_INVITATION),
                    "這位會員已有有效邀請", 409)
            invitation_id = uid()
            # Access comes from the account match; the required hash is never handed out.
            self.invitations.create(conn, invitation_id, event_id, invitee["user_id"], user["user_id"],
                                    digest(secrets.token_urlsafe(32)), self._now())
            if event["published_at"]:
                self.notify_invited(conn, invitation_id, invitee["user_id"], event)
            return dict(id=invitation_id, nickname=invitee["display_name"])

    def respond_invitation(self, token, invitation_id, status):
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            row = self.invitations.for_invitee(conn, invitation_id, user["user_id"])
            require(row, INVITATION_NOT_FOUND, 404)
            event = self.event_locked(conn, row["event_id"])
            # Only an Invitation-only event's invitations count (see save_event).
            require(event["published_at"] and event["visibility"] == "INVITATION_ONLY", INVITATION_NOT_FOUND, 404)
            row = self.invitations.lock(conn, invitation_id)
            require(row["status"] == "ISSUED", "這筆邀請已處理或已失效", 409)
            require(event_status(event) in ("SCHEDULED", "OPEN"), "報名已截止，不能再回應邀請")
            self.invitations.respond(conn, invitation_id, status, self._now())
            self.notices.mark_read(conn, user["user_id"], self._now(), source=f"invitation:{invitation_id}")

    @retry_deadlock
    def revoke_invitation(self, token, invitation_id):
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            row = self.invitations.by_id(conn, invitation_id)
            require(row, INVITATION_NOT_FOUND, 404)
            event = self.invitable_event(conn, user, row["event_id"])
            row = self.invitations.lock(conn, invitation_id)
            require(row["status"] in LIVE_INVITATION, "這筆邀請已處理或已失效", 409)
            # A cancellation request whose deadline already passed is approved first, under the event lock taken above,
            # even if the background sweep has not reached it yet (FR-070). Drafts have no registrations to settle,
            # and may not have a start time yet.
            if event["published_at"]:
                self.settle_event(conn, event)
            # Older accepted rows from a rejected application must not keep access alive.
            self.invitations.revoke_for_invitee(conn, row["event_id"], row["invitee_id"], LIVE_INVITATION, self._now())
            self.participation.close_active_registrations(
                conn, row["event_id"], row["invitee_id"], "CANCELLED", "INVITATION_REVOKED", self._now(),
            )
            # A pending cancellation request must not later turn INVITATION_REVOKED into CANCEL_APPROVED.
            self.participation.close_open_cancel_requests(conn, row["event_id"], row["invitee_id"], self._now())
            if event["published_at"]:
                self.notify(conn, row["invitee_id"], row["event_id"], "活動邀請已撤銷", f"{event['title']}：主辦已撤銷你的邀請，相關報名也已取消。", f"invitation-revoked:{invitation_id}")
