"""Exact member correction and persistent rolling request gates."""
from datetime import date, timedelta
from typing import Any
import re
import uuid
from sqlalchemy import select, func
from sqlalchemy.dialects.mysql import insert
from .domain import Input, StrictStr, StrictBool, require, now, clean, text_error, email


class MemberReference(Input):
    reference: StrictStr


class InviteSelection(Input):
    userId: StrictStr


class RoomVerificationInput(Input):
    # Invalid JSON values count as guesses; the envelope remains strict/required.
    code: Any


def normalized_email(value):
    # Match SQL LOWER rather than casefold (which also merges e.g. ß with ss).
    return email(value).lower()


def exact_email(column, value):
    return func.lower(column).collate("utf8mb4_bin") == normalized_email(value)


class MemberCorrection(Input):
    gender: StrictStr | None = None
    birthday: StrictStr | None = None
    reason: StrictStr
    confirmed: StrictBool


class GapService:
    def cleanup_gates(self, batch=8):
        """Bounded work under the same gate locks as writers; skip busy gates."""
        gates, attempts, at = self.t("api_rolling_gate"), self.t("api_rolling_attempt"), now()
        with self.db.engine.begin() as conn:
            rows = conn.execute(select(gates).where(gates.c.cleanup_after <= at)
                                .order_by(gates.c.cleanup_after, gates.c.gate_key).limit(batch)
                                .with_for_update(skip_locked=True)).mappings().all()
            for row in rows:
                key = row["gate_key"]
                expired = conn.scalars(select(attempts.c.attempt_id).where(
                    attempts.c.gate_key == key, attempts.c.occurred_at <= at - timedelta(hours=1))
                    .order_by(attempts.c.occurred_at, attempts.c.attempt_id).limit(32)).all()
                if expired:
                    conn.execute(attempts.delete().where(attempts.c.attempt_id.in_(expired)))
                first = conn.scalar(select(func.min(attempts.c.occurred_at)).where(attempts.c.gate_key == key))
                blocked = row["blocked_until"]
                if first is None and (blocked is None or blocked <= at):
                    conn.execute(gates.delete().where(gates.c.gate_key == key))
                else:
                    # Old installations may contain a live window/lock on an overdue gate.
                    retry = first + timedelta(hours=1) if first else blocked
                    conn.execute(gates.update().where(gates.c.gate_key == key).values(cleanup_after=retry))

    def gate(self, conn, key):
        from .service import digest
        key = digest(key)
        table = self.t("api_rolling_gate")
        cleanup_after = now() + timedelta(hours=1)
        conn.execute(insert(table).values(gate_key=key, cleanup_after=cleanup_after)
                     .on_duplicate_key_update(cleanup_after=cleanup_after))
        row = conn.execute(select(table).where(table.c.gate_key == key).with_for_update()).mappings().one()
        return key, row["blocked_until"]

    def rolling(self, conn, key, maximum, seconds, spacing=0):
        key, _ = self.gate(conn, key)
        table, at = self.t("api_rolling_attempt"), now()
        conn.execute(table.delete().where(table.c.gate_key == key, table.c.occurred_at <= at - timedelta(seconds=seconds)))
        count, last = conn.execute(select(func.count(), func.max(table.c.occurred_at)).where(table.c.gate_key == key)).one()
        if count >= maximum or (last and at < last + timedelta(seconds=spacing)):
            return False
        conn.execute(table.insert().values(gate_key=key, occurred_at=at))
        return True

    def mail_ip(self, ip):
        self.cleanup_gates()
        with self.db.engine.begin() as conn:
            allowed = self.rolling(conn, "mail-ip:" + ip, 15, 60)
        require(allowed, "操作太頻繁，請稍後再試", 429)

    def mail_address(self, conn, address, purpose):
        return self.rolling(conn, f"mail:{purpose}:{normalized_email(address)}", 3, 3600, 120)

    def admin(self, conn, token):
        user = self.current(conn, token, verified=True)
        require(user["platform_role"] == "ADMIN", "沒有管理權限", 403)
        return user

    def member_target(self, row):
        return dict(id=row["user_id"], nickname=row["display_name"], gender=row["gender"], birthday=row["birth_date"].isoformat())

    def lookup_member(self, token, reference):
        with self.db.engine.begin() as conn:
            user = self.admin(conn, token)
            require(self.rate(f"admin-lookup:{user['user_id']}", 30, 300), "操作太頻繁，請稍後再試", 429)
            table = self.t("user")
            reference = reference.strip()
            condition = exact_email(table.c.email, reference) if "@" in reference else table.c.user_id.collate("utf8mb4_bin") == reference
            row = conn.execute(select(table).where(condition)).mappings().first()
            require(row, "找不到會員", 404)
            return self.member_target(row)

    def correct_member(self, token, target_id, values):
        with self.db.engine.begin() as conn:
            actor = self.admin(conn, token)
            require(values.confirmed, "請確認更正內容", 422)
            require(not text_error(values.reason, 1, 500, True), "更正原因須為 1～500 字", 422)
            fields = {}
            if "gender" in values.model_fields_set:
                require(values.gender in ("MALE", "FEMALE", "OTHER"), "請選擇有效性別", 422)
                fields["gender"] = values.gender
            if "birthday" in values.model_fields_set:
                require(values.birthday and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", values.birthday), "生日格式不正確", 422)
                try:
                    birthday = date.fromisoformat(values.birthday)
                except ValueError:
                    require(False, "生日格式不正確", 422)
                require(birthday <= now().date(), "生日不得晚於今天", 422)
                fields["birth_date"] = birthday
            table = self.t("user")
            row = conn.execute(select(table).where(table.c.user_id.collate("utf8mb4_bin") == target_id).with_for_update()).mappings().first()
            require(row, "找不到會員", 404)
            changed = {k: v for k, v in fields.items() if row[k] != v}
            require(changed, "請至少更正一個欄位", 422)
            conn.execute(table.update().where(table.c.user_id == target_id).values(**changed))
            conn.execute(self.t("audit_log").insert().values(log_id=str(uuid.uuid4()), actor_id=actor["user_id"],
                         target_type="USER", target_id=target_id, action="CORRECT_MEMBER", occurred_at=now(), outcome="SUCCESS",
                         after_state={"changedFields": ["birthday" if k == "birth_date" else k for k in changed]}, summary=clean(values.reason)))
            return self.member_target({**row, **changed})
