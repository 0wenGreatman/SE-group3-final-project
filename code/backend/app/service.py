from datetime import timedelta
import hashlib
import secrets
import uuid
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError
from sqlalchemy import select, func, or_, and_
from sqlalchemy.dialects.mysql import insert as mysql_insert
from .engagement import EngagementService
from .account import AccountService
from .governance import GovernanceService, retry_deadlock
from .moderation import ModerationService
from .cohosts import CohostService
from .gaps import GapService, exact_email
from .polls import PollService
from .hosting import HostingService, EVENT_CANCELLED
from .registrations import RegistrationService, HISTORY_RESULTS
from .domain import (ACTIVE, Problem, require, now, millis, email, clean, password_error,
                     registration_values, event_values, event_status, can_review, text_error, room_code_error, invitation_window_open, share_values)

hasher = PasswordHasher()
DUMMY_HASH = hasher.hash("Not-a-real-account-password")
DEMO_PASSWORD = "JoinPal-demo-2026!"
ROOM_NOT_FOUND = "房間碼不正確或已失效"
ROOM_TAKEN = "此房間碼已被使用，請換一組"
NOT_INVITABLE = "找不到可邀請的會員"
INVITATION_NOT_FOUND = "找不到這筆邀請"
LIVE_INVITATION = ("ISSUED", "ACCEPTED")
DEMO_ACCOUNTS = [
    dict(id="luffy", nickname="魯夫", name="蒙其 D 魯夫", email="luffy@example.com", tint="sage"),
    dict(id="zoro", nickname="索隆", name="羅羅亞 索隆", email="zoro@example.com", tint="blue"),
    dict(id="nami", nickname="娜美", name="娜美", email="nami@example.com", tint="peach"),
    dict(id="sanji", nickname="香吉士", name="香吉士", email="sanji@example.com", tint="lilac"),
]


def uid():
    return str(uuid.uuid4())


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def password_matches(encoded, value):
    try:
        return hasher.verify(encoded, value)
    except (VerificationError, InvalidHashError):
        return False


class Service(EngagementService, CohostService, ModerationService, GovernanceService, AccountService, PollService, GapService, HostingService, RegistrationService):
    def __init__(self, db, settings):
        self.db, self.settings, self.t = db, settings, db.table

    def current(self, conn, token, required=False, verified=False):
        users, sessions = self.t("user"), self.t("api_session")
        user = None
        if token:
            query = select(users).join(sessions, users.c.user_id == sessions.c.user_id).where(
                sessions.c.token_hash == digest(token), sessions.c.expires_at > now(), users.c.account_status == "ACTIVE")
            user = conn.execute(query).mappings().first()
            if user and verified:
                # Lock only the account, not the joined session: suspension also
                # revokes sessions, so locking session first creates a lock cycle.
                user = conn.execute(select(users).where(users.c.user_id == user["user_id"],
                                    users.c.account_status == "ACTIVE").with_for_update()).mappings().first()
        if required or verified:
            require(user is not None, "請先登入", 401)
        if verified:
            require(user["email_verified_at"] is not None, "請先完成 Email 驗證", 403)
        return user

    def session(self, conn, user_id):
        token = secrets.token_urlsafe(32)
        conn.execute(self.t("api_session").insert().values(token_hash=digest(token), user_id=user_id,
                     created_at=now(), expires_at=now() + timedelta(days=7)))
        return token

    def rate(self, key, maximum=60, seconds=60):
        table, key = self.t("api_rate_limit"), digest(key)
        with self.db.engine.begin() as conn:
            conn.execute(mysql_insert(table).values(rate_key=key, attempts=0, expires_at=now() + timedelta(seconds=seconds))
                         .on_duplicate_key_update(rate_key=key))
            row = conn.execute(select(table).where(table.c.rate_key == key).with_for_update()).mappings().one()
            expired = row["expires_at"] <= now()
            count = 1 if expired else row["attempts"] + 1
            allowed = count <= maximum
            conn.execute(table.update().where(table.c.rate_key == key).values(
                attempts=count, expires_at=now() + timedelta(seconds=seconds) if expired else row["expires_at"]))
        return allowed

    def queue(self, conn, address, subject, body):
        conn.execute(self.t("api_mail_outbox").insert().values(mail_id=uid(), recipient=address,
                     subject=subject, body=body, created_at=now()))

    def issue(self, conn, user, purpose):
        token = secrets.token_urlsafe(32)
        expires = now() + timedelta(minutes=30)
        if purpose == "VERIFY":
            table = self.t("email_verification")
            conn.execute(table.update().where(table.c.user_id == user["user_id"], table.c.purpose == "REGISTRATION",
                         table.c.used_at.is_(None)).values(expires_at=now()))
            conn.execute(table.insert().values(verification_id=uid(), user_id=user["user_id"], target_email=user["email"],
                         purpose="REGISTRATION", token_hash=digest(token), expires_at=expires))
            route, subject = "verify", "驗證你的 JoinPal 電子信箱"
        else:
            table = self.t("password_reset")
            conn.execute(table.update().where(table.c.user_id == user["user_id"], table.c.used_at.is_(None),
                         table.c.invalidated_at.is_(None)).values(invalidated_at=now()))
            conn.execute(table.insert().values(reset_id=uid(), user_id=user["user_id"], target_email=user["email"],
                         token_hash=digest(token), issued_at=now(), expires_at=expires))
            route, subject = "reset", "重設你的 JoinPal 密碼"
        link = f"{self.settings.frontend_url}/#/{route}/{token}"
        self.queue(conn, user["email"], subject,
                   f"{user['display_name']}，你好：\n\n請開啟以下連結完成操作：\n{link}\n\n連結 30 分鐘內有效，且只能使用一次。\n若非本人操作，請忽略此信。")

    def register(self, values, ip="unknown"):
        self.mail_ip(ip)
        data = registration_values(values)
        data.update(user_id=uid(), password_hash=hasher.hash(values.password))
        with self.db.engine.begin() as conn:
            table = self.t("user")
            require(not conn.scalar(select(table.c.user_id).where(func.lower(table.c.email) == data["email"].lower())),
                    "此 Email 已註冊，請登入或使用忘記密碼", 409)
            require(self.mail_address(conn, data["email"], "VERIFY"), "操作太頻繁，請稍後再試", 429)
            conn.execute(table.insert().values(**data))
            self.issue(conn, data, "VERIFY")
            token = self.session(conn, data["user_id"])
        return token

    def login(self, values):
        address = email(values.email)
        require(1 <= len(values.password) <= 64, "Email 或密碼不正確", 401)
        with self.db.engine.begin() as conn:
            table = self.t("user")
            user = conn.execute(select(table).where(func.lower(table.c.email) == address.lower()).with_for_update()).mappings().first()
            matches = password_matches(user["password_hash"] if user else DUMMY_HASH, values.password)
            require(matches and user is not None, "Email 或密碼不正確", 401)
            require(user["account_status"] == "ACTIVE", "帳號目前無法登入", 403)
            return self.session(conn, user["user_id"])

    def logout(self, token):
        with self.db.engine.begin() as conn:
            table = self.t("api_session")
            conn.execute(table.delete().where(table.c.token_hash == digest(token or "")))

    def request_mail(self, address, purpose, ip="unknown"):
        self.mail_ip(ip)
        address = email(address)
        with self.db.engine.begin() as conn:
            if not self.mail_address(conn, address, purpose):
                return
            table = self.t("user")
            user = conn.execute(select(table).where(exact_email(table.c.email, address)).with_for_update()).mappings().first()
            if user and ((purpose == "VERIFY" and not user["email_verified_at"]) or (purpose == "RESET" and user["email_verified_at"])):
                self.issue(conn, user, purpose)

    def consume(self, token, reset=None, session_token=None):
        require(len(token) <= 128, "連結無效或已過期", 400)
        if reset:
            errors = {}
            if message := password_error(reset.password):
                errors["password"] = message
            if reset.password != reset.confirmPassword:
                errors["confirmPassword"] = "兩次密碼不一致"
            if errors:
                raise Problem(next(iter(errors.values())), 422, errors)
        table = self.t("password_reset" if reset else "email_verification")
        users, sessions = self.t("user"), self.t("api_session")
        with self.db.engine.begin() as conn:
            current = self.current(conn, session_token)
            # Lock the account first for a consistent order with login/resend/reset.
            user_id = conn.scalar(select(table.c.user_id).where(table.c.token_hash == digest(token)))
            require(user_id, "連結無效、已使用或已過期，請重新申請")
            user = conn.execute(select(users).where(users.c.user_id == user_id).with_for_update()).mappings().one()
            row = conn.execute(select(table).where(table.c.token_hash == digest(token)).with_for_update()).mappings().first()
            require(row and row["used_at"] is None and row["expires_at"] > now(),
                    "連結無效、已使用或已過期，請重新申請")
            require(reset or user["account_status"] == "ACTIVE", "帳號目前無法完成此操作", 403)
            if reset:
                require(row["target_email"].lower() == user["email"].lower(), "連結已失效，請重新申請")
                require(row["invalidated_at"] is None and user["email_verified_at"], "連結已失效，請重新申請")
                require(not password_matches(user["password_hash"], reset.password), "新密碼不能與目前密碼相同")
                conn.execute(users.update().where(users.c.user_id == user_id).values(password_hash=hasher.hash(reset.password)))
                conn.execute(sessions.delete().where(sessions.c.user_id == user_id))
                conn.execute(table.update().where(table.c.user_id == user_id, table.c.used_at.is_(None)).values(invalidated_at=now()))
                verification = self.t("email_verification")
                conn.execute(verification.update().where(verification.c.user_id == user_id, verification.c.purpose == "EMAIL_CHANGE", verification.c.used_at.is_(None)).values(expires_at=now()))
                self.queue(conn, user["email"], "你的 JoinPal 密碼已重設", "密碼已更新，先前登入已失效。若非本人操作，請立即重新設定密碼。")
            else:
                if row["purpose"] == "EMAIL_CHANGE":
                    require(row["target_email"].lower() != user["email"].lower(), "新 Email 必須與目前不同")
                    require(not conn.scalar(select(users.c.user_id).where(func.lower(users.c.email) == row["target_email"].lower(), users.c.user_id != user_id)), "此 Email 已被使用", 409)
                    # The unique index arbitrates concurrent claims after this transactional recheck.
                    conn.execute(users.update().where(users.c.user_id == user_id).values(email=row["target_email"], email_verified_at=now()))
                    resets = self.t("password_reset")
                    conn.execute(resets.update().where(resets.c.user_id == user_id, resets.c.used_at.is_(None)).values(invalidated_at=now()))
                    self.queue(conn, user["email"], "你的 JoinPal 登入信箱已變更", "你的登入信箱已完成變更。若非本人操作，請聯絡管理員。")
                else:
                    require(row["purpose"] == "REGISTRATION" and row["target_email"].lower() == user["email"].lower(), "連結用途不符或已失效")
                    conn.execute(users.update().where(users.c.user_id == user_id).values(email_verified_at=now()))
            conn.execute(table.update().where(table.c.token_hash == digest(token)).values(used_at=now()))
            return dict(ok=True, purpose="RESET" if reset else row["purpose"],
                        sessionMatch="same" if current and current["user_id"] == user_id else "different" if current else "none")

    def host_ids(self, conn, event):
        table = self.t("event_organizer")
        return [event["owner_id"], *conn.scalars(select(table.c.user_id).where(table.c.event_id == event["event_id"], table.c.removed_at.is_(None))).all()]

    def event_locked(self, conn, event_id):
        table = self.t("event")
        row = conn.execute(select(table).where(table.c.event_id == event_id, table.c.deleted_at.is_(None)).with_for_update()).mappings().first()
        require(row, "找不到活動", 404)
        return row

    def has_access(self, conn, user, event):
        # Checked on every request: knowing an event ID never grants access by itself.
        if event["visibility"] == "PUBLIC" or user["user_id"] in self.host_ids(conn, event):
            return True
        if not event["published_at"]:
            return False
        regs, codes, access, invitations = self.t("registration"), self.t("room_code"), self.t("room_access"), self.t("invitation")
        # Registrants of a cancelled event can still open it to see what happened.
        if conn.scalar(select(regs.c.registration_id).where(regs.c.event_id == event["event_id"], regs.c.user_id == user["user_id"],
                       or_(regs.c.status.in_(ACTIVE), regs.c.closed_result == EVENT_CANCELLED)).limit(1)):
            return True
        if event["visibility"] == "INVITATION_ONLY":
            # Bound to the logged-in account, so a forwarded link grants nothing.
            return bool(conn.scalar(select(invitations.c.invitation_id).where(invitations.c.event_id == event["event_id"],
                        invitations.c.invitee_id == user["user_id"], invitations.c.status.in_(LIVE_INVITATION)).limit(1)))
        return bool(conn.scalar(select(access.c.access_id).join(codes, access.c.code == codes.c.code).where(
            access.c.user_id == user["user_id"], codes.c.event_id == event["event_id"], codes.c.retired_at.is_(None)).limit(1)))

    def claim_room_code(self, conn, user, event_id, code, strict=True):
        """Reserves the code for this event. A taken code raises 409, or returns False when not strict."""
        # Every lookup shares one per-account limit, so availability cannot be probed freely.
        require(self.rate(f"room-set:{user['user_id']}", 20, 300), "操作太頻繁，請稍後再試", 429)
        codes = self.t("room_code")
        # Codes stay taken forever, including retired ones and those on unpublished drafts.
        if conn.scalar(select(codes.c.code).where(codes.c.code == code)):
            if strict:
                raise Problem(ROOM_TAKEN, 409, {"roomCode": ROOM_TAKEN})
            return False
        conn.execute(codes.update().where(codes.c.event_id == event_id, codes.c.retired_at.is_(None)).values(retired_at=now()))
        conn.execute(codes.insert().values(code=code, event_id=event_id, assigned_at=now()))
        return True

    def sync_room_code(self, conn, user, event_id, existing, visibility, code, publish=True):
        """Returns True when a draft kept saving although its room code was taken (not reserved)."""
        codes = self.t("room_code")
        current = conn.scalar(select(codes.c.code).where(codes.c.event_id == event_id, codes.c.retired_at.is_(None))) or ""
        target = code if visibility == "PRIVATE_ROOM" else ""
        if target == current:
            return False
        require(not (existing and existing["published_at"]), "活動發布後請使用換碼功能")
        require(not existing or user["user_id"] == existing["created_by"], "只有活動建立者可以設定房間碼", 403)
        if target:
            # A draft saves without the taken code; publishing still refuses it.
            return not self.claim_room_code(conn, user, event_id, target, strict=publish)
        conn.execute(codes.update().where(codes.c.event_id == event_id, codes.c.retired_at.is_(None)).values(retired_at=now()))
        return False

    def check_room_code(self, token, code, event_id=None):
        """Availability check before the publish confirmation page; reserves nothing."""
        code = code.strip()
        if message := room_code_error(code):
            raise Problem(message, 422, {"roomCode": message})
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            require(self.rate(f"room-set:{user['user_id']}", 20, 300), "操作太頻繁，請稍後再試", 429)
            codes = self.t("room_code")
            row = conn.execute(select(codes).where(codes.c.code == code)).mappings().first()
            if row is None:
                return dict(available=True)
            if event_id and row["event_id"] == event_id and row["retired_at"] is None:
                # The draft's own reserved code stays usable for that draft.
                event = self.event_locked(conn, event_id)
                if user["user_id"] in self.host_ids(conn, event):
                    return dict(available=True)
            raise Problem(ROOM_TAKEN, 409, {"roomCode": ROOM_TAKEN})

    def verify_room(self, token, code):
        code = code.strip() if isinstance(code, str) else ""
        self.cleanup_gates()
        failed = False
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            key, blocked = self.gate(conn, "room:" + user["user_id"])
            at = now()
            require(not blocked or blocked <= at, "嘗試次數過多，請稍後再試", 429)
            events, codes, access = self.t("event"), self.t("room_code"), self.t("room_access")
            event_id = poll_id = None
            if not room_code_error(code):
                event_id = conn.scalar(select(events.c.event_id).join(codes, codes.c.event_id == events.c.event_id).where(
                    codes.c.code == code, codes.c.retired_at.is_(None), events.c.deleted_at.is_(None),
                    events.c.published_at.is_not(None), events.c.status != "TAKEN_DOWN"))
                polls = self.t("time_poll")
                poll_id = conn.scalar(select(polls.c.poll_id).join(codes, codes.c.poll_id == polls.c.poll_id).where(codes.c.code == code, codes.c.retired_at.is_(None)))
            if not event_id and not poll_id:
                attempts = self.t("api_rolling_attempt")
                conn.execute(attempts.delete().where(attempts.c.gate_key == key, attempts.c.occurred_at <= at - timedelta(seconds=60)))
                conn.execute(attempts.insert().values(gate_key=key, occurred_at=at))
                count = conn.scalar(select(func.count()).select_from(attempts).where(attempts.c.gate_key == key))
                if count >= 5:
                    gates = self.t("api_rolling_gate")
                    conn.execute(gates.update().where(gates.c.gate_key == key).values(blocked_until=at + timedelta(seconds=300)))
                failed = True
            elif not conn.scalar(select(access.c.access_id).where(access.c.user_id == user["user_id"], access.c.code == code).limit(1)):
                conn.execute(access.insert().values(access_id=uid(), user_id=user["user_id"], code=code, verified_at=at))
        # Wrong attempts commit before the rejected business response.
        require(not failed, ROOM_NOT_FOUND, 404)
        return {"eventId": event_id} if event_id else {"pollId": poll_id}

    def change_room_code(self, token, event_id, code):
        code = code.strip()
        if message := room_code_error(code):
            raise Problem(message, 422, {"roomCode": message})
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            event = self.event_locked(conn, event_id)
            require(self.has_access(conn, user, event), "找不到活動", 404)
            # A successor Owner does not inherit this right (FR-075).
            require(user["user_id"] == event["owner_id"] == event["created_by"], "只有建立活動的現任主辦可以換碼", 403)
            require(event["visibility"] == "PRIVATE_ROOM" and event["published_at"], "只有已發布的私人房間活動可以換碼")
            require(can_review(event), "簽到開啟後不能換碼")
            self.claim_room_code(conn, user, event_id, code)

    def invitable_event(self, conn, user, event_id):
        event = self.event_locked(conn, event_id)
        require(self.has_access(conn, user, event), "找不到活動", 404)
        # A successor Owner does not inherit this right (FR-027).
        require(user["user_id"] == event["owner_id"] == event["created_by"], "只有建立活動的現任主辦可以管理邀請", 403)
        require(event["visibility"] == "INVITATION_ONLY", "只有指定名單活動可以發送邀請")
        require(invitation_window_open(event), "簽到開啟後不能再管理邀請")
        return event

    def find_invitee(self, conn, user, event, reference, by_id=False):
        require(self.rate(f"invite:{user['user_id']}", 30, 300), "操作太頻繁，請稍後再試", 429)
        users = self.t("user")
        reference = reference.strip()
        condition = users.c.user_id.collate("utf8mb4_bin") == reference if by_id or "@" not in reference else exact_email(users.c.email, reference)
        invitee = conn.execute(select(users).where(condition).with_for_update()).mappings().first()
        # One message for every refusal, so this cannot be used to probe accounts.
        require(invitee and invitee["email_verified_at"] and invitee["account_status"] == "ACTIVE"
                and invitee["user_id"] not in self.host_ids(conn, event), NOT_INVITABLE, 404)
        return invitee

    @retry_deadlock
    def preview_invitee(self, token, event_id, address):
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            event = self.invitable_event(conn, user, event_id)
            invitee = self.find_invitee(conn, user, event, address)
            return dict(id=invitee["user_id"], nickname=invitee["display_name"])

    def notify_invited(self, conn, invitation_id, invitee_id, event):
        self.notify(conn, invitee_id, event["event_id"], "活動邀請", f"{event['title']}：邀請你參加，請同意或拒絕。", f"invitation:{invitation_id}")

    @retry_deadlock
    def invite(self, token, event_id, user_id):
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            event = self.invitable_event(conn, user, event_id)
            invitee = self.find_invitee(conn, user, event, user_id, by_id=True)
            table, regs = self.t("invitation"), self.t("registration")
            # An accepted invitation stops counting once its application was rejected (BR-008).
            rejected = select(regs.c.registration_id).where(regs.c.invitation_id == table.c.invitation_id, regs.c.status == "REJECTED").exists()
            require(not conn.scalar(select(table.c.invitation_id).where(table.c.event_id == event_id, table.c.invitee_id == invitee["user_id"],
                    table.c.status.in_(LIVE_INVITATION), ~rejected).limit(1)), "這位會員已有有效邀請", 409)
            invitation_id = uid()
            # Access comes from the account match; the required hash is never handed out.
            conn.execute(table.insert().values(invitation_id=invitation_id, event_id=event_id, invitee_id=invitee["user_id"], issued_by=user["user_id"],
                         token_hash=digest(secrets.token_urlsafe(32)), status="ISSUED", issued_at=now()))
            if event["published_at"]:
                self.notify_invited(conn, invitation_id, invitee["user_id"], event)
            return dict(id=invitation_id, nickname=invitee["display_name"])

    def respond_invitation(self, token, invitation_id, status):
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            table = self.t("invitation")
            row = conn.execute(select(table).where(table.c.invitation_id == invitation_id, table.c.invitee_id == user["user_id"])).mappings().first()
            require(row, INVITATION_NOT_FOUND, 404)
            event = self.event_locked(conn, row["event_id"])
            # Only an Invitation-only event's invitations count (see save_event).
            require(event["published_at"] and event["visibility"] == "INVITATION_ONLY", INVITATION_NOT_FOUND, 404)
            row = conn.execute(select(table).where(table.c.invitation_id == invitation_id).with_for_update()).mappings().one()
            require(row["status"] == "ISSUED", "這筆邀請已處理或已失效", 409)
            require(event_status(event) in ("SCHEDULED", "OPEN"), "報名已截止，不能再回應邀請")
            conn.execute(table.update().where(table.c.invitation_id == invitation_id).values(status=status, responded_at=now()))
            notes = self.t("notification")
            conn.execute(notes.update().where(notes.c.user_id == user["user_id"], notes.c.source_event_key == f"invitation:{invitation_id}",
                         notes.c.read_at.is_(None)).values(read_at=now()))

    def revoke_invitation(self, token, invitation_id):
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            table, regs = self.t("invitation"), self.t("registration")
            row = conn.execute(select(table).where(table.c.invitation_id == invitation_id)).mappings().first()
            require(row, INVITATION_NOT_FOUND, 404)
            event = self.invitable_event(conn, user, row["event_id"])
            row = conn.execute(select(table).where(table.c.invitation_id == invitation_id).with_for_update()).mappings().one()
            require(row["status"] in LIVE_INVITATION, "這筆邀請已處理或已失效", 409)
            # Older accepted rows from a rejected application must not keep access alive.
            conn.execute(table.update().where(table.c.event_id == row["event_id"], table.c.invitee_id == row["invitee_id"],
                         table.c.status.in_(LIVE_INVITATION)).values(status="REVOKED", revoked_at=now()))
            conn.execute(regs.update().where(regs.c.event_id == row["event_id"], regs.c.user_id == row["invitee_id"], regs.c.status.in_(ACTIVE))
                         .values(status="CANCELLED", closed_at=now(), closed_result="INVITATION_REVOKED"))
            if event["published_at"]:
                self.notify(conn, row["invitee_id"], row["event_id"], "活動邀請已撤銷", f"{event['title']}：主辦已撤銷你的邀請，相關報名也已取消。", f"invitation-revoked:{invitation_id}")

    def existing_check_in(self, conn, event_id, user_id):
        # Across every registration: a later re-application cannot check in twice (BR-031).
        checks, regs = self.t("check_in"), self.t("registration")
        return conn.scalar(select(checks.c.checked_at).join(regs, checks.c.registration_id == regs.c.registration_id)
                           .where(regs.c.event_id == event_id, regs.c.user_id == user_id).limit(1))

    def require_check_in_open(self, event):
        status = event_status(event)
        require(status not in ("SCHEDULED", "OPEN", "CLOSED"), "簽到尚未開放")
        require(status != "ENDED", "活動已結束，簽到已關閉")
        require(status in ("CHECKIN_OPEN", "ONGOING"), "活動目前無法簽到")

    def check_in_self(self, token, event_id):
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            event = self.event_locked(conn, event_id)
            require(self.has_access(conn, user, event), "找不到活動", 404)
            checked_at = self.existing_check_in(conn, event_id, user["user_id"])
            if checked_at:
                return dict(status="ALREADY", checkedAt=millis(checked_at))
            self.require_check_in_open(event)
            regs = self.t("registration")
            registration_id = conn.scalar(select(regs.c.registration_id).where(regs.c.event_id == event_id, regs.c.user_id == user["user_id"],
                                          regs.c.status == "APPROVED").limit(1))
            require(registration_id, "你沒有這場活動的已核准報名，無法簽到", 403)
            at = now()
            conn.execute(self.t("check_in").insert().values(checkin_id=uid(), registration_id=registration_id, operator_id=user["user_id"], method="SELF", checked_at=at))
            return dict(status="CHECKED_IN", checkedAt=millis(at))

    def check_in_manual(self, token, registration_id):
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            regs = self.t("registration")
            event_id = conn.scalar(select(regs.c.event_id).where(regs.c.registration_id == registration_id))
            require(event_id, "找不到報名紀錄", 404)
            event = self.event_locked(conn, event_id)
            require(self.has_access(conn, user, event), "找不到報名紀錄", 404)
            require(user["user_id"] in self.host_ids(conn, event), "你沒有此活動的管理權限", 403)
            self.require_check_in_open(event)
            row = conn.execute(select(regs).where(regs.c.registration_id == registration_id).with_for_update()).mappings().one()
            require(row["status"] == "APPROVED", "只有已核准的參與者可以簽到")
            require(not self.existing_check_in(conn, event_id, row["user_id"]), "這位參與者已完成簽到", 409)
            at = now()
            conn.execute(self.t("check_in").insert().values(checkin_id=uid(), registration_id=registration_id, operator_id=user["user_id"], method="MANUAL", checked_at=at))
            conn.execute(self.t("audit_log").insert().values(log_id=uid(), actor_id=user["user_id"], target_type="REGISTRATION", target_id=registration_id,
                         action="MANUAL_CHECK_IN", occurred_at=at, outcome="SUCCESS"))
            return millis(at)

    def share_ready_registration(self, conn, event_id, user_id):
        # FR-055: an approved registration that was checked in.
        regs, checks = self.t("registration"), self.t("check_in")
        return conn.execute(select(checks.c.checkin_id).join(regs, checks.c.registration_id == regs.c.registration_id).where(
            regs.c.event_id == event_id, regs.c.user_id == user_id, regs.c.status == "APPROVED").limit(1)).scalar()

    def create_share(self, token, event_id, values):
        data = share_values(values)
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            event = self.event_locked(conn, event_id)
            require(self.has_access(conn, user, event), "找不到活動", 404)
            require(event_status(event) == "ENDED", "活動結束後才能發表評價")
            checkin_id = self.share_ready_registration(conn, event_id, user["user_id"])
            require(checkin_id, "只有已核准並完成簽到的參與者可以發表評價", 403)
            reviews = self.t("review")
            mine = conn.execute(select(reviews.c.delete_source).where(reviews.c.event_id == event_id, reviews.c.author_id == user["user_id"])).scalars().all()
            # Self-deleted posts may be re-posted; an Admin deletion blocks it (FR-056).
            require("ADMIN" not in mine, "你在這場活動的評價已被管理員刪除，不能再發表", 403)
            require("NONE" not in mine, "你已經發表過這場活動的評價，可以直接修改", 409)
            review_id = uid()
            conn.execute(reviews.insert().values(review_id=review_id, event_id=event_id, author_id=user["user_id"], checkin_id=checkin_id,
                         rating=data["rating"], text=data["text"], delete_source="NONE", created_at=now()))
            return review_id

    def own_share(self, conn, user, review_id):
        reviews = self.t("review")
        row = conn.execute(select(reviews).where(reviews.c.review_id == review_id)).mappings().first()
        require(row, "找不到這篇評價", 404)
        require(row["author_id"] == user["user_id"], "只能修改或刪除自己的評價", 403)
        event = self.event_locked(conn, row["event_id"])
        require(event["status"] != "TAKEN_DOWN", "活動已下架，評價無法修改")
        row = conn.execute(select(reviews).where(reviews.c.review_id == review_id).with_for_update()).mappings().one()
        require(row["delete_source"] == "NONE", "這篇評價已刪除", 409)
        return reviews

    def update_share(self, token, review_id, values):
        data = share_values(values)
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            reviews = self.own_share(conn, user, review_id)
            conn.execute(reviews.update().where(reviews.c.review_id == review_id).values(**data, updated_at=now()))

    def delete_share(self, token, review_id):
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            reviews = self.own_share(conn, user, review_id)
            conn.execute(reviews.update().where(reviews.c.review_id == review_id).values(
                delete_source="SELF", deleted_by=user["user_id"], deleted_at=now()))

    def board(self, token):
        with self.db.engine.connect() as conn:
            user = self.current(conn, token)
            user_id = user["user_id"] if user else ""
            reviews, events, users = self.t("review"), self.t("event"), self.t("user")
            authors, owners = users.alias("author"), users.alias("owner")
            rows = conn.execute(select(reviews, events.c.title, events.c.visibility, events.c.region, events.c.owner_id,
                                       authors.c.display_name.label("author_nickname"), owners.c.display_name.label("host_nickname"))
                                .join(events, events.c.event_id == reviews.c.event_id)
                                .join(authors, authors.c.user_id == reviews.c.author_id)
                                .join(owners, owners.c.user_id == events.c.owner_id)
                                .where(reviews.c.delete_source == "NONE", events.c.deleted_at.is_(None), events.c.published_at.is_not(None),
                                       events.c.status != "TAKEN_DOWN")
                                .order_by(reviews.c.created_at.desc(), reviews.c.review_id)).mappings().all()
            shares = []
            for r in rows:
                public = r["visibility"] == "PUBLIC"
                # FR-058: restricted events show only title, host, post and rating.
                # The event description stays on the event page; only public events link there.
                event = dict(id=r["event_id"] if public else None, title=r["title"], hostNickname=r["host_nickname"], hostId=r["owner_id"],
                             visibility=r["visibility"], region=r["region"] if public else None)
                shares.append(dict(id=r["review_id"], event=event, authorNickname=r["author_nickname"], rating=r["rating"], text=r["text"],
                                   createdAt=millis(r["created_at"]), updatedAt=millis(r["updated_at"]), mine=r["author_id"] == user_id))
            eligible = []
            if user and user["email_verified_at"]:
                regs, checks = self.t("registration"), self.t("check_in")
                done = select(reviews.c.review_id).where(reviews.c.event_id == events.c.event_id, reviews.c.author_id == user_id,
                                                         reviews.c.delete_source.in_(("NONE", "ADMIN"))).exists()
                candidates = conn.execute(select(events).distinct().join(regs, regs.c.event_id == events.c.event_id)
                                          .join(checks, checks.c.registration_id == regs.c.registration_id)
                                          .where(regs.c.user_id == user_id, regs.c.status == "APPROVED", events.c.deleted_at.is_(None), ~done)).mappings().all()
                eligible = [dict(eventId=e["event_id"], title=e["title"]) for e in candidates if event_status(e) == "ENDED"]
            return dict(shares=shares, eligible=sorted(eligible, key=lambda e: e["title"]))

    def repeat_event(self, token, event_id):
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            event = self.event_locked(conn, event_id)
            require(self.has_access(conn, user, event), "找不到活動", 404)
            # Successor Owners keep this right (PRD), unlike invitations and code changes.
            require(user["user_id"] == event["owner_id"], "只有現任主辦可以再辦一次", 403)
            require(event["published_at"], "草稿不能再辦一次，請直接編輯")
            events, cats, links, orgs, invitations = [self.t(t) for t in ("event", "category", "event_category", "event_organizer", "invitation")]
            new_id = uid()
            # F19: settings only; times, room code, registrations, check-ins and reviews start fresh.
            conn.execute(events.insert().values(event_id=new_id, created_by=user["user_id"], owner_id=user["user_id"], source_event_id=event_id,
                         title=event["title"], description=event["description"], region=event["region"], location=event["location"],
                         event_type=event["event_type"], visibility=event["visibility"], approval_mode=event["approval_mode"], capacity=event["capacity"]))
            active = conn.scalars(select(links.c.category_id).join(cats, cats.c.category_id == links.c.category_id)
                                  .where(links.c.event_id == event_id, cats.c.is_active.is_(True))).all()
            if active:
                conn.execute(links.insert(), [dict(event_id=new_id, category_id=c) for c in active])
            users = self.t("user")
            team = conn.scalars(select(orgs.c.user_id).where(orgs.c.event_id == event_id, orgs.c.removed_at.is_(None))).all()
            listed = conn.scalars(select(invitations.c.invitee_id).where(invitations.c.event_id == event_id, invitations.c.status != "REVOKED")).all()
            # Only accounts that could be appointed or invited today are copied (active and verified).
            usable = set(conn.scalars(select(users.c.user_id).where(users.c.user_id.in_({*team, *listed}),
                         users.c.account_status == "ACTIVE", users.c.email_verified_at.is_not(None))).all())
            # The rerunning Owner leads the new team, so it stays one Owner plus at most four co-hosts (FR-020).
            cohosts = [c for c in team if c != user["user_id"] and c in usable]
            for cohost in cohosts:
                conn.execute(orgs.insert().values(organizer_id=uid(), event_id=new_id, user_id=cohost, assigned_by=user["user_id"], assigned_at=now()))
            if event["visibility"] == "INVITATION_ONLY":
                hosts = {user["user_id"], *cohosts}
                # FR-025: everyone still on the list, including those who declined, gets a fresh invitation to answer.
                invitees = {i for i in listed if i not in hosts and i in usable}
                for invitee in sorted(invitees):
                    conn.execute(invitations.insert().values(invitation_id=uid(), event_id=new_id, invitee_id=invitee, issued_by=user["user_id"],
                                 token_hash=digest(secrets.token_urlsafe(32)), status="ISSUED", issued_at=now()))
            return new_id

    def seat_status(self, conn, event):
        # Invitation-only events have no capacity and no waitlist (FR-042).
        if event["capacity"] is None or self.approved_count(conn, event["event_id"]) + self.reserved_count(conn, event["event_id"]) < event["capacity"]:
            return "APPROVED"
        return "WAITLISTED"

    def approved_count(self, conn, event_id):
        table = self.t("registration")
        return conn.scalar(select(func.count()).select_from(table).where(table.c.event_id == event_id, table.c.status == "APPROVED"))

    def reserved_count(self, conn, event_id):
        table = self.t("waitlist_offer")
        return conn.scalar(select(func.count()).select_from(table).where(table.c.event_id == event_id,
                           table.c.resolved_at.is_(None), table.c.expires_at > now()))

    def notify(self, conn, user_id, event_id, title, body, source):
        conn.execute(self.t("notification").insert().values(notification_id=uid(), user_id=user_id, event_id=event_id,
                     title=title, body=body, source_event_key=source, created_at=now()))

    def save_event(self, token, values, publish, event_id=None, version=None):
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            existing = self.event_locked(conn, event_id) if event_id else None
            cats, links = self.t("category"), self.t("event_category")
            allowed = conn.scalars(select(cats.c.category_id).where(cats.c.is_active.is_(True)).with_for_update()).all()
            if existing:
                require(self.has_access(conn, user, existing), "找不到活動", 404)
                require(user["user_id"] in self.host_ids(conn, existing), "你沒有此活動的管理權限", 403)
                require(existing["status"] != "TAKEN_DOWN", "已下架活動不能編輯或發布", 409)
                require(not existing["published_at"] or can_review(existing), "已超過可編輯時間或活動無法編輯")
                # Optimistic lock: a host who saves a copy loaded before someone else's save must reload first,
                # so a stale form cannot quietly put back what the other host changed.
                # fields.version tells the editor to offer reloading the latest content.
                if version is None:
                    raise Problem("活動內容可能已更新，請重新整理頁面後再儲存。", 409, {"version": "missing"})
                if version != existing["version"]:
                    raise Problem("活動已被其他主辦成員修改，請重新確認後再儲存。", 409, {"version": "stale"})
                # Already published, unchanged inactive categories may be retained.
                if existing["published_at"]:
                    allowed += conn.scalars(select(links.c.category_id).where(links.c.event_id == event_id)).all()
            data, categories = event_values(values, publish or bool(existing and existing["published_at"]), allowed)
            table = self.t("event")
            if existing and existing["published_at"]:
                for key in ("start_at", "end_at", "registration_start_at", "approval_mode", "visibility"):
                    require(data[key] == existing[key], "發布後不得變更活動時間、報名開始、存取模式與審核方式")
                if data["registration_end_at"] != existing["registration_end_at"]:
                    require(user["user_id"] == existing["owner_id"] == existing["created_by"] and event_status(existing) == "OPEN"
                            and data["registration_end_at"] > existing["registration_end_at"], "僅主辦可在報名中延後截止，不得縮短")
                self.settle_event(conn, existing)  # An offer that just expired no longer holds a seat (BR-022).
                require(data["capacity"] is None or data["capacity"] >= self.approved_count(conn, event_id) + self.reserved_count(conn, event_id), "人數上限不可低於已核准與保留名額")
                if any(data[k] != existing[k] for k in ("location", "region")):
                    registrations = self.t("registration")
                    source = uid()
                    for recipient in conn.scalars(select(registrations.c.user_id).where(registrations.c.event_id == event_id, registrations.c.status.in_(ACTIVE))):
                        self.notify(conn, recipient, event_id, "活動地點更新", f"{data['title']}：{data['region']} {data['location']}", source)
            elif publish:
                require(data["registration_end_at"] > now(), "報名截止已過，請更新日期後再發布")
                data.update(published_at=now(), status="SCHEDULED")
            if existing:
                conn.execute(table.update().where(table.c.event_id == event_id).values(**data, version=existing["version"] + 1))
                conn.execute(links.delete().where(links.c.event_id == event_id))
            else:
                event_id = uid()
                conn.execute(table.insert().values(**data, event_id=event_id, owner_id=user["user_id"], created_by=user["user_id"]))
            if categories:
                conn.execute(links.insert(), [dict(event_id=event_id, category_id=c) for c in categories])
            if existing and existing["published_at"] and data["capacity"] != existing["capacity"]:
                # A raised capacity frees seats for the waitlist (FR-037).
                self.promote(conn, conn.execute(select(table).where(table.c.event_id == event_id)).mappings().one())
            code_taken = self.sync_room_code(conn, user, event_id, existing, data["visibility"], values.roomCode.strip(), publish)
            if publish and not (existing and existing["published_at"]):
                invitations = self.t("invitation")
                if data["visibility"] == "INVITATION_ONLY":
                    # Invitees added to the draft only hear about it now.
                    for row in conn.execute(select(invitations).where(invitations.c.event_id == event_id, invitations.c.status == "ISSUED")).mappings().all():
                        self.notify_invited(conn, row["invitation_id"], row["invitee_id"], dict(event_id=event_id, title=data["title"]))
                else:
                    # A draft that left Invitation-only drops its unannounced list, so no one skips the room code or
                    # sees an invitation to a public event. Invitees were never told, so nobody is notified.
                    conn.execute(invitations.update().where(invitations.c.event_id == event_id, invitations.c.status.in_(LIVE_INVITATION))
                                 .values(status="REVOKED", revoked_at=now()))
            return dict(id=event_id, roomCodeTaken=code_taken, version=existing["version"] + 1 if existing else 1)

    def apply(self, token, event_id):
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            event = self.event_locked(conn, event_id)
            # Settle passed deadlines first: an offer that just expired must go to the next waitlisted
            # registration, not to a newcomer who arrives before the background sweep (BR-020～022).
            self.settle_event(conn, event)
            require(self.has_access(conn, user, event), "找不到活動", 404)
            require(event_status(event) == "OPEN", "目前不在報名期間")
            require(user["user_id"] not in self.host_ids(conn, event), "主辦團隊不能報名自己管理的活動", 403)
            table = self.t("registration")
            require(not conn.scalar(select(table.c.registration_id).where(table.c.event_id == event_id,
                         table.c.user_id == user["user_id"], table.c.status.in_(ACTIVE))), "你已經報名此活動", 409)
            invitation_id = None
            if event["visibility"] == "INVITATION_ONLY":
                # Each application uses up one accepted invitation (BR-008).
                invitations = self.t("invitation")
                invitation_id = conn.scalar(select(invitations.c.invitation_id).where(invitations.c.event_id == event_id, invitations.c.invitee_id == user["user_id"],
                                            invitations.c.status == "ACCEPTED", ~select(table.c.registration_id).where(table.c.invitation_id == invitations.c.invitation_id).exists()).limit(1))
                require(invitation_id, "請先取得並同意有效的活動邀請", 403)
            status = "PENDING" if event["approval_mode"] == "MANUAL" else self.seat_status(conn, event)
            registration_id = uid()
            conn.execute(table.insert().values(registration_id=registration_id, event_id=event_id, user_id=user["user_id"], invitation_id=invitation_id, status=status, registered_at=now()))
            title = {"PENDING": "已送出報名", "APPROVED": "報名已核准", "WAITLISTED": "已加入候補"}[status]
            self.notify(conn, user["user_id"], event_id, title, f"{event['title']}：{title}。", registration_id)
            self.notify(conn, event["owner_id"], event_id, "收到新的報名", f"{user['display_name']} 已報名「{event['title']}」。", registration_id)
            return dict(id=registration_id, status=status)

    def review(self, token, registration_id, decision, reason):
        require(decision in ("APPROVED", "REJECTED"), "不支援的審核結果", 422)
        if decision == "REJECTED" and (message := text_error(reason, 1, 500, True)):
            raise Problem(message, 422, {"reason": message})
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            table = self.t("registration")
            event_id = conn.scalar(select(table.c.event_id).where(table.c.registration_id == registration_id))
            require(event_id, "找不到報名紀錄", 404)
            event = self.event_locked(conn, event_id)
            self.settle_event(conn, event)  # Same as apply(): expired offers pass to the waitlist before this review takes a seat.
            require(self.has_access(conn, user, event), "找不到報名紀錄", 404)
            require(user["user_id"] in self.host_ids(conn, event), "你沒有此活動的管理權限", 403)
            require(can_review(event), "簽到已開啟或活動無法審核")
            row = conn.execute(select(table).where(table.c.registration_id == registration_id).with_for_update()).mappings().one()
            require(row["status"] == "PENDING", "這筆申請已經處理", 409)
            status = decision if decision == "REJECTED" else self.seat_status(conn, event)
            reason = clean(reason) if status == "REJECTED" else ""
            conn.execute(table.update().where(table.c.registration_id == registration_id).values(status=status, reason=reason, reviewed_by=user["user_id"], reviewed_at=now()))
            title = {"APPROVED": "報名已核准", "REJECTED": "報名未通過", "WAITLISTED": "審核通過，已加入候補"}[status]
            self.notify(conn, row["user_id"], event_id, title, f"{event['title']}：{reason or title}。", f"review:{registration_id}")
            return status

    def mark_read(self, token, notification_id=None):
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            table = self.t("notification")
            query = table.update().where(table.c.user_id == user["user_id"], table.c.read_at.is_(None))
            if notification_id:
                query = query.where(table.c.notification_id == notification_id)
            conn.execute(query.values(read_at=now()))

    def notifications(self, token):
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            return dict(userId=user["user_id"], notifications=self.own_notifications(conn, user["user_id"]))

    def own_notifications(self, conn, user_id):
        notes = self.t("notification")
        rows = conn.execute(select(notes).where(notes.c.user_id == user_id).order_by(notes.c.created_at.desc(), notes.c.notification_id)).mappings().all()
        extra = self.poll_note_fields(conn, rows)
        return [dict(**extra.get(n["notification_id"], {}), id=n["notification_id"], userId=n["user_id"], eventId=n["event_id"], announcementId=n["announcement_id"], title=n["title"], body=n["body"],
                     invitationId=n["source_event_key"].removeprefix("invitation:") if n["source_event_key"].startswith("invitation:") else None,
                     offerId=n["source_event_key"].removeprefix("offer:") if n["source_event_key"].startswith("offer:") else None,
                     createdAt=millis(n["created_at"]), readAt=millis(n["read_at"])) for n in rows]

    def public_user(self, user, private=False, self_view=False):
        result = dict(id=user["user_id"], nickname=user["display_name"], bio=user["bio"] or "", city=user["city"] or "", tint="sage")
        if private or self_view:
            result.update(name=user["real_name"], email=user["email"], gender=user["gender"])
        if self_view:
            result.update(birthday=user["birth_date"].isoformat(), verified=bool(user["email_verified_at"]), active=user["account_status"] == "ACTIVE", role=user["platform_role"])
        return result

    def snapshot(self, token):
        # Passed deadlines are applied first, so nobody sees an expired request or offer as still open.
        self.sweep()
        # Consistent snapshot prevents mismatched counts/rows if a review commits mid-read.
        with self.db.engine.connect().execution_options(isolation_level="REPEATABLE READ") as conn:
            with conn.begin():
                return self._snapshot(conn, token)

    def _snapshot(self, conn, token):
        user = self.current(conn, token)
        user_id = user["user_id"] if user else ""
        events, orgs, cats, regs, users, notes = [self.t(t) for t in ("event", "event_organizer", "event_category", "registration", "user", "notification")]
        managed = set(conn.scalars(select(events.c.event_id).where(events.c.owner_id == user_id)).all())
        managed.update(conn.scalars(select(orgs.c.event_id).where(orgs.c.user_id == user_id, orgs.c.removed_at.is_(None))).all())
        # Drafts handed to a successor stay listed for their creator, who may only delete them (FR-019).
        handed_over = set(conn.scalars(select(events.c.event_id).where(events.c.created_by == user_id, events.c.published_at.is_(None),
                                                                        events.c.deleted_at.is_(None))).all()) - managed
        listed = managed | handed_over
        codes, access = self.t("room_code"), self.t("room_access")
        # Read-only history: registrations that closed or were rejected stay listed (FR-038).
        history = conn.execute(select(regs.c.event_id, regs.c.status, regs.c.closed_result).where(
            regs.c.user_id == user_id, or_(regs.c.status.in_(ACTIVE), regs.c.status == "REJECTED",
                                          regs.c.closed_result.in_(HISTORY_RESULTS)))).all()
        participant_access = {r.event_id for r in history if r.status in ACTIVE or r.closed_result == EVENT_CANCELLED}
        room_access = set(conn.scalars(select(codes.c.event_id).join(access, access.c.code == codes.c.code).where(
            access.c.user_id == user_id, codes.c.retired_at.is_(None), codes.c.event_id.is_not(None))))
        invitations = self.t("invitation")
        # Invitations grant visibility only on Invitation-only events; Private Room still needs its code.
        invited = set(conn.scalars(select(invitations.c.event_id).join(events, events.c.event_id == invitations.c.event_id).where(
            invitations.c.invitee_id == user_id, invitations.c.status.in_(LIVE_INVITATION), events.c.visibility == "INVITATION_ONLY")))
        rooms = {r.event_id for r in history} | room_access | invited
        visible = conn.execute(select(events).where(events.c.deleted_at.is_(None), or_(
            and_(events.c.visibility == "PUBLIC", events.c.published_at.is_not(None), events.c.status != "TAKEN_DOWN"),
            and_(events.c.visibility != "PUBLIC", events.c.published_at.is_not(None), events.c.status != "TAKEN_DOWN", events.c.event_id.in_(rooms)),
            events.c.event_id.in_(listed)))).mappings().all()
        room_codes = dict(conn.execute(select(codes.c.event_id, codes.c.code).where(codes.c.event_id.in_(managed), codes.c.retired_at.is_(None))).all())
        event_ids = [e["event_id"] for e in visible]
        favoritable = {e["event_id"] for e in visible if user and user["email_verified_at"]
                       and e["published_at"] and e["status"] != "TAKEN_DOWN" and (
                           e["visibility"] == "PUBLIC" or e["event_id"] in managed or e["event_id"] in participant_access
                           or e["event_id"] in (invited if e["visibility"] == "INVITATION_ONLY" else room_access))}
        favorites = self.t("favorite")
        favorite_ids = set(conn.scalars(select(favorites.c.event_id).where(
            favorites.c.user_id == user_id, favorites.c.event_id.in_(favoritable)))) if favoritable else set()
        links = conn.execute(select(cats).where(cats.c.event_id.in_(event_ids))).mappings().all()
        teams = conn.execute(select(orgs).where(orgs.c.event_id.in_(event_ids), orgs.c.removed_at.is_(None))).mappings().all()
        counts = dict(conn.execute(select(regs.c.event_id, func.count()).where(regs.c.event_id.in_(event_ids), regs.c.status == "APPROVED").group_by(regs.c.event_id)).all())
        own_rows = conn.execute(select(regs).where(regs.c.event_id.in_(event_ids), or_(regs.c.user_id == user_id, regs.c.event_id.in_(managed)))).mappings().all() if user else []
        check_ins = self.t("check_in")
        checked = {c["registration_id"]: c for c in conn.execute(select(check_ins).where(
            check_ins.c.registration_id.in_([r["registration_id"] for r in own_rows]))).mappings().all()}
        waiting = conn.execute(select(regs.c.registration_id, regs.c.event_id).where(regs.c.event_id.in_(event_ids), regs.c.status == "WAITLISTED")
                               .order_by(regs.c.registered_at, regs.c.registration_id)).all()
        ranks, seen = {}, {}
        for rid, eid in waiting:
            seen[eid] = seen.get(eid, 0) + 1
            ranks[rid] = seen[eid]
        private_ids = {r["user_id"] for r in own_rows if r["event_id"] in managed}
        # The invitee's own rows stay readable after decline or revoke: the notification still points at them.
        invitation_rows = conn.execute(select(invitations).join(events, events.c.event_id == invitations.c.event_id).where(or_(
            invitations.c.event_id.in_(managed), and_(invitations.c.invitee_id == user_id, events.c.published_at.is_not(None),
                                                       events.c.visibility == "INVITATION_ONLY"))).order_by(
            invitations.c.issued_at, invitations.c.invitation_id)).mappings().all() if user else []
        used = set(conn.scalars(select(regs.c.invitation_id).where(regs.c.invitation_id.in_([i["invitation_id"] for i in invitation_rows]))).all())
        needed = {e["owner_id"] for e in visible} | {r["user_id"] for r in own_rows} | {user_id} | {i["invitee_id"] for i in invitation_rows}
        user_rows = conn.execute(select(users).where(users.c.user_id.in_(needed))).mappings().all()
        cancel_requests = self.t("cancellation_request")
        request_rows = conn.execute(select(cancel_requests).where(cancel_requests.c.registration_id.in_(
            [r["registration_id"] for r in own_rows]))).mappings().all()
        waitlist_offers = self.t("waitlist_offer")
        offer_rows = conn.execute(select(waitlist_offers).where(waitlist_offers.c.event_id.in_(event_ids), or_(
            waitlist_offers.c.invitee_id == user_id, waitlist_offers.c.event_id.in_(managed)))).mappings().all() if user else []
        notifications = conn.execute(select(notes).where(notes.c.user_id == user_id).order_by(notes.c.created_at.desc(), notes.c.notification_id)).mappings().all() if user else []
        poll_extra = self.poll_note_fields(conn, notifications)
        return dict(
            options=self.option_rows(conn),
            source="api", serverTime=millis(now()), user=self.public_user(user, self_view=True) if user else None,
            users=[self.public_user(u, private=u["user_id"] in private_ids) for u in user_rows],
            events=[dict(id=e["event_id"], ownerId=e["owner_id"],
                         canAnnounce=e["event_id"] in managed and self.announcement_open(e), canFavorite=e["event_id"] in favoritable,
                         isFavorite=e["event_id"] in favorite_ids, title=e["title"], description=e["description"] or "",
                         region=e["region"] or "", location=e["location"] or "", type=e["event_type"] or "",
                         approvalMode=e["approval_mode"] or "", visibility=e["visibility"], capacity=e["capacity"],
                         publishedAt=millis(e["published_at"]), startAt=millis(e["start_at"]), endAt=millis(e["end_at"]),
                         regStartAt=millis(e["registration_start_at"]), regEndAt=millis(e["registration_end_at"]),
                         registrationClosedEarlyAt=millis(e["registration_closed_early_at"]), status=event_status(e),
                         cancelledAt=millis(e["cancelled_at"]), cancelReason=e["cancel_reason"] or "", approvedCount=counts.get(e["event_id"], 0),
                         roomCode=room_codes.get(e["event_id"], ""), createdBy=e["created_by"] if e["event_id"] in listed else None,
                         sourcePollId=e["source_poll_id"] if e["event_id"] in managed else None,
                         version=e["version"] if e["event_id"] in managed else None,
                         categories=[c["category_id"] for c in links if c["event_id"] == e["event_id"]],
                         cohostIds=[o["user_id"] for o in teams if o["event_id"] == e["event_id"]],
                         art={"sea": "sea", "workshop": "camp", "hike": "hike", "books": "books", "games": "games", "talk": "talk"}.get(e["event_id"], "custom"), subtitle="") for e in visible],
            registrations=[dict(id=r["registration_id"], eventId=r["event_id"], userId=r["user_id"], status=r["status"], closedAt=millis(r["closed_at"]), closedResult=r["closed_result"],
                                appliedAt=millis(r["registered_at"]), reviewedAt=millis(r["reviewed_at"]), reason=r["reason"] or "", rank=ranks.get(r["registration_id"]),
                                checkedInAt=millis(checked[r["registration_id"]]["checked_at"]) if r["registration_id"] in checked else None,
                                checkInMethod=checked[r["registration_id"]]["method"] if r["registration_id"] in checked else None) for r in own_rows],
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
