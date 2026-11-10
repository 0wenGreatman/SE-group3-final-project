"""Self-service profile and account changes; public projections live in Service."""
import secrets
from datetime import timedelta
from sqlalchemy import select, func
from .domain import REGIONS, Problem, require, text_error, clean, email, now


class AccountService:
    def update_profile(self, token, values):
        fields, errors = {}, {}
        for key, column, minimum, maximum in (("nickname", "display_name", 1, 30), ("bio", "bio", 0, 100)):
            if key not in values.model_fields_set:
                continue
            value = getattr(values, key)
            if value is None and key == "nickname":
                errors[key] = "公開暱稱不能清空"
            elif message := text_error(value or "", minimum, maximum, key == "bio"):
                errors[key] = message
            else:
                fields[column] = clean(value or "") or None
        if "city" in values.model_fields_set:
            city = clean(values.city or "")
            if city and city not in REGIONS:
                errors["city"] = "請選擇有效的所在地"
            fields["city"] = city or None
        if errors:
            raise Problem(next(iter(errors.values())), 422, errors)
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            if fields:
                users = self.t("user")
                conn.execute(users.update().where(users.c.user_id == user["user_id"]).values(**fields))

    def update_name(self, token, values):
        if message := text_error(values.name, 1, 50):
            raise Problem(message, 422, {"name": message})
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            users = self.t("user")
            conn.execute(users.update().where(users.c.user_id == user["user_id"]).values(real_name=clean(values.name)))

    def request_email_change(self, token, values, ip="unknown"):
        from .service import password_matches, digest, uid
        address = email(values.email)
        with self.db.engine.begin() as conn:
            current = self.current(conn, token, verified=True)
            self.mail_ip(ip)
            require(self.rate(f"email-change:{current['user_id']}", 10, 300), "操作太頻繁，請稍後再試", 429)
            users, links = self.t("user"), self.t("email_verification")
            user = conn.execute(select(users).where(users.c.user_id == current["user_id"]).with_for_update()).mappings().one()
            require(1 <= len(values.password) <= 64 and password_matches(user["password_hash"], values.password), "目前密碼不正確", 403)
            require(address.lower() != user["email"].lower(), "新 Email 必須與目前不同", 422)
            require(not conn.scalar(select(users.c.user_id).where(func.lower(users.c.email) == address.lower())), "此 Email 已被使用", 409)
            conn.execute(links.update().where(links.c.user_id == user["user_id"], links.c.purpose == "EMAIL_CHANGE", links.c.used_at.is_(None)).values(expires_at=now()))
            raw = secrets.token_urlsafe(32)
            conn.execute(links.insert().values(verification_id=uid(), user_id=user["user_id"], target_email=address,
                         purpose="EMAIL_CHANGE", token_hash=digest(raw), expires_at=now() + timedelta(minutes=30)))
            self.queue(conn, address, "驗證新的 JoinPal 電子信箱", f"請在 30 分鐘內確認新信箱：\n{self.settings.frontend_url}/#/verify/{raw}\n完成前仍使用原信箱登入。")

    def profile(self, user_id):
        with self.db.engine.connect() as conn:
            users = self.t("user")
            user = conn.execute(select(users).where(users.c.user_id == user_id, users.c.account_status == "ACTIVE")).mappings().first()
            require(user, "找不到會員", 404)
            return self.public_user(user)
