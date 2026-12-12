from sqlalchemy import and_, func, or_, select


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
