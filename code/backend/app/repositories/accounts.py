from sqlalchemy import func, select
from sqlalchemy.dialects.mysql import insert as mysql_insert

from ..gaps import exact_email


class AccountRepository:
    def __init__(self, table):
        self.table = table

    def active_session_user(self, conn, token_hash, at):
        users, sessions = self.table("user"), self.table("api_session")
        stmt = select(users).join(sessions, users.c.user_id == sessions.c.user_id).where(
            sessions.c.token_hash == token_hash,
            sessions.c.expires_at > at,
            users.c.account_status == "ACTIVE",
        )
        return conn.execute(stmt).mappings().first()

    def lock_active_user(self, conn, user_id):
        users = self.table("user")
        stmt = select(users).where(users.c.user_id == user_id, users.c.account_status == "ACTIVE")
        return conn.execute(stmt.with_for_update()).mappings().first()

    def share_lock_user(self, conn, user_id):
        """Keeps the account from changing without blocking others that only reference it."""
        users = self.table("user")
        conn.execute(select(users.c.user_id).where(users.c.user_id == user_id).with_for_update(read=True))

    def lock_user(self, conn, user_id):
        users = self.table("user")
        stmt = select(users).where(users.c.user_id == user_id)
        return conn.execute(stmt.with_for_update()).mappings().one()

    def user_id_by_email(self, conn, address, excluding=None):
        users = self.table("user")
        stmt = select(users.c.user_id).where(func.lower(users.c.email) == address.lower())
        if excluding is not None:
            stmt = stmt.where(users.c.user_id != excluding)
        return conn.scalar(stmt)

    def lock_user_by_email(self, conn, address):
        users = self.table("user")
        stmt = select(users).where(func.lower(users.c.email) == address.lower())
        return conn.execute(stmt.with_for_update()).mappings().first()

    def lock_user_by_exact_email(self, conn, address):
        users = self.table("user")
        stmt = select(users).where(exact_email(users.c.email, address))
        return conn.execute(stmt.with_for_update()).mappings().first()

    def lock_user_by_exact_id(self, conn, user_id):
        users = self.table("user")
        stmt = select(users).where(users.c.user_id.collate("utf8mb4_bin") == user_id)
        return conn.execute(stmt.with_for_update()).mappings().first()

    def active_verified_user_ids(self, conn, user_ids):
        users = self.table("user")
        stmt = select(users.c.user_id).where(
            users.c.user_id.in_(user_ids),
            users.c.account_status == "ACTIVE",
            users.c.email_verified_at.is_not(None),
        )
        return conn.scalars(stmt).all()

    def create_user(self, conn, values):
        conn.execute(self.table("user").insert().values(**values))

    def update_user(self, conn, user_id, **values):
        users = self.table("user")
        conn.execute(users.update().where(users.c.user_id == user_id).values(**values))

    def create_session(self, conn, token_hash, user_id, created_at, expires_at):
        conn.execute(self.table("api_session").insert().values(
            token_hash=token_hash, user_id=user_id, created_at=created_at, expires_at=expires_at,
        ))

    def delete_session(self, conn, token_hash):
        sessions = self.table("api_session")
        conn.execute(sessions.delete().where(sessions.c.token_hash == token_hash))

    def delete_user_sessions(self, conn, user_id):
        sessions = self.table("api_session")
        conn.execute(sessions.delete().where(sessions.c.user_id == user_id))

    def ensure_rate_limit(self, conn, key, expires_at):
        limits = self.table("api_rate_limit")
        stmt = mysql_insert(limits).values(rate_key=key, attempts=0, expires_at=expires_at)
        conn.execute(stmt.on_duplicate_key_update(rate_key=key))

    def lock_rate_limit(self, conn, key):
        limits = self.table("api_rate_limit")
        stmt = select(limits).where(limits.c.rate_key == key)
        return conn.execute(stmt.with_for_update()).mappings().one()

    def update_rate_limit(self, conn, key, attempts, expires_at):
        limits = self.table("api_rate_limit")
        conn.execute(limits.update().where(limits.c.rate_key == key).values(
            attempts=attempts, expires_at=expires_at,
        ))

    def expire_verifications(self, conn, user_id, purpose, at):
        verifications = self.table("email_verification")
        stmt = verifications.update().where(
            verifications.c.user_id == user_id,
            verifications.c.purpose == purpose,
            verifications.c.used_at.is_(None),
        )
        conn.execute(stmt.values(expires_at=at))

    def create_registration_verification(self, conn, verification_id, user_id, address, token_hash, expires_at):
        conn.execute(self.table("email_verification").insert().values(
            verification_id=verification_id, user_id=user_id, target_email=address,
            purpose="REGISTRATION", token_hash=token_hash, expires_at=expires_at,
        ))

    def invalidate_resets(self, conn, user_id, at, only_live=False):
        resets = self.table("password_reset")
        stmt = resets.update().where(resets.c.user_id == user_id, resets.c.used_at.is_(None))
        if only_live:
            stmt = stmt.where(resets.c.invalidated_at.is_(None))
        conn.execute(stmt.values(invalidated_at=at))

    def create_password_reset(self, conn, reset_id, user_id, address, token_hash, issued_at, expires_at):
        conn.execute(self.table("password_reset").insert().values(
            reset_id=reset_id, user_id=user_id, target_email=address,
            token_hash=token_hash, issued_at=issued_at, expires_at=expires_at,
        ))

    def token_user_id(self, conn, token_kind, token_hash):
        tokens = self.table(token_kind)
        return conn.scalar(select(tokens.c.user_id).where(tokens.c.token_hash == token_hash))

    def lock_token(self, conn, token_kind, token_hash):
        tokens = self.table(token_kind)
        stmt = select(tokens).where(tokens.c.token_hash == token_hash)
        return conn.execute(stmt.with_for_update()).mappings().first()

    def use_token(self, conn, token_kind, token_hash, at):
        tokens = self.table(token_kind)
        conn.execute(tokens.update().where(tokens.c.token_hash == token_hash).values(used_at=at))
