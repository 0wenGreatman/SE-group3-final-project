from time import perf_counter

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


class Laps:
    """Records the milliseconds spent since the previous lap under each stage name."""

    def __init__(self, timings):
        self.timings, self.last = timings, perf_counter()

    def __call__(self, stage):
        at = perf_counter()
        self.timings[stage] = (at - self.last) * 1000
        self.last = at


class SnapshotWorkflows:
    def public_user(self, user, private=False, self_view=False):
        result = dict(id=user["user_id"], nickname=user["display_name"], bio=user["bio"] or "", city=user["city"] or "", tint="sage")
        if private or self_view:
            result.update(name=user["real_name"], email=user["email"], gender=user["gender"])
        if self_view:
            result.update(birthday=user["birth_date"].isoformat(), verified=bool(user["email_verified_at"]), active=user["account_status"] == "ACTIVE", role=user["platform_role"])
        return result

    def snapshot(self, token, timings=None):
        """`timings`, if given, receives the milliseconds spent on each stage: pool, sweep, sql, build."""
        lap = Laps({} if timings is None else timings)
        with self.db.engine.connect() as conn:
            lap("pool")
            # Passed deadlines are applied first, so nobody sees an expired request or offer as still open.
            self.sweep(conn)
            lap("sweep")
            # Consistent snapshot prevents mismatched counts/rows if a review commits mid-read.
            conn.execution_options(isolation_level="REPEATABLE READ")
            with conn.begin():
                return self._snapshot(conn, token, lap)

    def _snapshot(self, conn, token, lap=lambda stage: None):
        user = self.current(conn, token)
        user_id = user["user_id"] if user else ""
        managed = self.snapshots.managed_event_ids(conn, user_id)
        # Drafts handed to a successor stay listed for their creator, who may only delete them (FR-019).
        handed_over = self.snapshots.drafts_created_by(conn, user_id) - managed
        listed = managed | handed_over
        # Read-only history: registrations that closed or were rejected stay listed (FR-038).
        history = self.snapshots.registration_history(conn, user_id, ACTIVE, HISTORY_RESULTS)
        participant_access = {r.event_id for r in history if r.status in ACTIVE or r.closed_result == EVENT_CANCELLED}
        room_access = self.snapshots.authorized_room_event_ids(conn, user_id)
        # Invitations grant visibility only on Invitation-only events; Private Room still needs its code.
        invited = self.snapshots.invited_event_ids(conn, user_id, LIVE_INVITATION)
        # FR-029: a revoked invitation removes access to the event, even where older history (say, a rejected
        # registration) would otherwise keep it open. A new live invitation grants access again through `invited`.
        revoked_access = self.snapshots.revoked_invitation_event_ids(conn, user_id, LIVE_INVITATION) if user else set()
        rooms = ({r.event_id for r in history} - revoked_access) | room_access | invited
        visible = self.snapshots.visible_events(conn, rooms, listed)
        room_codes = self.snapshots.active_room_codes(conn, managed)
        event_ids = [e["event_id"] for e in visible]
        favoritable = {e["event_id"] for e in visible if user and user["email_verified_at"]
                       and e["published_at"] and e["status"] != "TAKEN_DOWN" and (
                           e["visibility"] == "PUBLIC" or e["event_id"] in managed or e["event_id"] in participant_access
                           or e["event_id"] in (invited if e["visibility"] == "INVITATION_ONLY" else room_access))}
        favorite_ids = self.snapshots.favorite_event_ids(conn, user_id, favoritable) if favoritable else set()
        # Grouped once: matching every event against every link costs events x links per request.
        cohosts = {}
        for link in self.snapshots.organizer_links(conn, rooms, listed):
            cohosts.setdefault(link["event_id"], []).append(link["user_id"])
        own_rows = self.snapshots.visible_registrations(conn, event_ids, user_id, managed) if user else []
        # FR-038: registration history can outlive event access. Keep these rows out of the event-dependent lookups.
        hidden_rows = self.snapshots.registrations_on_hidden_events(conn, user_id, event_ids, revoked_access) if user else []
        registration_ids = [row["registration_id"] for row in own_rows]
        checked = self.snapshots.check_ins_by_registration(conn, registration_ids)
        waiting = self.snapshots.waiting_registrations(conn, rooms, listed)
        ranks, seen = {}, {}
        for rid, eid in waiting:
            seen[eid] = seen.get(eid, 0) + 1
            ranks[rid] = seen[eid]
        private_ids = {r["user_id"] for r in own_rows if r["event_id"] in managed}
        # The invitee's own rows stay readable after decline or revoke: the notification still points at them.
        invitation_rows = self.snapshots.visible_invitations(conn, user_id, managed) if user else []
        invitation_ids = [row["invitation_id"] for row in invitation_rows]
        used = self.snapshots.used_invitation_ids(conn, invitation_ids)
        needed = {e["owner_id"] for e in visible} | {r["user_id"] for r in own_rows} | {user_id} | {i["invitee_id"] for i in invitation_rows}
        user_rows = self.snapshots.users_by_ids(conn, needed)
        request_rows = self.snapshots.cancellation_requests(conn, registration_ids)
        offer_rows = self.snapshots.visible_waitlist_offers(conn, event_ids, user_id, managed) if user else []
        notifications = self.notices.for_user(conn, user_id) if user else []
        poll_extra = self.poll_note_fields(conn, notifications)
        options = self.option_rows(conn)
        lap("sql")
        result = dict(
            options=options,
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
                         cancelledAt=millis(e["cancelled_at"]), cancelReason=e["cancel_reason"] or "", approvedCount=e["approved_count"],
                         roomCode=room_codes.get(e["event_id"], ""), createdBy=e["created_by"] if e["event_id"] in listed else None,
                         sourcePollId=e["source_poll_id"] if e["event_id"] in managed else None,
                         version=e["version"] if e["event_id"] in managed else None,
                         # In ID order, as the separate category query used to return them.
                         categories=sorted(e["category_ids"].split(",")) if e["category_ids"] else [],
                         cohostIds=cohosts.get(e["event_id"], []),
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
        lap("build")
        return result
