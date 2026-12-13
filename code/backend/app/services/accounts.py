from datetime import timedelta
import secrets

from ..domain import Problem, email, password_error, registration_values, require
from .credentials import DUMMY_HASH, digest, hasher, password_matches, uid


class AccountWorkflows:
    def current(self, conn, token, required=False, verified=False, lock=True):
        user = None
        if token:
            user = self.accounts.active_session_user(conn, digest(token), self._now())
            if user and verified and lock:
                # Lock only the account, not the joined session: suspension also
                # revokes sessions, so locking session first creates a lock cycle.
                user = self.accounts.lock_active_user(conn, user["user_id"])
        if required or verified:
            require(user is not None, "請先登入", 401)
        if verified:
            require(user["email_verified_at"] is not None, "請先完成 Email 驗證", 403)
        return user

    def session(self, conn, user_id):
        token = secrets.token_urlsafe(32)
        self.accounts.create_session(conn, digest(token), user_id, self._now(), self._now() + timedelta(days=7))
        return token

    def rate(self, key, maximum=60, seconds=60):
        key = digest(key)
        with self.db.engine.begin() as conn:
            self.accounts.ensure_rate_limit(conn, key, self._now() + timedelta(seconds=seconds))
            row = self.accounts.lock_rate_limit(conn, key)
            expired = row["expires_at"] <= self._now()
            count = 1 if expired else row["attempts"] + 1
            allowed = count <= maximum
            self.accounts.update_rate_limit(conn, key, count,
                                            self._now() + timedelta(seconds=seconds) if expired else row["expires_at"])
        return allowed

    def queue(self, conn, address, subject, body):
        self.notices.queue_mail(conn, uid(), address, subject, body, self._now())

    def issue(self, conn, user, purpose):
        token = secrets.token_urlsafe(32)
        expires = self._now() + timedelta(minutes=30)
        if purpose == "VERIFY":
            self.accounts.expire_verifications(conn, user["user_id"], "REGISTRATION", self._now())
            self.accounts.create_registration_verification(conn, uid(), user["user_id"], user["email"],
                                                           digest(token), expires)
            route, subject = "verify", "驗證你的 JoinPal 電子信箱"
        else:
            self.accounts.invalidate_resets(conn, user["user_id"], self._now(), only_live=True)
            self.accounts.create_password_reset(conn, uid(), user["user_id"], user["email"],
                                                digest(token), self._now(), expires)
            route, subject = "reset", "重設你的 JoinPal 密碼"
        link = f"{self.settings.frontend_url}/#/{route}/{token}"
        self.queue(conn, user["email"], subject,
                   f"{user['display_name']}，你好：\n\n請開啟以下連結完成操作：\n{link}\n\n連結 30 分鐘內有效，且只能使用一次。\n若非本人操作，請忽略此信。")

    def register(self, values, ip="unknown"):
        self.mail_ip(ip)
        data = registration_values(values)
        data.update(user_id=uid(), password_hash=hasher.hash(values.password))
        with self.db.engine.begin() as conn:
            require(not self.accounts.user_id_by_email(conn, data["email"]),
                    "此 Email 已註冊，請登入或使用忘記密碼", 409)
            require(self.mail_address(conn, data["email"], "VERIFY"), "操作太頻繁，請稍後再試", 429)
            self.accounts.create_user(conn, data)
            self.issue(conn, data, "VERIFY")
            token = self.session(conn, data["user_id"])
        return token

    def login(self, values):
        address = email(values.email)
        require(1 <= len(values.password) <= 64, "Email 或密碼不正確", 401)
        with self.db.engine.begin() as conn:
            user = self.accounts.lock_user_by_email(conn, address)
            matches = password_matches(user["password_hash"] if user else DUMMY_HASH, values.password)
            require(matches and user is not None, "Email 或密碼不正確", 401)
            require(user["account_status"] == "ACTIVE", "帳號目前無法登入", 403)
            return self.session(conn, user["user_id"])

    def logout(self, token):
        with self.db.engine.begin() as conn:
            self.accounts.delete_session(conn, digest(token or ""))

    def request_mail(self, address, purpose, ip="unknown"):
        self.mail_ip(ip)
        address = email(address)
        with self.db.engine.begin() as conn:
            if not self.mail_address(conn, address, purpose):
                return
            user = self.accounts.lock_user_by_exact_email(conn, address)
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
        token_kind = "password_reset" if reset else "email_verification"
        with self.db.engine.begin() as conn:
            current = self.current(conn, session_token)
            # Lock the account first for a consistent order with login/resend/reset.
            user_id = self.accounts.token_user_id(conn, token_kind, digest(token))
            require(user_id, "連結無效、已使用或已過期，請重新申請")
            user = self.accounts.lock_user(conn, user_id)
            row = self.accounts.lock_token(conn, token_kind, digest(token))
            require(row and row["used_at"] is None and row["expires_at"] > self._now(),
                    "連結無效、已使用或已過期，請重新申請")
            require(reset or user["account_status"] == "ACTIVE", "帳號目前無法完成此操作", 403)
            if reset:
                require(row["target_email"].lower() == user["email"].lower(), "連結已失效，請重新申請")
                require(row["invalidated_at"] is None and user["email_verified_at"], "連結已失效，請重新申請")
                require(not password_matches(user["password_hash"], reset.password), "新密碼不能與目前密碼相同")
                self.accounts.update_user(conn, user_id, password_hash=hasher.hash(reset.password))
                self.accounts.delete_user_sessions(conn, user_id)
                self.accounts.invalidate_resets(conn, user_id, self._now())
                self.accounts.expire_verifications(conn, user_id, "EMAIL_CHANGE", self._now())
                self.queue(conn, user["email"], "你的 JoinPal 密碼已重設", "密碼已更新，先前登入已失效。若非本人操作，請立即重新設定密碼。")
            else:
                if row["purpose"] == "EMAIL_CHANGE":
                    require(row["target_email"].lower() != user["email"].lower(), "新 Email 必須與目前不同")
                    require(not self.accounts.user_id_by_email(conn, row["target_email"], excluding=user_id), "此 Email 已被使用", 409)
                    # The unique index arbitrates concurrent claims after this transactional recheck.
                    self.accounts.update_user(conn, user_id, email=row["target_email"], email_verified_at=self._now())
                    self.accounts.invalidate_resets(conn, user_id, self._now())
                    self.queue(conn, user["email"], "你的 JoinPal 登入信箱已變更", "你的登入信箱已完成變更。若非本人操作，請聯絡管理員。")
                else:
                    require(row["purpose"] == "REGISTRATION" and row["target_email"].lower() == user["email"].lower(), "連結用途不符或已失效")
                    self.accounts.update_user(conn, user_id, email_verified_at=self._now())
            self.accounts.use_token(conn, token_kind, digest(token), self._now())
            return dict(ok=True, purpose="RESET" if reset else row["purpose"],
                        sessionMatch="same" if current and current["user_id"] == user_id else "different" if current else "none")
