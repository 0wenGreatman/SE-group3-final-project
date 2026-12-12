import time

from ..domain import ACTIVE, event_status, millis
from ..hosting import EVENT_CANCELLED
from ..registrations import HISTORY_RESULTS
from .invitations import LIVE_INVITATION

DEMO_ACCOUNTS = [
    dict(id="luffy", nickname="魯夫", name="蒙其 D 魯夫", email="luffy@example.com", tint="sage"),
    dict(id="zoro", nickname="索隆", name="羅羅亞 索隆", email="zoro@example.com", tint="blue"),
    dict(id="nami", nickname="娜美", name="娜美", email="nami@example.com", tint="peach"),
    dict(id="sanji", nickname="香吉士", name="香吉士", email="sanji@example.com", tint="lilac"),
]


class SnapshotWorkflows:
    def public_user(self, user, private=False, self_view=False):
        result = dict(id=user["user_id"], nickname=user["display_name"], bio=user["bio"] or "", city=user["city"] or "", tint="sage")
        if private or self_view:
            result.update(name=user["real_name"], email=user["email"], gender=user["gender"])
        if self_view:
            result.update(birthday=user["birth_date"].isoformat(), verified=bool(user["email_verified_at"]), active=user["account_status"] == "ACTIVE", role=user["platform_role"])
        return result

    def _sweep_for_read(self):
        settings = getattr(self, "settings", None)
        now_fn = getattr(self, "_now", None)
        lock = getattr(self, "_sweep_lock", None)
        if settings is None or now_fn is None or lock is None or settings.dev_tools:
            self.sweep()
            return
        sec = now_fn().replace(microsecond=0)
        mono = time.monotonic()
        if self._swept_second == sec and 0 <= mono - self._swept_mono < 0.5:
            return
        with lock:
            sec = now_fn().replace(microsecond=0)
            mono = time.monotonic()
            if self._swept_second == sec and 0 <= mono - self._swept_mono < 0.5:
                return
            settled = self.sweep()
            if settled == 0:
                self._swept_second = sec
                self._swept_mono = time.monotonic()
            else:
                self._swept_second = None

    def snapshot(self, token):
        # Passed deadlines are applied first, so nobody sees an expired request or offer as still open.
        self._sweep_for_read()
        # Consistent snapshot prevents mismatched counts/rows if a review commits mid-read.
        with self.db.engine.connect().execution_options(isolation_level="REPEATABLE READ") as conn:
            with conn.begin():
                return self._snapshot(conn, token)

    def _snapshot(self, conn, token):
        user = self.current(conn, token) if token else None
        user_id = user["user_id"] if user else ""
        managed = set()
        drafts = set()
        reg_rows = []
        room_access = set()
        inv_rows = []
        user_fav_ids = set()
        offer_cnt = 0
        note_cnt = 0
        if user:
            for row in self.snapshots.user_summary(conn, user_id):
                kind = row["kind"]
                if kind == "owned" or kind == "cohost":
                    managed.add(row["item_id"])
                elif kind == "draft":
                    drafts.add(row["item_id"])
                elif kind == "reg":
                    reg_rows.append(row)
                elif kind == "room":
                    room_access.add(row["item_id"])
                elif kind == "inv":
                    inv_rows.append(row)
                elif kind == "fav":
                    user_fav_ids.add(row["item_id"])
                elif kind == "offer_cnt":
                    offer_cnt = int(row["cnt"])
                elif kind == "note_cnt":
                    note_cnt = int(row["cnt"])
        # Drafts handed to a successor stay listed for their creator, who may only delete them (FR-019).
        handed_over = drafts - managed
        listed = managed | handed_over
        # Read-only history: registrations that closed or were rejected stay listed (FR-038).
        history = [r for r in reg_rows if r["s1"] in ACTIVE or r["s1"] == "REJECTED" or r["s2"] in HISTORY_RESULTS]
        participant_access = {r["item_id"] for r in history if r["s1"] in ACTIVE or r["s2"] == EVENT_CANCELLED}
        # Invitations grant visibility only on Invitation-only events; Private Room still needs its code.
        live_inv_events = {r["item_id"] for r in inv_rows if r["s1"] in LIVE_INVITATION}
        invited = {r["item_id"] for r in inv_rows if r["s1"] in LIVE_INVITATION and r["s2"] == "INVITATION_ONLY"}
        # FR-029: a revoked invitation removes access to the event, even where older history (say, a rejected
        # registration) would otherwise keep it open. A new live invitation grants access again through `invited`.
        revoked_access = {r["item_id"] for r in inv_rows
                          if r["s1"] == "REVOKED" and r["s2"] == "INVITATION_ONLY" and r["item_id"] not in live_inv_events}
        rooms = ({r["item_id"] for r in history} - revoked_access) | room_access | invited
        visible = self.snapshots.visible_events_enriched(conn, rooms, listed)
        room_codes = self.snapshots.active_room_codes(conn, managed) if managed else {}
        event_ids = [e["event_id"] for e in visible]
        visible_id_set = set(event_ids)
        favoritable = {e["event_id"] for e in visible if user and user["email_verified_at"]
                       and e["published_at"] and e["status"] != "TAKEN_DOWN" and (
                           e["visibility"] == "PUBLIC" or e["event_id"] in managed or e["event_id"] in participant_access
                           or e["event_id"] in (invited if e["visibility"] == "INVITATION_ONLY" else room_access))}
        favorite_ids = user_fav_ids & favoritable
        if not user:
            own_rows, hidden_rows = [], []
        elif not managed:
            if not reg_rows:
                own_rows, hidden_rows = [], []
            else:
                all_user_regs = self.snapshots.registrations_by_user(conn, user_id)
                own_rows = [r for r in all_user_regs if r["event_id"] in visible_id_set]
                has_hidden = any(r["event_id"] not in visible_id_set for r in all_user_regs)
                hidden_rows = (self.snapshots.registrations_on_hidden_events(conn, user_id, event_ids, revoked_access)
                               if has_hidden else [])
        else:
            own_rows = self.snapshots.visible_registrations(conn, event_ids, user_id, managed) if event_ids else []
            has_hidden = any(r["item_id"] not in visible_id_set for r in reg_rows)
            hidden_rows = (self.snapshots.registrations_on_hidden_events(conn, user_id, event_ids, revoked_access)
                           if has_hidden else [])
        registration_ids = [row["registration_id"] for row in own_rows]
        checked = self.snapshots.check_ins_by_registration(conn, registration_ids) if registration_ids else {}
        waitlisted_eids = {r["event_id"] for r in own_rows if r["status"] == "WAITLISTED"}
        if waitlisted_eids:
            waiting = self.snapshots.waiting_registrations(conn, waitlisted_eids)
            ranks, seen = {}, {}
            for rid, eid in waiting:
                seen[eid] = seen.get(eid, 0) + 1
                ranks[rid] = seen[eid]
        else:
            ranks = {}
        private_ids = {r["user_id"] for r in own_rows if r["event_id"] in managed}
        # The invitee's own rows stay readable after decline or revoke: the notification still points at them.
        invitation_rows = self.snapshots.visible_invitations(conn, user_id, managed) if (user and (inv_rows or managed)) else []
        invitation_ids = [row["invitation_id"] for row in invitation_rows]
        used = self.snapshots.used_invitation_ids(conn, invitation_ids) if invitation_ids else set()
        users_map = {}
        if user:
            users_map[user["user_id"]] = user
        for e in visible:
            oid = e["owner_user_id"]
            if oid not in users_map:
                users_map[oid] = {
                    "user_id": oid,
                    "display_name": e["owner_display_name"],
                    "bio": e["owner_bio"],
                    "city": e["owner_city"],
                    "real_name": e["owner_real_name"],
                    "email": e["owner_email"],
                    "gender": e["owner_gender"],
                }
        needed = ({e["owner_id"] for e in visible} | {r["user_id"] for r in own_rows}
                  | ({user_id} if user_id else set()) | {i["invitee_id"] for i in invitation_rows})
        missing_ids = needed - users_map.keys()
        if missing_ids:
            for u in self.snapshots.users_by_ids(conn, missing_ids):
                users_map[u["user_id"]] = u
        user_rows = [users_map[uid] for uid in sorted(needed) if uid in users_map]
        request_rows = self.snapshots.cancellation_requests(conn, registration_ids) if registration_ids else []
        if not user or not event_ids or (offer_cnt == 0 and not managed):
            offer_rows = []
        elif not managed:
            offer_rows = [o for o in self.snapshots.offers_for_invitee(conn, user_id) if o["event_id"] in visible_id_set]
        else:
            offer_rows = self.snapshots.visible_waitlist_offers(conn, event_ids, user_id, managed)
        notifications = self.notices.for_user(conn, user_id) if (user and note_cnt > 0) else []
        poll_extra = self.poll_note_fields(conn, notifications) if notifications else {}
        return dict(
            options=self.option_rows(conn),
            source="api", serverTime=millis(self._now()), user=self.public_user(user, self_view=True) if user else None,
            users=[self.public_user(u, private=u["user_id"] in private_ids) for u in user_rows],
            events=[dict(id=e["event_id"], ownerId=e["owner_id"],
                         canAnnounce=e["event_id"] in managed and self.announcement_open(e), canFavorite=e["event_id"] in favoritable,
                         isFavorite=e["event_id"] in favorite_ids, title=e["title"], description=e["description"] or "",
                         region=e["region"] or "", location=e["location"] or "", type=e["event_type"] or "",
                         approvalMode=e["approval_mode"] or "", visibility=e["visibility"], capacity=e["capacity"],
                         publishedAt=millis(e["published_at"]), startAt=millis(e["start_at"]), endAt=millis(e["end_at"]),
                         regStartAt=millis(e["registration_start_at"]), regEndAt=millis(e["registration_end_at"]),
                         registrationClosedEarlyAt=millis(e["registration_closed_early_at"]), status=event_status(e),
                         cancelledAt=millis(e["cancelled_at"]), cancelReason=e["cancel_reason"] or "", approvedCount=int(e["approved_count"] or 0),
                         roomCode=room_codes.get(e["event_id"], ""), createdBy=e["created_by"] if e["event_id"] in listed else None,
                         sourcePollId=e["source_poll_id"] if e["event_id"] in managed else None,
                         version=e["version"] if e["event_id"] in managed else None,
                         categories=e["cat_csv"].split(",") if e["cat_csv"] else [],
                         cohostIds=e["cohost_csv"].split(",") if e["cohost_csv"] else [],
                         art={"sea": "sea", "workshop": "camp", "hike": "hike", "books": "books", "games": "games", "talk": "talk"}.get(e["event_id"], "custom"), subtitle="") for e in visible],
            registrations=[dict(id=r["registration_id"], eventId=r["event_id"], userId=r["user_id"], status=r["status"], closedAt=millis(r["closed_at"]), closedResult=r["closed_result"],
                                appliedAt=millis(r["registered_at"]), reviewedAt=millis(r["reviewed_at"]), reason=r["reason"] or "", rank=ranks.get(r["registration_id"]),
                                checkedInAt=millis(checked[r["registration_id"]]["checked_at"]) if r["registration_id"] in checked else None,
                                checkInMethod=checked[r["registration_id"]]["method"] if r["registration_id"] in checked else None) for r in own_rows]
                          + [dict(id=r["registration_id"], eventId=r["event_id"], userId=r["user_id"], status=r["status"], closedAt=millis(r["closed_at"]),
                                  closedResult=r["closed_result"], appliedAt=millis(r["registered_at"]), reviewedAt=None, reason="", rank=None,
                                  checkedInAt=None, checkInMethod=None,
                                  **({"eventUnavailableReason": "TAKEN_DOWN"} if r["taken_down"] else {})) for r in hidden_rows],
            cancellationRequests=[dict(id=q["request_id"], registrationId=q["registration_id"], status=q["status"], reason=q["request_reason"] or "",
                                       note=q["review_note"] or "", requestedAt=millis(q["requested_at"]), deadlineAt=millis(q["deadline_at"]),
                                       resolvedAt=millis(q["resolved_at"])) for q in request_rows],
            offers=[dict(id=o["offer_id"], eventId=o["event_id"], inviteeId=o["invitee_id"], registrationId=o["registration_id"],
                         type=o["offer_type"], manual=o["issued_by"] is not None, status=o["status"], issuedAt=millis(o["issued_at"]),
                         expiresAt=millis(o["expires_at"]), resolvedAt=millis(o["resolved_at"])) for o in offer_rows],
            invitations=[dict(id=i["invitation_id"], eventId=i["event_id"], inviteeId=i["invitee_id"], status=i["status"], issuedAt=millis(i["issued_at"]),
                              usable=i["status"] == "ACCEPTED" and i["invitation_id"] not in used) for i in invitation_rows],
            notifications=[dict(id=n["notification_id"], userId=n["user_id"], eventId=n["event_id"], announcementId=n["announcement_id"], title=n["title"], body=n["body"],
                                invitationId=n["source_event_key"].removeprefix("invitation:") if n["source_event_key"].startswith("invitation:") else None,
                                offerId=n["source_event_key"].removeprefix("offer:") if n["source_event_key"].startswith("offer:") else None,
                                createdAt=millis(n["created_at"]), readAt=millis(n["read_at"]), **poll_extra.get(n["notification_id"], {})) for n in notifications],
            devTools=self.settings.dev_tools, demoAccounts=DEMO_ACCOUNTS if self.settings.dev_tools else [],
            mailpitUrl=self.settings.mailpit_url if self.settings.dev_tools else None,
        )
