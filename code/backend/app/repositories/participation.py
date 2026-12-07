from sqlalchemy import func, or_, select

from ..domain import ACTIVE
from ..hosting import EVENT_CANCELLED


class ParticipationRepository:
    def __init__(self, table):
        self.table = table

    def access_registration_id(self, conn, event_id, user_id):
        regs = self.table("registration")
        return conn.scalar(select(regs.c.registration_id).where(
            regs.c.event_id == event_id, regs.c.user_id == user_id,
            or_(regs.c.status.in_(ACTIVE), regs.c.closed_result == EVENT_CANCELLED),
        ).limit(1))

    def active_registrant_ids(self, conn, event_id):
        regs = self.table("registration")
        return conn.scalars(select(regs.c.user_id).where(
            regs.c.event_id == event_id, regs.c.status.in_(ACTIVE),
        )).all()

    def close_active_registrations(self, conn, event_id, user_id, status, result, at):
        regs = self.table("registration")
        conn.execute(regs.update().where(
            regs.c.event_id == event_id, regs.c.user_id == user_id, regs.c.status.in_(ACTIVE),
        ).values(status=status, closed_at=at, closed_result=result))

    def close_open_cancel_requests(self, conn, event_id, user_id, at):
        """Pending cancellation requests end with the registrations they were about, like on event cancellation."""
        regs, requests = self.table("registration"), self.table("cancellation_request")
        conn.execute(requests.update().where(requests.c.status == "PENDING", requests.c.registration_id.in_(
            select(regs.c.registration_id).where(regs.c.event_id == event_id, regs.c.user_id == user_id),
        )).values(status="CLOSED", resolved_at=at))

    def existing_check_in(self, conn, event_id, user_id):
        checks, regs = self.table("check_in"), self.table("registration")
        return conn.scalar(select(checks.c.checked_at)
                           .join(regs, checks.c.registration_id == regs.c.registration_id)
                           .where(regs.c.event_id == event_id, regs.c.user_id == user_id).limit(1))

    def approved_registration_id(self, conn, event_id, user_id):
        regs = self.table("registration")
        return conn.scalar(select(regs.c.registration_id).where(
            regs.c.event_id == event_id, regs.c.user_id == user_id, regs.c.status == "APPROVED",
        ).limit(1))

    def registration_event_id(self, conn, registration_id):
        regs = self.table("registration")
        return conn.scalar(select(regs.c.event_id).where(regs.c.registration_id == registration_id))

    def lock_registration(self, conn, registration_id):
        regs = self.table("registration")
        query = select(regs).where(regs.c.registration_id == registration_id).with_for_update()
        return conn.execute(query).mappings().one()

    def create_check_in(self, conn, checkin_id, registration_id, operator_id, method, at):
        conn.execute(self.table("check_in").insert().values(
            checkin_id=checkin_id, registration_id=registration_id, operator_id=operator_id,
            method=method, checked_at=at,
        ))

    def record_manual_check_in(self, conn, log_id, actor_id, registration_id, at):
        conn.execute(self.table("audit_log").insert().values(
            log_id=log_id, actor_id=actor_id, target_type="REGISTRATION", target_id=registration_id,
            action="MANUAL_CHECK_IN", occurred_at=at, outcome="SUCCESS",
        ))

    def approved_check_in_id(self, conn, event_id, user_id):
        regs, checks = self.table("registration"), self.table("check_in")
        return conn.execute(select(checks.c.checkin_id)
                            .join(regs, checks.c.registration_id == regs.c.registration_id)
                            .where(regs.c.event_id == event_id, regs.c.user_id == user_id,
                                   regs.c.status == "APPROVED").limit(1)).scalar()

    def share_delete_sources(self, conn, event_id, author_id):
        reviews = self.table("review")
        return conn.execute(select(reviews.c.delete_source).where(
            reviews.c.event_id == event_id, reviews.c.author_id == author_id,
        )).scalars().all()

    def create_share(self, conn, review_id, event_id, author_id, checkin_id, data, at):
        conn.execute(self.table("review").insert().values(
            review_id=review_id, event_id=event_id, author_id=author_id, checkin_id=checkin_id,
            rating=data["rating"], text=data["text"], delete_source="NONE", created_at=at,
        ))

    def share(self, conn, review_id):
        reviews = self.table("review")
        return conn.execute(select(reviews).where(reviews.c.review_id == review_id)).mappings().first()

    def lock_share(self, conn, review_id):
        reviews = self.table("review")
        query = select(reviews).where(reviews.c.review_id == review_id).with_for_update()
        return conn.execute(query).mappings().one()

    def update_share(self, conn, review_id, **changes):
        reviews = self.table("review")
        conn.execute(reviews.update().where(reviews.c.review_id == review_id).values(**changes))

    def board_posts(self, conn):
        reviews, events, users = (self.table(name) for name in ("review", "event", "user"))
        authors, owners = users.alias("author"), users.alias("owner")
        query = (select(reviews, events.c.title, events.c.visibility, events.c.region, events.c.owner_id,
                        authors.c.display_name.label("author_nickname"), owners.c.display_name.label("host_nickname"))
                 .join(events, events.c.event_id == reviews.c.event_id)
                 .join(authors, authors.c.user_id == reviews.c.author_id)
                 .join(owners, owners.c.user_id == events.c.owner_id)
                 .where(reviews.c.delete_source == "NONE", events.c.deleted_at.is_(None),
                        events.c.published_at.is_not(None), events.c.status != "TAKEN_DOWN")
                 .order_by(reviews.c.created_at.desc(), reviews.c.review_id))
        return conn.execute(query).mappings().all()

    def checked_in_events_without_share(self, conn, user_id):
        reviews, events, regs, checks = (
            self.table(name) for name in ("review", "event", "registration", "check_in")
        )
        existing = select(reviews.c.review_id).where(
            reviews.c.event_id == events.c.event_id, reviews.c.author_id == user_id,
            reviews.c.delete_source.in_(("NONE", "ADMIN")),
        ).exists()
        query = (select(events).distinct().join(regs, regs.c.event_id == events.c.event_id)
                 .join(checks, checks.c.registration_id == regs.c.registration_id)
                 .where(regs.c.user_id == user_id, regs.c.status == "APPROVED",
                        events.c.deleted_at.is_(None), ~existing))
        return conn.execute(query).mappings().all()

    def approved_count(self, conn, event_id):
        regs = self.table("registration")
        return conn.scalar(select(func.count()).select_from(regs).where(
            regs.c.event_id == event_id, regs.c.status == "APPROVED",
        ))

    def reserved_count(self, conn, event_id, at):
        offers = self.table("waitlist_offer")
        return conn.scalar(select(func.count()).select_from(offers).where(
            offers.c.event_id == event_id, offers.c.resolved_at.is_(None), offers.c.expires_at > at,
        ))

    def active_registration_id(self, conn, event_id, user_id):
        regs = self.table("registration")
        return conn.scalar(select(regs.c.registration_id).where(
            regs.c.event_id == event_id, regs.c.user_id == user_id, regs.c.status.in_(ACTIVE),
        ))

    def create_registration(self, conn, registration_id, event_id, user_id, invitation_id, status, at):
        conn.execute(self.table("registration").insert().values(
            registration_id=registration_id, event_id=event_id, user_id=user_id,
            invitation_id=invitation_id, status=status, registered_at=at,
        ))

    def record_review(self, conn, registration_id, status, reason, reviewer_id, at):
        regs = self.table("registration")
        conn.execute(regs.update().where(regs.c.registration_id == registration_id).values(
            status=status, reason=reason, reviewed_by=reviewer_id, reviewed_at=at,
        ))
