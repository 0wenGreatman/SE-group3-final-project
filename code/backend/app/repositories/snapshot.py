from sqlalchemy import and_, func, or_, select


class SnapshotRepository:
    def __init__(self, table):
        self.table = table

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
