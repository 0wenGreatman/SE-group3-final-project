import time
from time import perf_counter

from ..domain import ACTIVE, event_status, millis
from ..hosting import EVENT_CANCELLED
from ..registrations import HISTORY_RESULTS
from .credentials import digest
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

    def snapshot(self, token, timings=None):
        """`timings`, if given, receives the milliseconds spent on each stage: pool, sweep, sql, build."""
        snap_engine = getattr(self.db, "snapshot_engine", None)
        if snap_engine is not None:
            sweep_start = perf_counter()
            self._sweep_for_read()
            sweep_ms = (perf_counter() - sweep_start) * 1000
            pool_start = perf_counter()
            with snap_engine.connect() as conn:
                if timings is not None:
                    timings["pool"] = (perf_counter() - pool_start) * 1000
                    timings["sweep"] = sweep_ms
                lap = Laps({} if timings is None else timings)
                with conn.begin():
                    return self._snapshot(conn, token, lap)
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

    def _build_public_event_dict(self, e, at, can_favorite):
        return dict(
            id=e["event_id"], ownerId=e["owner_id"],
            canAnnounce=False, canFavorite=can_favorite, isFavorite=False,
            title=e["title"], description=e["description"] or "",
            region=e["region"] or "", location=e["location"] or "", type=e["event_type"] or "",
            approvalMode=e["approval_mode"] or "", visibility=e["visibility"], capacity=e["capacity"],
            publishedAt=millis(e["published_at"]), startAt=millis(e["start_at"]), endAt=millis(e["end_at"]),
            regStartAt=millis(e["registration_start_at"]), regEndAt=millis(e["registration_end_at"]),
            registrationClosedEarlyAt=millis(e["registration_closed_early_at"]), status=event_status(e, at=at),
            cancelledAt=millis(e["cancelled_at"]), cancelReason=e["cancel_reason"] or "",
            approvedCount=int(e["approved_count"] or 0),
            roomCode="", createdBy=None, sourcePollId=None, version=None,
            categories=e["cat_csv"].split(",") if e["cat_csv"] else [],
            cohostIds=e["cohost_csv"].split(",") if e["cohost_csv"] else [],
            art={"sea": "sea", "workshop": "camp", "hike": "hike", "books": "books", "games": "games", "talk": "talk"}.get(e["event_id"], "custom"),
            subtitle="",
        )

    def _get_public_catalog(self, conn):
        lock = getattr(self, "_catalog_lock", None)
        if lock is None:
            return None
        settings = getattr(self, "settings", None)
        coalesce_prod = settings is not None and not settings.dev_tools and settings.environment == "production"
        sec = self._now().replace(microsecond=0)
        mono = time.monotonic()
        cache = self._catalog_cache
        if cache is not None and coalesce_prod and cache["sec"] == sec and 0 <= mono - cache["checked_mono"] < 0.25:
            return cache
        fp = self.snapshots.public_catalog_fingerprint(conn)
        cache = self._catalog_cache
        if cache is not None and cache["fp"] == fp and cache["sec"] == sec:
            if coalesce_prod and time.monotonic() - cache["checked_mono"] >= 0.25:
                cache["checked_mono"] = time.monotonic()
            return cache
        with lock:
            cache = self._catalog_cache
            sec = self._now().replace(microsecond=0)
            if cache is not None and coalesce_prod and cache["sec"] == sec and 0 <= time.monotonic() - cache["checked_mono"] < 0.25:
                return cache
            if cache is not None and cache["fp"] == fp and cache["sec"] == sec:
                cache["checked_mono"] = time.monotonic()
                return cache
            if cache is not None and cache["fp"] == fp:
                raw_rows = cache["raw_rows"]
                options = cache["options"]
                owner_users_map = cache["owner_users_map"]
                owner_public_users = cache["owner_public_users"]
                raw_by_id = cache["raw_by_id"]
                event_ids = cache["event_ids"]
                public_id_set = cache["public_id_set"]
                index_by_id = cache["index_by_id"]
            else:
                raw_rows = [dict(r) for r in self.snapshots.visible_events_enriched(conn, set(), set())]
                options = self.option_rows(conn)
                raw_by_id = {e["event_id"]: e for e in raw_rows}
                event_ids = [e["event_id"] for e in raw_rows]
                public_id_set = set(event_ids)
                index_by_id = {eid: idx for idx, eid in enumerate(event_ids)}
                owner_users_map = {}
                for e in raw_rows:
                    oid = e["owner_user_id"]
                    if oid not in owner_users_map:
                        owner_users_map[oid] = {
                            "user_id": oid,
                            "display_name": e["owner_display_name"],
                            "bio": e["owner_bio"],
                            "city": e["owner_city"],
                            "real_name": e["owner_real_name"],
                            "email": e["owner_email"],
                            "gender": e["owner_gender"],
                        }
                owner_public_users = {oid: self.public_user(u, private=False) for oid, u in owner_users_map.items()}
            events_verified = [self._build_public_event_dict(e, sec, True) for e in raw_rows]
            events_guest = [self._build_public_event_dict(e, sec, False) for e in raw_rows]
            updated = {
                "fp": fp,
                "sec": sec,
                "checked_mono": time.monotonic(),
                "raw_rows": raw_rows,
                "raw_by_id": raw_by_id,
                "event_ids": event_ids,
                "public_id_set": public_id_set,
                "index_by_id": index_by_id,
                "owner_users_map": owner_users_map,
                "owner_public_users": owner_public_users,
                "options": options,
                "events_verified": events_verified,
                "events_guest": events_guest,
            }
            self._catalog_cache = updated
            return updated

    def _snapshot(self, conn, token, lap=lambda stage: None):
        user = self.snapshots.session_user_with_flags(conn, digest(token), self._now()) if token else None
        user_id = user["user_id"] if user else ""
        managed = set()
        drafts = set()
        all_user_regs = []
        room_access = set()
        inv_summary = []
        user_fav_ids = set()
        has_reg = bool(user and user["has_reg"])
        has_inv = bool(user and user["has_inv"])
        has_offer = bool(user and user["has_offer"])
        has_note = bool(user and user["has_note"])
        if user:
            if user["has_owned"]:
                managed |= self.snapshots.owned_event_ids(conn, user_id)
            if user["has_cohost"]:
                managed |= self.snapshots.cohost_event_ids(conn, user_id)
            if user["has_draft"]:
                drafts = self.snapshots.drafts_created_by(conn, user_id)
            if has_reg:
                all_user_regs = self.snapshots.registrations_by_user(conn, user_id)
            if user["has_room"]:
                room_access = self.snapshots.authorized_room_event_ids(conn, user_id)
            if has_inv:
                inv_summary = self.snapshots.user_invitations_with_visibility(conn, user_id)
            if user["has_fav"]:
                user_fav_ids = self.snapshots.user_favorite_ids(conn, user_id)
        # Drafts handed to a successor stay listed for their creator, who may only delete them (FR-019).
        handed_over = drafts - managed
        listed = managed | handed_over
        # Read-only history: registrations that closed or were rejected stay listed (FR-038).
        history = [r for r in all_user_regs if r["status"] in ACTIVE or r["status"] == "REJECTED" or r["closed_result"] in HISTORY_RESULTS]
        participant_access = {r["event_id"] for r in history if r["status"] in ACTIVE or r["closed_result"] == EVENT_CANCELLED}
        # Invitations grant visibility only on Invitation-only events; Private Room still needs its code.
        live_inv_events = {r["event_id"] for r in inv_summary if r["status"] in LIVE_INVITATION}
        invited = {r["event_id"] for r in inv_summary if r["status"] in LIVE_INVITATION and r["visibility"] == "INVITATION_ONLY"}
        # FR-029: a revoked invitation removes access to the event, even where older history (say, a rejected
        # registration) would otherwise keep it open. A new live invitation grants access again through `invited`.
        revoked_access = {r["event_id"] for r in inv_summary
                          if r["status"] == "REVOKED" and r["visibility"] == "INVITATION_ONLY" and r["event_id"] not in live_inv_events}
        rooms = ({r["event_id"] for r in history} - revoked_access) | room_access | invited

        catalog = self._get_public_catalog(conn)
        fast_path = catalog is not None and rooms <= catalog["public_id_set"] and listed <= catalog["public_id_set"]
        is_verified = bool(user and user["email_verified_at"])
        if fast_path:
            event_ids = catalog["event_ids"]
            visible_id_set = catalog["public_id_set"]
            favoritable = visible_id_set if is_verified else set()
            favorite_ids = user_fav_ids & favoritable
            room_codes = self.snapshots.active_room_codes(conn, managed) if managed else {}
            base_events = catalog["events_verified"] if is_verified else catalog["events_guest"]
            override_ids = (listed | favorite_ids) & visible_id_set
            if not override_ids:
                events_payload = base_events
            else:
                events_payload = list(base_events)
                raw_by_id = catalog["raw_by_id"]
                index_by_id = catalog["index_by_id"]
                for eid in override_ids:
                    idx = index_by_id[eid]
                    e = raw_by_id[eid]
                    item = dict(base_events[idx])
                    item["canAnnounce"] = eid in managed and self.announcement_open(e)
                    item["isFavorite"] = eid in favorite_ids
                    item["roomCode"] = room_codes.get(eid, "")
                    item["createdBy"] = e["created_by"] if eid in listed else None
                    item["sourcePollId"] = e["source_poll_id"] if eid in managed else None
                    item["version"] = e["version"] if eid in managed else None
                    events_payload[idx] = item
            owner_ids = set(catalog["owner_users_map"].keys())
            users_map = dict(catalog["owner_users_map"])
            owner_public_users = catalog["owner_public_users"]
            options_payload = catalog["options"]
        else:
            visible = self.snapshots.visible_events_enriched(conn, rooms, listed)
            room_codes = self.snapshots.active_room_codes(conn, managed) if managed else {}
            event_ids = [e["event_id"] for e in visible]
            visible_id_set = set(event_ids)
            favoritable = {e["event_id"] for e in visible if is_verified
                           and e["published_at"] and e["status"] != "TAKEN_DOWN" and (
                               e["visibility"] == "PUBLIC" or e["event_id"] in managed or e["event_id"] in participant_access
                               or e["event_id"] in (invited if e["visibility"] == "INVITATION_ONLY" else room_access))}
            favorite_ids = user_fav_ids & favoritable
            at_now = self._now()
            events_payload = [dict(
                id=e["event_id"], ownerId=e["owner_id"],
                canAnnounce=e["event_id"] in managed and self.announcement_open(e), canFavorite=e["event_id"] in favoritable,
                isFavorite=e["event_id"] in favorite_ids, title=e["title"], description=e["description"] or "",
                region=e["region"] or "", location=e["location"] or "", type=e["event_type"] or "",
                approvalMode=e["approval_mode"] or "", visibility=e["visibility"], capacity=e["capacity"],
                publishedAt=millis(e["published_at"]), startAt=millis(e["start_at"]), endAt=millis(e["end_at"]),
                regStartAt=millis(e["registration_start_at"]), regEndAt=millis(e["registration_end_at"]),
                registrationClosedEarlyAt=millis(e["registration_closed_early_at"]), status=event_status(e, at=at_now),
                cancelledAt=millis(e["cancelled_at"]), cancelReason=e["cancel_reason"] or "", approvedCount=int(e["approved_count"] or 0),
                roomCode=room_codes.get(e["event_id"], ""), createdBy=e["created_by"] if e["event_id"] in listed else None,
                sourcePollId=e["source_poll_id"] if e["event_id"] in managed else None,
                version=e["version"] if e["event_id"] in managed else None,
                categories=e["cat_csv"].split(",") if e["cat_csv"] else [],
                cohostIds=e["cohost_csv"].split(",") if e["cohost_csv"] else [],
                art={"sea": "sea", "workshop": "camp", "hike": "hike", "books": "books", "games": "games", "talk": "talk"}.get(e["event_id"], "custom"),
                subtitle="",
            ) for e in visible]
            users_map = {}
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
            owner_ids = set(users_map.keys())
            owner_public_users = {}
            options_payload = catalog["options"] if catalog is not None else self.option_rows(conn)

        managed_visible_ids = managed & visible_id_set
        has_managed_reg, has_managed_offer = self.snapshots.managed_activity_flags(conn, managed_visible_ids) if (user and managed_visible_ids) else (False, False)
        if not user:
            own_rows, hidden_rows = [], []
        else:
            own_rows, has_hidden = self.snapshots.registrations_for_user_or_managed(
                conn, user_id, visible_id_set, managed_visible_ids, has_reg, has_managed_reg, all_user_regs=all_user_regs
            )
            hidden_rows = (self.snapshots.registrations_on_hidden_events(conn, user_id, event_ids, revoked_access)
                           if has_hidden else [])
        registration_ids = [row["registration_id"] for row in own_rows]
        checked = self.snapshots.check_ins_by_registration(conn, registration_ids) if registration_ids else {}
        waitlisted_eids = {r["event_id"] for r in own_rows if r["status"] == "WAITLISTED"}
        if waitlisted_eids:
            waiting = self.snapshots.waiting_registrations_for_events(conn, waitlisted_eids)
            ranks, seen = {}, {}
            for rid, eid in waiting:
                seen[eid] = seen.get(eid, 0) + 1
                ranks[rid] = seen[eid]
        else:
            ranks = {}
        private_ids = {r["user_id"] for r in own_rows if r["event_id"] in managed}
        # The invitee's own rows stay readable after decline or revoke: the notification still points at them.
        invitation_rows = self.snapshots.visible_invitations(conn, user_id, managed) if (user and (has_inv or managed)) else []
        invitation_ids = [row["invitation_id"] for row in invitation_rows]
        used = self.snapshots.used_invitation_ids(conn, invitation_ids) if invitation_ids else set()
        if user:
            users_map[user["user_id"]] = user
        needed = (owner_ids | {r["user_id"] for r in own_rows}
                  | ({user_id} if user_id else set()) | {i["invitee_id"] for i in invitation_rows})
        missing_ids = needed - users_map.keys()
        if missing_ids:
            for u in self.snapshots.users_by_ids(conn, missing_ids):
                users_map[u["user_id"]] = u
        request_rows = self.snapshots.cancellation_requests(conn, registration_ids) if registration_ids else []
        if not user or not event_ids:
            offer_rows = []
        else:
            offer_rows = self.snapshots.offers_for_user_or_managed(
                conn, user_id, visible_id_set, managed_visible_ids, has_offer, has_managed_offer
            )
        notifications = self.notices.for_user(conn, user_id) if has_note else []
        poll_extra = self.poll_note_fields(conn, notifications) if notifications else {}
        lap("sql")
        users_payload = [
            owner_public_users[uid] if (uid not in private_ids and uid in owner_public_users)
            else self.public_user(users_map[uid], private=uid in private_ids)
            for uid in sorted(needed) if uid in users_map
        ]
        result = dict(
            options=options_payload,
            source="api", serverTime=millis(self._now()), user=self.public_user(user, self_view=True) if user else None,
            users=users_payload,
            events=events_payload,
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
