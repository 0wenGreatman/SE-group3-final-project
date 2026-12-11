import secrets

from ..domain import Problem, can_review, event_status, event_values, require
from ..governance import retry_deadlock
from .credentials import digest, uid
from .invitations import LIVE_INVITATION


class EventWorkflows:
    def host_ids(self, conn, event):
        return [event["owner_id"], *self.events.cohost_ids(conn, event["event_id"])]

    def event_locked(self, conn, event_id):
        row = self.events.lock_live_event(conn, event_id)
        require(row, "找不到活動", 404)
        return row

    def hold_owner_account(self, conn, event_id):
        """Call before event_locked when the owner is notified later: the notification's foreign key locks their account.

        Host edits lock the account first and then the event; the opposite order deadlocks with them."""
        self.accounts.share_lock_user(conn, self.events.owner_id(conn, event_id))

    def has_access(self, conn, user, event):
        # Checked on every request: knowing an event ID never grants access by itself.
        if event["visibility"] == "PUBLIC" or user["user_id"] in self.host_ids(conn, event):
            return True
        if not event["published_at"]:
            return False
        # Registrants of a cancelled event can still open it to see what happened.
        if self.participation.access_registration_id(conn, event["event_id"], user["user_id"]):
            return True
        if event["visibility"] == "INVITATION_ONLY":
            # Bound to the logged-in account, so a forwarded link grants nothing.
            return bool(self.invitations.live_id(conn, event["event_id"], user["user_id"], LIVE_INVITATION))
        return bool(self.rooms.event_access_id(conn, event["event_id"], user["user_id"]))

    def repeat_event(self, token, event_id):
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            event = self.event_locked(conn, event_id)
            require(self.has_access(conn, user, event), "找不到活動", 404)
            # Successor Owners keep this right (PRD), unlike invitations and code changes.
            require(user["user_id"] == event["owner_id"], "只有現任主辦可以再辦一次", 403)
            require(event["published_at"], "草稿不能再辦一次，請直接編輯")
            new_id = uid()
            # F19: settings only; times, room code, registrations, check-ins and reviews start fresh.
            data = {key: event[key] for key in ("title", "description", "region", "location",
                                           "event_type", "visibility", "approval_mode", "capacity")}
            self.events.create(conn, new_id, user["user_id"], data, source_event_id=event_id)
            active = self.events.active_categories_for_event(conn, event_id)
            if active:
                self.events.add_categories(conn, new_id, active)
            team = self.events.cohost_ids(conn, event_id)
            listed = self.invitations.unrevoked_invitee_ids(conn, event_id)
            # Only accounts that could be appointed or invited today are copied (active and verified).
            usable = set(self.accounts.active_verified_user_ids(conn, {*team, *listed}))
            # The rerunning Owner leads the new team, so it stays one Owner plus at most four co-hosts (FR-020).
            cohosts = [c for c in team if c != user["user_id"] and c in usable]
            for cohost in cohosts:
                self.events.add_cohost(conn, uid(), new_id, cohost, user["user_id"], self._now())
            if event["visibility"] == "INVITATION_ONLY":
                hosts = {user["user_id"], *cohosts}
                # FR-025: everyone still on the list, including those who declined, gets a fresh invitation to answer.
                invitees = {i for i in listed if i not in hosts and i in usable}
                for invitee in sorted(invitees):
                    self.invitations.create(conn, uid(), new_id, invitee, user["user_id"],
                                            digest(secrets.token_urlsafe(32)), self._now())
            return new_id

    @retry_deadlock
    def save_event(self, token, values, publish, event_id=None, version=None):
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            existing = self.event_locked(conn, event_id) if event_id else None
            allowed = self.events.lock_active_categories(conn)
            if existing:
                require(self.has_access(conn, user, existing), "找不到活動", 404)
                require(user["user_id"] in self.host_ids(conn, existing), "你沒有此活動的管理權限", 403)
                require(existing["status"] != "TAKEN_DOWN", "已下架活動不能編輯或發布", 409)
                require(not existing["published_at"] or can_review(existing), "已超過可編輯時間或活動無法編輯")
                # Optimistic lock: a host who saves a copy loaded before someone else's save must reload first,
                # so a stale form cannot quietly put back what the other host changed.
                # fields.version tells the editor to offer reloading the latest content.
                if version is None:
                    raise Problem("活動內容可能已更新，請重新整理頁面後再儲存。", 409, {"version": "missing"})
                if version != existing["version"]:
                    raise Problem("活動已被其他主辦成員修改，請重新確認後再儲存。", 409, {"version": "stale"})
                # Already published, unchanged inactive categories may be retained.
                if existing["published_at"]:
                    allowed += self.events.category_ids(conn, event_id)
            data, categories = event_values(values, publish or bool(existing and existing["published_at"]), allowed)
            if existing and existing["published_at"]:
                for key in ("start_at", "end_at", "registration_start_at", "approval_mode", "visibility"):
                    require(data[key] == existing[key], "發布後不得變更活動時間、報名開始、存取模式與審核方式")
                if data["registration_end_at"] != existing["registration_end_at"]:
                    require(user["user_id"] == existing["owner_id"] == existing["created_by"] and event_status(existing) == "OPEN"
                            and data["registration_end_at"] > existing["registration_end_at"], "僅主辦可在報名中延後截止，不得縮短")
                self.settle_event(conn, existing)  # An offer that just expired no longer holds a seat (BR-022).
                require(data["capacity"] is None or data["capacity"] >= self.approved_count(conn, event_id) + self.reserved_count(conn, event_id), "人數上限不可低於已核准與保留名額")
                if any(data[k] != existing[k] for k in ("location", "region")):
                    source = uid()
                    for recipient in self.participation.active_registrant_ids(conn, event_id):
                        self.notify(conn, recipient, event_id, "活動地點更新", f"{data['title']}：{data['region']} {data['location']}", source)
            elif publish:
                require(data["registration_end_at"] > self._now(), "報名截止已過，請更新日期後再發布")
                data.update(published_at=self._now(), status="SCHEDULED")
            saved_version = existing["version"] + 1 if existing else 1
            if existing:
                self.events.update(conn, event_id, {**data, "version": saved_version})
                self.events.delete_categories(conn, event_id)
            else:
                event_id = uid()
                self.events.create(conn, event_id, user["user_id"], data)
            if categories:
                self.events.add_categories(conn, event_id, categories)
            if existing and existing["published_at"] and data["capacity"] != existing["capacity"]:
                # A raised capacity frees seats for the waitlist (FR-037).
                self.promote(conn, self.events.by_id(conn, event_id))
            code_taken = self.sync_room_code(conn, user, event_id, existing, data["visibility"], values.roomCode.strip(), publish)
            if publish and not (existing and existing["published_at"]):
                if data["visibility"] == "INVITATION_ONLY":
                    # Invitees added to the draft only hear about it now.
                    for row in self.invitations.issued_for_event(conn, event_id):
                        self.notify_invited(conn, row["invitation_id"], row["invitee_id"], dict(event_id=event_id, title=data["title"]))
                else:
                    # A draft that left Invitation-only drops its unannounced list, so no one skips the room code or
                    # sees an invitation to a public event. Invitees were never told, so nobody is notified.
                    self.invitations.revoke_for_event(conn, event_id, LIVE_INVITATION, self._now())
            return dict(id=event_id, roomCodeTaken=code_taken, version=saved_version)
