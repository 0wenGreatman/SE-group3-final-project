from datetime import timedelta

from ..domain import Problem, can_review, require, room_code_error
from .credentials import uid

ROOM_NOT_FOUND = "房間碼不正確或已失效"
ROOM_TAKEN = "此房間碼已被使用，請換一組"


class RoomWorkflows:
    def claim_room_code(self, conn, user, event_id, code, strict=True):
        """Reserves the code for this event. A taken code raises 409, or returns False when not strict."""
        # Every lookup shares one per-account limit, so availability cannot be probed freely.
        require(self.rate(f"room-set:{user['user_id']}", 20, 300), "操作太頻繁，請稍後再試", 429)
        # Codes stay taken forever, including retired ones and those on unpublished drafts.
        if self.rooms.code_exists(conn, code):
            if strict:
                raise Problem(ROOM_TAKEN, 409, {"roomCode": ROOM_TAKEN})
            return False
        self.rooms.retire_event_code(conn, event_id, self._now())
        self.rooms.assign_event_code(conn, event_id, code, self._now())
        return True

    def sync_room_code(self, conn, user, event_id, existing, visibility, code, publish=True):
        """Returns True when a draft kept saving although its room code was taken (not reserved)."""
        current = self.rooms.event_code(conn, event_id) or ""
        target = code if visibility == "PRIVATE_ROOM" else ""
        if target == current:
            return False
        require(not (existing and existing["published_at"]), "活動發布後請使用換碼功能")
        require(not existing or user["user_id"] == existing["created_by"], "只有活動建立者可以設定房間碼", 403)
        if target:
            # A draft saves without the taken code; publishing still refuses it.
            return not self.claim_room_code(conn, user, event_id, target, strict=publish)
        self.rooms.retire_event_code(conn, event_id, self._now())
        return False

    def check_room_code(self, token, code, event_id=None):
        """Availability check before the publish confirmation page; reserves nothing."""
        code = code.strip()
        if message := room_code_error(code):
            raise Problem(message, 422, {"roomCode": message})
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            require(self.rate(f"room-set:{user['user_id']}", 20, 300), "操作太頻繁，請稍後再試", 429)
            row = self.rooms.by_code(conn, code)
            if row is None:
                return dict(available=True)
            if event_id and row["event_id"] == event_id and row["retired_at"] is None:
                # The draft's own reserved code stays usable for that draft.
                event = self.event_locked(conn, event_id)
                if user["user_id"] in self.host_ids(conn, event):
                    return dict(available=True)
            raise Problem(ROOM_TAKEN, 409, {"roomCode": ROOM_TAKEN})

    def verify_room(self, token, code):
        code = code.strip() if isinstance(code, str) else ""
        self.cleanup_gates()
        failed = False
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            key, blocked = self.gate(conn, "room:" + user["user_id"])
            at = self._now()
            require(not blocked or blocked <= at, "嘗試次數過多，請稍後再試", 429)
            event_id = poll_id = None
            if not room_code_error(code):
                event_id = self.rooms.event_id_by_code(conn, code)
                poll_id = self.rooms.poll_id_by_code(conn, code)
            if not event_id and not poll_id:
                self.rooms.prune_attempts(conn, key, at - timedelta(seconds=60))
                self.rooms.add_attempt(conn, key, at)
                count = self.rooms.count_attempts(conn, key)
                if count >= 5:
                    self.rooms.block_gate(conn, key, at + timedelta(seconds=300))
                failed = True
            elif not self.rooms.access_id(conn, user["user_id"], code):
                self.rooms.grant_access(conn, uid(), user["user_id"], code, at)
        # Wrong attempts commit before the rejected business response.
        require(not failed, ROOM_NOT_FOUND, 404)
        return {"eventId": event_id} if event_id else {"pollId": poll_id}

    def change_room_code(self, token, event_id, code):
        code = code.strip()
        if message := room_code_error(code):
            raise Problem(message, 422, {"roomCode": message})
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            event = self.event_locked(conn, event_id)
            require(self.has_access(conn, user, event), "找不到活動", 404)
            # A successor Owner does not inherit this right (FR-075).
            require(user["user_id"] == event["owner_id"] == event["created_by"], "只有建立活動的現任主辦可以換碼", 403)
            require(event["visibility"] == "PRIVATE_ROOM" and event["published_at"], "只有已發布的私人房間活動可以換碼")
            require(can_review(event), "簽到開啟後不能換碼")
            self.claim_room_code(conn, user, event_id, code)
