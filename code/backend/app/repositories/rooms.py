from sqlalchemy import func, select


class RoomRepository:
    def __init__(self, table):
        self.table = table

    def code_exists(self, conn, code):
        codes = self.table("room_code")
        return conn.scalar(select(codes.c.code).where(codes.c.code == code))

    def by_code(self, conn, code):
        codes = self.table("room_code")
        return conn.execute(select(codes).where(codes.c.code == code)).mappings().first()

    def event_code(self, conn, event_id):
        codes = self.table("room_code")
        return conn.scalar(select(codes.c.code).where(codes.c.event_id == event_id, codes.c.retired_at.is_(None)))

    def retire_event_code(self, conn, event_id, at):
        codes = self.table("room_code")
        stmt = codes.update().where(codes.c.event_id == event_id, codes.c.retired_at.is_(None))
        conn.execute(stmt.values(retired_at=at))

    def assign_event_code(self, conn, event_id, code, at):
        conn.execute(self.table("room_code").insert().values(code=code, event_id=event_id, assigned_at=at))

    def event_id_by_code(self, conn, code):
        events, codes = self.table("event"), self.table("room_code")
        stmt = select(events.c.event_id).join(codes, codes.c.event_id == events.c.event_id).where(
            codes.c.code == code, codes.c.retired_at.is_(None), events.c.deleted_at.is_(None),
            events.c.published_at.is_not(None), events.c.status != "TAKEN_DOWN",
        )
        return conn.scalar(stmt)

    def poll_id_by_code(self, conn, code):
        polls, codes = self.table("time_poll"), self.table("room_code")
        stmt = select(polls.c.poll_id).join(codes, codes.c.poll_id == polls.c.poll_id).where(
            codes.c.code == code, codes.c.retired_at.is_(None),
        )
        return conn.scalar(stmt)

    def event_access_id(self, conn, event_id, user_id):
        access, codes = self.table("room_access"), self.table("room_code")
        stmt = select(access.c.access_id).join(codes, access.c.code == codes.c.code).where(
            access.c.user_id == user_id, codes.c.event_id == event_id, codes.c.retired_at.is_(None),
        )
        return conn.scalar(stmt.limit(1))

    def access_id(self, conn, user_id, code):
        access = self.table("room_access")
        stmt = select(access.c.access_id).where(access.c.user_id == user_id, access.c.code == code)
        return conn.scalar(stmt.limit(1))

    def grant_access(self, conn, access_id, user_id, code, at):
        conn.execute(self.table("room_access").insert().values(
            access_id=access_id, user_id=user_id, code=code, verified_at=at,
        ))

    def prune_attempts(self, conn, key, cutoff):
        attempts = self.table("api_rolling_attempt")
        conn.execute(attempts.delete().where(attempts.c.gate_key == key, attempts.c.occurred_at <= cutoff))

    def add_attempt(self, conn, key, at):
        conn.execute(self.table("api_rolling_attempt").insert().values(gate_key=key, occurred_at=at))

    def count_attempts(self, conn, key):
        attempts = self.table("api_rolling_attempt")
        return conn.scalar(select(func.count()).select_from(attempts).where(attempts.c.gate_key == key))

    def block_gate(self, conn, key, until):
        gates = self.table("api_rolling_gate")
        conn.execute(gates.update().where(gates.c.gate_key == key).values(blocked_until=until))
