from sqlalchemy import select


class InvitationRepository:
    def __init__(self, table):
        self.table = table

    def live_id(self, conn, event_id, invitee_id, statuses):
        invitations = self.table("invitation")
        stmt = select(invitations.c.invitation_id).where(
            invitations.c.event_id == event_id, invitations.c.invitee_id == invitee_id,
            invitations.c.status.in_(statuses),
        )
        return conn.scalar(stmt.limit(1))

    def live_unrejected_id(self, conn, event_id, invitee_id, statuses):
        invitations, regs = self.table("invitation"), self.table("registration")
        rejected = select(regs.c.registration_id).where(
            regs.c.invitation_id == invitations.c.invitation_id, regs.c.status == "REJECTED",
        ).exists()
        stmt = select(invitations.c.invitation_id).where(
            invitations.c.event_id == event_id, invitations.c.invitee_id == invitee_id,
            invitations.c.status.in_(statuses), ~rejected,
        )
        return conn.scalar(stmt.limit(1))

    def unused_accepted_id(self, conn, event_id, invitee_id):
        invitations, regs = self.table("invitation"), self.table("registration")
        used = select(regs.c.registration_id).where(regs.c.invitation_id == invitations.c.invitation_id).exists()
        stmt = select(invitations.c.invitation_id).where(
            invitations.c.event_id == event_id, invitations.c.invitee_id == invitee_id,
            invitations.c.status == "ACCEPTED", ~used,
        )
        return conn.scalar(stmt.limit(1))

    def create(self, conn, invitation_id, event_id, invitee_id, issuer_id, token_hash, at):
        conn.execute(self.table("invitation").insert().values(
            invitation_id=invitation_id, event_id=event_id, invitee_id=invitee_id, issued_by=issuer_id,
            token_hash=token_hash, status="ISSUED", issued_at=at,
        ))

    def by_id(self, conn, invitation_id):
        invitations = self.table("invitation")
        stmt = select(invitations).where(invitations.c.invitation_id == invitation_id)
        return conn.execute(stmt).mappings().first()

    def for_invitee(self, conn, invitation_id, invitee_id):
        invitations = self.table("invitation")
        stmt = select(invitations).where(
            invitations.c.invitation_id == invitation_id, invitations.c.invitee_id == invitee_id,
        )
        return conn.execute(stmt).mappings().first()

    def lock(self, conn, invitation_id):
        invitations = self.table("invitation")
        stmt = select(invitations).where(invitations.c.invitation_id == invitation_id)
        return conn.execute(stmt.with_for_update()).mappings().one()

    def respond(self, conn, invitation_id, status, at):
        invitations = self.table("invitation")
        stmt = invitations.update().where(invitations.c.invitation_id == invitation_id)
        conn.execute(stmt.values(status=status, responded_at=at))

    def revoke_for_event(self, conn, event_id, statuses, at):
        invitations = self.table("invitation")
        stmt = invitations.update().where(invitations.c.event_id == event_id, invitations.c.status.in_(statuses))
        conn.execute(stmt.values(status="REVOKED", revoked_at=at))

    def revoke_for_invitee(self, conn, event_id, invitee_id, statuses, at):
        invitations = self.table("invitation")
        stmt = invitations.update().where(
            invitations.c.event_id == event_id, invitations.c.invitee_id == invitee_id,
            invitations.c.status.in_(statuses),
        )
        conn.execute(stmt.values(status="REVOKED", revoked_at=at))

    def issued_for_event(self, conn, event_id):
        invitations = self.table("invitation")
        stmt = select(invitations).where(invitations.c.event_id == event_id, invitations.c.status == "ISSUED")
        return conn.execute(stmt).mappings().all()

    def unrevoked_invitee_ids(self, conn, event_id):
        invitations = self.table("invitation")
        stmt = select(invitations.c.invitee_id).where(
            invitations.c.event_id == event_id, invitations.c.status != "REVOKED",
        )
        return conn.scalars(stmt).all()
