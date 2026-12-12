from sqlalchemy import and_, bindparam, func, or_, select, text


class SnapshotRepository:
    def __init__(self, table):
        self.table = table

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
        return set(conn.scalars(select(orgs.c.event_id).where(orgs.c.user_id == user_id, orgs.c.removed_at.is_(None))).all())

    def user_invitations_with_visibility(self, conn, user_id):
        invitations = self.table("invitation")
        events = self.table("event")
        return conn.execute(select(invitations.c.event_id, invitations.c.status, events.c.visibility)
                            .join(events, events.c.event_id == invitations.c.event_id)
                            .where(invitations.c.invitee_id == user_id)).mappings().all()

    def user_favorite_ids(self, conn, user_id):
        favorites = self.table("favorite")
        return set(conn.scalars(select(favorites.c.event_id).where(favorites.c.user_id == user_id)).all())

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
            own_rows = conn.execute(select(regs_t).where(regs_t.c.event_id.in_(managed_visible_ids))).mappings().all()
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
            return conn.execute(select(waitlist_offers).where(waitlist_offers.c.event_id.in_(managed_visible_ids))).mappings().all()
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
        return conn.execute(select(regs).where(regs.c.user_id == user_id)).mappings().all()

    def offers_for_invitee(self, conn, user_id):
        waitlist_offers = self.table("waitlist_offer")
        return conn.execute(select(waitlist_offers).where(waitlist_offers.c.invitee_id == user_id)).mappings().all()

    def managed_event_ids(self, conn, user_id):
        events = self.table("event")
        orgs = self.table("event_organizer")
        managed = set(conn.scalars(select(events.c.event_id).where(events.c.owner_id == user_id)).all())
        managed.update(conn.scalars(select(orgs.c.event_id).where(orgs.c.user_id == user_id, orgs.c.removed_at.is_(None))).all())
        return managed

    def drafts_created_by(self, conn, user_id):
        events = self.table("event")
        return set(conn.scalars(select(events.c.event_id).where(events.c.created_by == user_id, events.c.published_at.is_(None),
                                                                        events.c.deleted_at.is_(None))).all())

    def registration_history(self, conn, user_id, active_statuses, history_results):
        regs = self.table("registration")
        return conn.execute(select(regs.c.event_id, regs.c.status, regs.c.closed_result).where(
            regs.c.user_id == user_id, or_(regs.c.status.in_(active_statuses), regs.c.status == "REJECTED",
                                          regs.c.closed_result.in_(history_results)))).all()

    def revoked_invitation_event_ids(self, conn, user_id, live_statuses):
        """Invitation-only events whose invitation to this member was revoked and not replaced by a live one: access is gone
        (FR-029). Only Invitation-only events count: a draft that was published as a Private Room revokes its draft list,
        and there access follows the room code and the registration instead (FR-075)."""
        invitations = self.table("invitation")
        events = self.table("event")
        live = select(invitations.c.event_id).where(invitations.c.invitee_id == user_id, invitations.c.status.in_(live_statuses))
        return set(conn.scalars(select(invitations.c.event_id).join(events, events.c.event_id == invitations.c.event_id).where(
            invitations.c.invitee_id == user_id, invitations.c.status == "REVOKED", events.c.visibility == "INVITATION_ONLY",
            invitations.c.event_id.not_in(live))))

    def registrations_on_hidden_events(self, conn, user_id, visible_ids, revoked_ids):
        """Own history for revoked invitations and approved registrations on taken-down events."""
        regs = self.table("registration")
        events = self.table("event")
        taken_down = events.c.status == "TAKEN_DOWN"
        return conn.execute(select(regs.c.registration_id, regs.c.event_id, regs.c.user_id, regs.c.status, regs.c.registered_at,
                                   regs.c.closed_at, regs.c.closed_result, taken_down.label("taken_down"))
                            .join(events, events.c.event_id == regs.c.event_id).where(
            regs.c.user_id == user_id, regs.c.event_id.not_in(visible_ids), events.c.deleted_at.is_(None),
            or_(and_(taken_down, regs.c.status == "APPROVED"), and_(~taken_down, regs.c.event_id.in_(revoked_ids))),
        ).order_by(regs.c.registered_at, regs.c.registration_id)).mappings().all()

    def authorized_room_event_ids(self, conn, user_id):
        codes = self.table("room_code")
        access = self.table("room_access")
        return set(conn.scalars(select(codes.c.event_id).join(access, access.c.code == codes.c.code).where(
            access.c.user_id == user_id, codes.c.retired_at.is_(None), codes.c.event_id.is_not(None))))

    def invited_event_ids(self, conn, user_id, live_statuses):
        invitations = self.table("invitation")
        events = self.table("event")
        return set(conn.scalars(select(invitations.c.event_id).join(events, events.c.event_id == invitations.c.event_id).where(
            invitations.c.invitee_id == user_id, invitations.c.status.in_(live_statuses), events.c.visibility == "INVITATION_ONLY")))

    def visible_events(self, conn, rooms, listed):
        events = self.table("event")
        return conn.execute(select(events).where(events.c.deleted_at.is_(None), or_(
            and_(events.c.visibility == "PUBLIC", events.c.published_at.is_not(None), events.c.status != "TAKEN_DOWN"),
            and_(events.c.visibility != "PUBLIC", events.c.published_at.is_not(None), events.c.status != "TAKEN_DOWN", events.c.event_id.in_(rooms)),
            events.c.event_id.in_(listed)))).mappings().all()

    def active_room_codes(self, conn, managed):
        codes = self.table("room_code")
        return dict(conn.execute(select(codes.c.event_id, codes.c.code).where(codes.c.event_id.in_(managed), codes.c.retired_at.is_(None))).all())

    def favorite_event_ids(self, conn, user_id, favoritable):
        favorites = self.table("favorite")
        return set(conn.scalars(select(favorites.c.event_id).where(
            favorites.c.user_id == user_id, favorites.c.event_id.in_(favoritable))))

    def category_links(self, conn, event_ids):
        cats = self.table("event_category")
        return conn.execute(select(cats).where(cats.c.event_id.in_(event_ids))).mappings().all()

    def organizer_links(self, conn, event_ids):
        orgs = self.table("event_organizer")
        return conn.execute(select(orgs).where(orgs.c.event_id.in_(event_ids), orgs.c.removed_at.is_(None))).mappings().all()

    def approved_counts(self, conn, event_ids):
        regs = self.table("registration")
        return dict(conn.execute(select(regs.c.event_id, func.count()).where(regs.c.event_id.in_(event_ids), regs.c.status == "APPROVED").group_by(regs.c.event_id)).all())

    def visible_registrations(self, conn, event_ids, user_id, managed):
        regs = self.table("registration")
        return conn.execute(select(regs).where(regs.c.event_id.in_(event_ids), or_(regs.c.user_id == user_id, regs.c.event_id.in_(managed)))).mappings().all()

    def check_ins_by_registration(self, conn, registration_ids):
        check_ins = self.table("check_in")
        return {c["registration_id"]: c for c in conn.execute(select(check_ins).where(
            check_ins.c.registration_id.in_(registration_ids))).mappings().all()}

    def waiting_registrations(self, conn, event_ids):
        regs = self.table("registration")
        return conn.execute(select(regs.c.registration_id, regs.c.event_id).where(regs.c.event_id.in_(event_ids), regs.c.status == "WAITLISTED")
                               .order_by(regs.c.registered_at, regs.c.registration_id)).all()

    def visible_invitations(self, conn, user_id, managed):
        invitations = self.table("invitation")
        events = self.table("event")
        return conn.execute(select(invitations).join(events, events.c.event_id == invitations.c.event_id).where(or_(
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
        waitlist_offers = self.table("waitlist_offer")
        return conn.execute(select(waitlist_offers).where(waitlist_offers.c.event_id.in_(event_ids), or_(
            waitlist_offers.c.invitee_id == user_id, waitlist_offers.c.event_id.in_(managed)))).mappings().all()
