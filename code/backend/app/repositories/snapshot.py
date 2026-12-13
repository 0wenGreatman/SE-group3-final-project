from sqlalchemy import and_, bindparam, func, or_, select, text


class SnapshotRepository:
    """Every event ID these lookups return is read from the event row. MySQL compares IDs without regard to case, so a
    registration, favorite or other row can hold its event's ID in another case, as the URL that created it spelled it.
    The snapshot compares event IDs in Python, which does regard case, and the browser matches them exactly."""

    def __init__(self, table):
        self.table = table

    def joined_to_event(self, table):
        """`table` joined to its event, and its columns with event_id taken from the event row."""
        events = self.table("event")
        return (table.join(events, events.c.event_id == table.c.event_id),
                [*(column for column in table.c if column.name != "event_id"), events.c.event_id])

    def public_catalog_fingerprint(self, conn):
        stmt = text("""
            SELECT
                (SELECT CONCAT(
                    COUNT(*), ':',
                    COALESCE(SUM(CRC32(CONCAT_WS('|',
                        event_id, owner_id, created_by, COALESCE(source_poll_id, '<N>'),
                        visibility, status, version, COALESCE(capacity, -1),
                        published_at, COALESCE(registration_closed_early_at, '<N>'),
                        COALESCE(cancelled_at, '<N>')
                    ))), 0), ':',
                    COALESCE(BIT_XOR(CRC32(CONCAT_WS('|', event_id, status, version, COALESCE(capacity, -1)))), 0)
                ) FROM event
                WHERE deleted_at IS NULL AND visibility = 'PUBLIC'
                  AND published_at IS NOT NULL AND status != 'TAKEN_DOWN') AS ev_fp,
                (SELECT CONCAT(
                    COUNT(*), ':',
                    COALESCE(SUM(CRC32(CONCAT_WS('|', event_id, category_id))), 0), ':',
                    COALESCE(BIT_XOR(CRC32(CONCAT_WS('|', event_id, category_id))), 0)
                ) FROM event_category) AS cat_link_fp,
                (SELECT CONCAT(
                    COUNT(*), ':',
                    COALESCE(SUM(CRC32(CONCAT_WS('|', organizer_id, event_id, user_id))), 0), ':',
                    COALESCE(BIT_XOR(CRC32(CONCAT_WS('|', organizer_id, event_id, user_id))), 0)
                ) FROM event_organizer WHERE removed_at IS NULL) AS org_fp,
                (SELECT CONCAT(
                    COUNT(*), ':',
                    COALESCE(SUM(CRC32(CONCAT_WS('|', event_id, registration_id))), 0), ':',
                    COALESCE(BIT_XOR(CRC32(CONCAT_WS('|', event_id, registration_id))), 0)
                ) FROM registration WHERE status = 'APPROVED') AS app_fp,
                (SELECT CONCAT(
                    COUNT(*), ':',
                    COALESCE(SUM(CRC32(CONCAT_WS('|',
                        u.user_id, u.display_name, COALESCE(u.bio, '<N>'),
                        COALESCE(u.city, '<N>'), u.real_name, u.email, u.gender
                    ))), 0)
                ) FROM event e
                JOIN `user` u ON u.user_id = e.owner_id
                WHERE e.deleted_at IS NULL AND e.visibility = 'PUBLIC'
                  AND e.published_at IS NOT NULL AND e.status != 'TAKEN_DOWN') AS owner_fp,
                (SELECT CONCAT(
                    COUNT(*), ':',
                    COALESCE(SUM(CRC32(CONCAT_WS('|', category_id, name, is_active))), 0)
                ) FROM category) AS opt_cat_fp,
                (SELECT CONCAT(
                    COUNT(*), ':',
                    COALESCE(SUM(CRC32(CONCAT_WS('|', reason_id, title, is_active, applies_to_event, applies_to_review))), 0)
                ) FROM report_reason) AS opt_rr_fp
        """)
        row = conn.execute(stmt).one()
        return tuple(row)

    def session_user_with_flags(self, conn, token_hash, at):
        stmt = text("""
            SELECT u.*,
                EXISTS(SELECT 1 FROM registration r WHERE r.user_id = u.user_id) AS has_reg,
                EXISTS(SELECT 1 FROM event e WHERE e.owner_id = u.user_id) AS has_owned,
                EXISTS(SELECT 1 FROM event_organizer eo WHERE eo.user_id = u.user_id AND eo.removed_at IS NULL) AS has_cohost,
                EXISTS(SELECT 1 FROM event e WHERE e.created_by = u.user_id AND e.published_at IS NULL AND e.deleted_at IS NULL) AS has_draft,
                EXISTS(SELECT 1 FROM room_access ra JOIN room_code rc ON rc.code = ra.code WHERE ra.user_id = u.user_id AND rc.retired_at IS NULL AND rc.event_id IS NOT NULL) AS has_room,
                EXISTS(SELECT 1 FROM invitation i WHERE i.invitee_id = u.user_id) AS has_inv,
                EXISTS(SELECT 1 FROM favorite f WHERE f.user_id = u.user_id) AS has_fav,
                EXISTS(SELECT 1 FROM waitlist_offer w WHERE w.invitee_id = u.user_id) AS has_offer,
                EXISTS(SELECT 1 FROM notification n WHERE n.user_id = u.user_id) AS has_note
            FROM `user` u
            JOIN api_session s ON s.user_id = u.user_id
            WHERE s.token_hash = :token_hash
              AND s.expires_at > :at
              AND u.account_status = 'ACTIVE'
            LIMIT 1
        """)
        return conn.execute(stmt, {"token_hash": token_hash, "at": at}).mappings().first()

    def owned_event_ids(self, conn, user_id):
        events = self.table("event")
        return set(conn.scalars(select(events.c.event_id).where(events.c.owner_id == user_id)).all())

    def cohost_event_ids(self, conn, user_id):
        orgs = self.table("event_organizer")
        events = self.table("event")
        joined, _ = self.joined_to_event(orgs)
        return set(conn.scalars(select(events.c.event_id).select_from(joined).where(
            orgs.c.user_id == user_id, orgs.c.removed_at.is_(None))).all())

    def user_invitations_with_visibility(self, conn, user_id):
        invitations = self.table("invitation")
        events = self.table("event")
        return conn.execute(select(events.c.event_id, invitations.c.status, events.c.visibility)
                            .join(events, events.c.event_id == invitations.c.event_id)
                            .where(invitations.c.invitee_id == user_id)).mappings().all()

    def user_favorite_ids(self, conn, user_id):
        favorites = self.table("favorite")
        events = self.table("event")
        joined, _ = self.joined_to_event(favorites)
        return set(conn.scalars(select(events.c.event_id).select_from(joined).where(favorites.c.user_id == user_id)).all())

    def managed_activity_flags(self, conn, managed_ids):
        if not managed_ids:
            return False, False
        stmt = text("""
            SELECT
                EXISTS(SELECT 1 FROM registration r WHERE r.event_id IN :mids) AS has_reg,
                EXISTS(SELECT 1 FROM waitlist_offer w WHERE w.event_id IN :mids) AS has_offer
        """).bindparams(bindparam("mids", expanding=True))
        row = conn.execute(stmt, {"mids": list(managed_ids)}).one()
        return bool(row[0]), bool(row[1])

    def registrations_for_user_or_managed(self, conn, user_id, visible_id_set, managed_visible_ids, has_own_reg, has_managed_reg, all_user_regs=None):
        if not visible_id_set:
            has_hidden = any(r["event_id"] not in visible_id_set for r in all_user_regs) if (has_own_reg and all_user_regs is not None) else has_own_reg
            return [], has_hidden
        if not (managed_visible_ids and has_managed_reg):
            if not has_own_reg:
                return [], False
            regs = self.registrations_by_user(conn, user_id) if all_user_regs is None else all_user_regs
            own_rows = [r for r in regs if r["event_id"] in visible_id_set]
            has_hidden = any(r["event_id"] not in visible_id_set for r in regs)
            return own_rows, has_hidden
        if not has_own_reg:
            regs_t = self.table("registration")
            joined, columns = self.joined_to_event(regs_t)
            own_rows = conn.execute(select(*columns).select_from(joined).where(regs_t.c.event_id.in_(managed_visible_ids))).mappings().all()
            return own_rows, False
        own_rows = self.visible_registrations(conn, visible_id_set, user_id, managed_visible_ids)
        has_hidden = any(r["event_id"] not in visible_id_set for r in all_user_regs) if all_user_regs is not None else True
        return own_rows, has_hidden

    def offers_for_user_or_managed(self, conn, user_id, visible_id_set, managed_visible_ids, has_own_offer, has_managed_offer):
        if not visible_id_set:
            return []
        if not (managed_visible_ids and has_managed_offer):
            if not has_own_offer:
                return []
            return [o for o in self.offers_for_invitee(conn, user_id) if o["event_id"] in visible_id_set]
        if not has_own_offer:
            waitlist_offers = self.table("waitlist_offer")
            joined, columns = self.joined_to_event(waitlist_offers)
            return conn.execute(select(*columns).select_from(joined).where(waitlist_offers.c.event_id.in_(managed_visible_ids))).mappings().all()
        return self.visible_waitlist_offers(conn, visible_id_set, user_id, managed_visible_ids)

    def user_summary(self, conn, user_id):
        stmt = text("""
            SELECT CAST('reg' AS CHAR(16)) AS kind, event_id AS item_id, status AS s1, closed_result AS s2, 0 AS cnt
            FROM registration WHERE user_id = :uid
            UNION ALL
            SELECT 'owned', event_id, NULL, NULL, 0
            FROM event WHERE owner_id = :uid
            UNION ALL
            SELECT 'cohost', event_id, NULL, NULL, 0
            FROM event_organizer WHERE user_id = :uid AND removed_at IS NULL
            UNION ALL
            SELECT 'draft', event_id, NULL, NULL, 0
            FROM event WHERE created_by = :uid AND published_at IS NULL AND deleted_at IS NULL
            UNION ALL
            SELECT 'room', rc.event_id, NULL, NULL, 0
            FROM room_access ra JOIN room_code rc ON rc.code = ra.code
            WHERE ra.user_id = :uid AND rc.retired_at IS NULL AND rc.event_id IS NOT NULL
            UNION ALL
            SELECT 'inv', i.event_id, i.status, e.visibility, 0
            FROM invitation i JOIN event e ON e.event_id = i.event_id
            WHERE i.invitee_id = :uid
            UNION ALL
            SELECT 'fav', event_id, NULL, NULL, 0
            FROM favorite WHERE user_id = :uid
            UNION ALL
            SELECT 'offer_cnt', NULL, NULL, NULL, COUNT(*)
            FROM waitlist_offer WHERE invitee_id = :uid
            UNION ALL
            SELECT 'note_cnt', NULL, NULL, NULL, COUNT(*)
            FROM notification WHERE user_id = :uid
        """)
        return conn.execute(stmt, {"uid": user_id}).mappings().all()

    def visible_events_enriched(self, conn, rooms, listed):
        clauses = ["(e.visibility = 'PUBLIC' AND e.published_at IS NOT NULL AND e.status != 'TAKEN_DOWN')"]
        params = {}
        expanding = []
        if rooms:
            clauses.append("(e.visibility != 'PUBLIC' AND e.published_at IS NOT NULL AND e.status != 'TAKEN_DOWN' AND e.event_id IN :rooms)")
            params["rooms"] = list(rooms)
            expanding.append(bindparam("rooms", expanding=True))
        if listed:
            clauses.append("(e.event_id IN :listed)")
            params["listed"] = list(listed)
            expanding.append(bindparam("listed", expanding=True))
        where_or = " OR ".join(clauses)
        stmt = text(f"""
            SELECT e.*,
                   u.user_id AS owner_user_id,
                   u.display_name AS owner_display_name,
                   u.bio AS owner_bio,
                   u.city AS owner_city,
                   u.real_name AS owner_real_name,
                   u.email AS owner_email,
                   u.gender AS owner_gender,
                   COALESCE(ac.approved_count, 0) AS approved_count,
                   ec.cat_csv AS cat_csv,
                   eo.cohost_csv AS cohost_csv
            FROM event e
            JOIN `user` u ON u.user_id = e.owner_id
            LEFT JOIN (
                SELECT event_id, COUNT(*) AS approved_count
                FROM registration
                WHERE status = 'APPROVED'
                GROUP BY event_id
            ) ac ON ac.event_id = e.event_id
            LEFT JOIN (
                SELECT event_id, GROUP_CONCAT(category_id ORDER BY category_id SEPARATOR ',') AS cat_csv
                FROM event_category
                GROUP BY event_id
            ) ec ON ec.event_id = e.event_id
            LEFT JOIN (
                SELECT event_id, GROUP_CONCAT(user_id ORDER BY organizer_id SEPARATOR ',') AS cohost_csv
                FROM event_organizer
                WHERE removed_at IS NULL
                GROUP BY event_id
            ) eo ON eo.event_id = e.event_id
            WHERE e.deleted_at IS NULL AND ({where_or})
        """)
        if expanding:
            stmt = stmt.bindparams(*expanding)
        return conn.execute(stmt, params).mappings().all()

    def registrations_by_user(self, conn, user_id):
        regs = self.table("registration")
        joined, columns = self.joined_to_event(regs)
        return conn.execute(select(*columns).select_from(joined).where(regs.c.user_id == user_id)).mappings().all()

    def offers_for_invitee(self, conn, user_id):
        waitlist_offers = self.table("waitlist_offer")
        joined, columns = self.joined_to_event(waitlist_offers)
        return conn.execute(select(*columns).select_from(joined).where(waitlist_offers.c.invitee_id == user_id)).mappings().all()

    def waiting_registrations_for_events(self, conn, event_ids):
        regs, events = self.table("registration"), self.table("event")
        joined, _ = self.joined_to_event(regs)
        return conn.execute(select(regs.c.registration_id, events.c.event_id).select_from(joined).where(
            regs.c.event_id.in_(event_ids), regs.c.status == "WAITLISTED").order_by(regs.c.registered_at, regs.c.registration_id)).all()

    def managed_event_ids(self, conn, user_id):
        events = self.table("event")
        orgs = self.table("event_organizer")
        managed = set(conn.scalars(select(events.c.event_id).where(events.c.owner_id == user_id)).all())
        joined, _ = self.joined_to_event(orgs)
        managed.update(conn.scalars(select(events.c.event_id).select_from(joined).where(
            orgs.c.user_id == user_id, orgs.c.removed_at.is_(None))).all())
        return managed

    def drafts_created_by(self, conn, user_id):
        events = self.table("event")
        return set(conn.scalars(select(events.c.event_id).where(events.c.created_by == user_id, events.c.published_at.is_(None),
                                                                        events.c.deleted_at.is_(None))).all())

    def registration_history(self, conn, user_id, active_statuses, history_results):
        regs = self.table("registration")
        events = self.table("event")
        joined, _ = self.joined_to_event(regs)
        return conn.execute(select(events.c.event_id, regs.c.status, regs.c.closed_result).select_from(joined).where(
            regs.c.user_id == user_id, or_(regs.c.status.in_(active_statuses), regs.c.status == "REJECTED",
                                          regs.c.closed_result.in_(history_results)))).all()

    def revoked_invitation_event_ids(self, conn, user_id, live_statuses):
        """Invitation-only events whose invitation to this member was revoked and not replaced by a live one: access is gone
        (FR-029). Only Invitation-only events count: a draft that was published as a Private Room revokes its draft list,
        and there access follows the room code and the registration instead (FR-075)."""
        invitations = self.table("invitation")
        events = self.table("event")
        live = select(invitations.c.event_id).where(invitations.c.invitee_id == user_id, invitations.c.status.in_(live_statuses))
        return set(conn.scalars(select(events.c.event_id).join(invitations, events.c.event_id == invitations.c.event_id).where(
            invitations.c.invitee_id == user_id, invitations.c.status == "REVOKED", events.c.visibility == "INVITATION_ONLY",
            invitations.c.event_id.not_in(live))))

    def registrations_on_hidden_events(self, conn, user_id, visible_ids, revoked_ids):
        """Own history for revoked invitations and approved registrations on taken-down events."""
        regs = self.table("registration")
        events = self.table("event")
        taken_down = events.c.status == "TAKEN_DOWN"
        joined, _ = self.joined_to_event(regs)
        rows = conn.execute(select(regs.c.registration_id, events.c.event_id, regs.c.user_id, regs.c.status, regs.c.registered_at,
                                   regs.c.closed_at, regs.c.closed_result, taken_down.label("taken_down"))
                            .select_from(joined).where(
            regs.c.user_id == user_id, events.c.deleted_at.is_(None),
            or_(and_(taken_down, regs.c.status == "APPROVED"), and_(~taken_down, regs.c.event_id.in_(revoked_ids))),
        ).order_by(regs.c.registered_at, regs.c.registration_id)).mappings()
        # Visible events are left out here, not in SQL: a NOT IN over every visible event is slow for MySQL to plan.
        visible = set(visible_ids)
        return [row for row in rows if row["event_id"] not in visible]

    def authorized_room_event_ids(self, conn, user_id):
        codes = self.table("room_code")
        access = self.table("room_access")
        joined, _ = self.joined_to_event(codes)
        return set(conn.scalars(select(self.table("event").c.event_id).select_from(
            joined.join(access, access.c.code == codes.c.code)).where(access.c.user_id == user_id, codes.c.retired_at.is_(None))))

    def invited_event_ids(self, conn, user_id, live_statuses):
        invitations = self.table("invitation")
        events = self.table("event")
        return set(conn.scalars(select(events.c.event_id).join(invitations, events.c.event_id == invitations.c.event_id).where(
            invitations.c.invitee_id == user_id, invitations.c.status.in_(live_statuses), events.c.visibility == "INVITATION_ONLY")))

    def visible(self, rooms, listed):
        """The events a member can see: published public ones, rooms they may enter, and the events listed for them."""
        events = self.table("event")
        return and_(events.c.deleted_at.is_(None), or_(
            and_(events.c.visibility == "PUBLIC", events.c.published_at.is_not(None), events.c.status != "TAKEN_DOWN"),
            and_(events.c.visibility != "PUBLIC", events.c.published_at.is_not(None), events.c.status != "TAKEN_DOWN", events.c.event_id.in_(rooms)),
            events.c.event_id.in_(listed)))

    def visible_events(self, conn, rooms, listed):
        """Visible events, each with its approved count and its category IDs joined by commas."""
        events, regs, cats = self.table("event"), self.table("registration"), self.table("event_category")
        # Both ride along with each event: as separate queries they cost a round trip each and a row per event
        # or per category on every read of the state.
        approved = select(func.count()).where(regs.c.event_id == events.c.event_id, regs.c.status == "APPROVED")
        categories = select(func.group_concat(cats.c.category_id)).where(cats.c.event_id == events.c.event_id)
        return conn.execute(select(events, approved.correlate(events).scalar_subquery().label("approved_count"),
                                   categories.correlate(events).scalar_subquery().label("category_ids"))
                            .where(self.visible(rooms, listed))).mappings().all()

    def active_room_codes(self, conn, managed):
        codes = self.table("room_code")
        joined, _ = self.joined_to_event(codes)
        return dict(conn.execute(select(self.table("event").c.event_id, codes.c.code).select_from(joined).where(
            codes.c.event_id.in_(managed), codes.c.retired_at.is_(None))).all())

    def favorite_event_ids(self, conn, user_id, favoritable):
        favorites = self.table("favorite")
        joined, _ = self.joined_to_event(favorites)
        # A member has few favorites; matching them against every favoritable event in SQL is slower to plan.
        return set(conn.scalars(select(self.table("event").c.event_id).select_from(joined).where(
            favorites.c.user_id == user_id))) & set(favoritable)

    def organizer_links(self, conn, rooms, listed):
        """Co-hosts of the events visible with these rooms and listed events (see `visible`)."""
        orgs = self.table("event_organizer")
        joined, columns = self.joined_to_event(orgs)
        # Joined on the visibility rule: a long list of event IDs costs MySQL more to plan than to run.
        return conn.execute(select(*columns).select_from(joined).where(
            self.visible(rooms, listed), orgs.c.removed_at.is_(None))).mappings().all()

    def visible_registrations(self, conn, event_ids, user_id, managed):
        """Every row on visible events this member manages, and their own rows on the other visible events."""
        regs = self.table("registration")
        joined, columns = self.joined_to_event(regs)
        # Two indexed lookups: one OR over the long list of visible events costs MySQL more to plan than to run.
        visible = set(event_ids)
        hosted = visible & set(managed)
        rows = conn.execute(select(*columns).select_from(joined).where(regs.c.event_id.in_(hosted))).mappings().all() if hosted else []
        own = [r for r in conn.execute(select(*columns).select_from(joined).where(regs.c.user_id == user_id)).mappings()
               if r["event_id"] in visible and r["event_id"] not in hosted]
        return [*rows, *own]

    def check_ins_by_registration(self, conn, registration_ids):
        check_ins = self.table("check_in")
        return {c["registration_id"]: c for c in conn.execute(select(check_ins).where(
            check_ins.c.registration_id.in_(registration_ids))).mappings().all()}

    def waiting_registrations(self, conn, rooms, listed):
        """Waitlisted registrations on the events visible with these rooms and listed events, in queue order."""
        regs, events = self.table("registration"), self.table("event")
        joined, _ = self.joined_to_event(regs)
        # Joined on the visibility rule, as in organizer_links.
        return conn.execute(select(regs.c.registration_id, events.c.event_id).select_from(joined).where(
            self.visible(rooms, listed), regs.c.status == "WAITLISTED").order_by(regs.c.registered_at, regs.c.registration_id)).all()

    def visible_invitations(self, conn, user_id, managed):
        invitations = self.table("invitation")
        events = self.table("event")
        joined, columns = self.joined_to_event(invitations)
        return conn.execute(select(*columns).select_from(joined).where(or_(
            invitations.c.event_id.in_(managed), and_(invitations.c.invitee_id == user_id, events.c.published_at.is_not(None),
                                                       events.c.visibility == "INVITATION_ONLY"))).order_by(
            invitations.c.issued_at, invitations.c.invitation_id)).mappings().all()

    def used_invitation_ids(self, conn, invitation_ids):
        regs = self.table("registration")
        return set(conn.scalars(select(regs.c.invitation_id).where(regs.c.invitation_id.in_(invitation_ids))).all())

    def users_by_ids(self, conn, needed):
        users = self.table("user")
        return conn.execute(select(users).where(users.c.user_id.in_(needed))).mappings().all()

    def cancellation_requests(self, conn, registration_ids):
        cancel_requests = self.table("cancellation_request")
        return conn.execute(select(cancel_requests).where(cancel_requests.c.registration_id.in_(
            registration_ids))).mappings().all()

    def visible_waitlist_offers(self, conn, event_ids, user_id, managed):
        """Every offer on visible events this member manages, and their own offers on the other visible events."""
        waitlist_offers = self.table("waitlist_offer")
        joined, columns = self.joined_to_event(waitlist_offers)
        # Split for the same reason as visible_registrations.
        visible = set(event_ids)
        hosted = visible & set(managed)
        rows = conn.execute(select(*columns).select_from(joined).where(
            waitlist_offers.c.event_id.in_(hosted))).mappings().all() if hosted else []
        own = [o for o in conn.execute(select(*columns).select_from(joined).where(waitlist_offers.c.invitee_id == user_id)).mappings()
               if o["event_id"] in visible and o["event_id"] not in hosted]
        return [*rows, *own]
