from ..domain import Problem, can_review, clean, event_status, millis, require, share_values, text_error
from ..governance import retry_deadlock
from .credentials import uid


class ParticipationWorkflows:
    def existing_check_in(self, conn, event_id, user_id):
        # Across every registration: a later re-application cannot check in twice (BR-031).
        return self.participation.existing_check_in(conn, event_id, user_id)

    def require_check_in_open(self, event):
        status = event_status(event)
        require(status not in ("SCHEDULED", "OPEN", "CLOSED"), "簽到尚未開放")
        require(status != "ENDED", "活動已結束，簽到已關閉")
        require(status in ("CHECKIN_OPEN", "ONGOING"), "活動目前無法簽到")

    def check_in_self(self, token, event_id):
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            event = self.event_locked(conn, event_id)
            require(self.has_access(conn, user, event), "找不到活動", 404)
            checked_at = self.existing_check_in(conn, event_id, user["user_id"])
            if checked_at:
                return dict(status="ALREADY", checkedAt=millis(checked_at))
            self.require_check_in_open(event)
            registration_id = self.participation.approved_registration_id(conn, event_id, user["user_id"])
            require(registration_id, "你沒有這場活動的已核准報名，無法簽到", 403)
            at = self._now()
            self.participation.create_check_in(conn, uid(), registration_id, user["user_id"], "SELF", at)
            return dict(status="CHECKED_IN", checkedAt=millis(at))

    def check_in_manual(self, token, registration_id):
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            event_id = self.participation.registration_event_id(conn, registration_id)
            require(event_id, "找不到報名紀錄", 404)
            event = self.event_locked(conn, event_id)
            require(self.has_access(conn, user, event), "找不到報名紀錄", 404)
            require(user["user_id"] in self.host_ids(conn, event), "你沒有此活動的管理權限", 403)
            self.require_check_in_open(event)
            row = self.participation.lock_registration(conn, registration_id)
            require(row["status"] == "APPROVED", "只有已核准的參與者可以簽到")
            require(not self.existing_check_in(conn, event_id, row["user_id"]), "這位參與者已完成簽到", 409)
            at = self._now()
            self.participation.create_check_in(conn, uid(), registration_id, user["user_id"], "MANUAL", at)
            self.participation.record_manual_check_in(conn, uid(), user["user_id"], registration_id, at)
            return millis(at)

    def share_ready_registration(self, conn, event_id, user_id):
        # FR-055: an approved registration that was checked in.
        return self.participation.approved_check_in_id(conn, event_id, user_id)

    def create_share(self, token, event_id, values):
        data = share_values(values)
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            event = self.event_locked(conn, event_id)
            require(self.has_access(conn, user, event), "找不到活動", 404)
            require(event_status(event) == "ENDED", "活動結束後才能發表評價")
            checkin_id = self.share_ready_registration(conn, event_id, user["user_id"])
            require(checkin_id, "只有已核准並完成簽到的參與者可以發表評價", 403)
            mine = self.participation.share_delete_sources(conn, event_id, user["user_id"])
            # Self-deleted posts may be re-posted; an Admin deletion blocks it (FR-056).
            require("ADMIN" not in mine, "你在這場活動的評價已被管理員刪除，不能再發表", 403)
            require("NONE" not in mine, "你已經發表過這場活動的評價，可以直接修改", 409)
            review_id = uid()
            self.participation.create_share(conn, review_id, event_id, user["user_id"], checkin_id, data, self._now())
            return review_id

    def own_share(self, conn, user, review_id):
        row = self.participation.share(conn, review_id)
        require(row, "找不到這篇評價", 404)
        require(row["author_id"] == user["user_id"], "只能修改或刪除自己的評價", 403)
        event = self.event_locked(conn, row["event_id"])
        require(event["status"] != "TAKEN_DOWN", "活動已下架，評價無法修改")
        row = self.participation.lock_share(conn, review_id)
        require(row["delete_source"] == "NONE", "這篇評價已刪除", 409)
        return row

    def update_share(self, token, review_id, values):
        data = share_values(values)
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            self.own_share(conn, user, review_id)
            self.participation.update_share(conn, review_id, **data, updated_at=self._now())

    def delete_share(self, token, review_id):
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            self.own_share(conn, user, review_id)
            self.participation.update_share(conn, review_id, delete_source="SELF",
                                            deleted_by=user["user_id"], deleted_at=self._now())

    def board(self, token):
        with self.db.engine.connect() as conn:
            user = self.current(conn, token)
            user_id = user["user_id"] if user else ""
            rows = self.participation.board_posts(conn)
            shares = []
            for r in rows:
                public = r["visibility"] == "PUBLIC"
                # FR-058: restricted events show only title, host, post and rating.
                # The event description stays on the event page; only public events link there.
                event = dict(id=r["event_id"] if public else None, title=r["title"], hostNickname=r["host_nickname"], hostId=r["owner_id"],
                             visibility=r["visibility"], region=r["region"] if public else None)
                shares.append(dict(id=r["review_id"], event=event, authorNickname=r["author_nickname"], rating=r["rating"], text=r["text"],
                                   createdAt=millis(r["created_at"]), updatedAt=millis(r["updated_at"]), mine=r["author_id"] == user_id))
            eligible = []
            if user and user["email_verified_at"]:
                candidates = self.participation.checked_in_events_without_share(conn, user_id)
                eligible = [dict(eventId=e["event_id"], title=e["title"]) for e in candidates if event_status(e) == "ENDED"]
            return dict(shares=shares, eligible=sorted(eligible, key=lambda e: e["title"]))

    def seat_status(self, conn, event):
        # Invitation-only events have no capacity and no waitlist (FR-042).
        if event["capacity"] is None or self.approved_count(conn, event["event_id"]) + self.reserved_count(conn, event["event_id"]) < event["capacity"]:
            return "APPROVED"
        return "WAITLISTED"

    def approved_count(self, conn, event_id):
        return self.participation.approved_count(conn, event_id)

    def reserved_count(self, conn, event_id, *, at=None):
        return self.participation.reserved_count(conn, event_id, at or self._now())

    @retry_deadlock
    def apply(self, token, event_id):
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            self.hold_owner_account(conn, event_id)
            event = self.event_locked(conn, event_id)
            # Settle passed deadlines first: an offer that just expired must go to the next waitlisted
            # registration, not to a newcomer who arrives before the background sweep (BR-020 to BR-022).
            self.settle_event(conn, event)
            require(self.has_access(conn, user, event), "找不到活動", 404)
            require(event_status(event) == "OPEN", "目前不在報名期間")
            require(user["user_id"] not in self.host_ids(conn, event), "主辦團隊不能報名自己管理的活動", 403)
            require(not self.participation.active_registration_id(conn, event_id, user["user_id"]),
                    "你已經報名此活動", 409)
            invitation_id = None
            if event["visibility"] == "INVITATION_ONLY":
                # Each application uses up one accepted invitation (BR-008).
                invitation_id = self.invitations.unused_accepted_id(conn, event_id, user["user_id"])
                require(invitation_id, "請先取得並同意有效的活動邀請", 403)
            status = "PENDING" if event["approval_mode"] == "MANUAL" else self.seat_status(conn, event)
            registration_id = uid()
            self.participation.create_registration(conn, registration_id, event_id, user["user_id"],
                                                   invitation_id, status, self._now())
            title = {"PENDING": "已送出報名", "APPROVED": "報名已核准", "WAITLISTED": "已加入候補"}[status]
            self.notify(conn, user["user_id"], event_id, title, f"{event['title']}：{title}。", registration_id)
            self.notify(conn, event["owner_id"], event_id, "收到新的報名", f"{user['display_name']} 已報名「{event['title']}」。", registration_id)
            return dict(id=registration_id, status=status)

    @retry_deadlock
    def review(self, token, registration_id, decision, reason):
        require(decision in ("APPROVED", "REJECTED"), "不支援的審核結果", 422)
        if decision == "REJECTED" and (message := text_error(reason, 1, 500, True)):
            raise Problem(message, 422, {"reason": message})
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            event_id = self.participation.registration_event_id(conn, registration_id)
            require(event_id, "找不到報名紀錄", 404)
            event = self.event_locked(conn, event_id)
            self.settle_event(conn, event)  # Same as apply(): expired offers pass to the waitlist before this review takes a seat.
            require(self.has_access(conn, user, event), "找不到報名紀錄", 404)
            require(user["user_id"] in self.host_ids(conn, event), "你沒有此活動的管理權限", 403)
            require(can_review(event), "簽到已開啟或活動無法審核")
            row = self.participation.lock_registration(conn, registration_id)
            require(row["status"] == "PENDING", "這筆申請已經處理", 409)
            status = decision if decision == "REJECTED" else self.seat_status(conn, event)
            reason = clean(reason) if status == "REJECTED" else ""
            self.participation.record_review(conn, registration_id, status, reason, user["user_id"], self._now())
            title = {"APPROVED": "報名已核准", "REJECTED": "報名未通過", "WAITLISTED": "審核通過，已加入候補"}[status]
            self.notify(conn, row["user_id"], event_id, title, f"{event['title']}：{reason or title}。", f"review:{registration_id}")
            return status
