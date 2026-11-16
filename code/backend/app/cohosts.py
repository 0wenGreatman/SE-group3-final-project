"""Owner cohost management required by successor rights (FR-073/F11)."""
import uuid
from sqlalchemy import select
from .domain import ACTIVE, Input, StrictStr, StrictBool, require, now
from .gaps import exact_email
from .governance import retry_deadlock


class CohostInput(Input):
    userId: StrictStr
    confirmed: StrictBool


class CohostService:
    @retry_deadlock
    def cohosts(self, token, event_id):
        with self.db.engine.begin() as conn:
            actor = self.current(conn, token, verified=True)
            event = self.cohost_event(conn, actor, event_id)
            users = self.t("user")
            ids = [r["user_id"] for r in self.cohost_team(conn, event_id)]
            rows = conn.execute(select(users.c.user_id, users.c.display_name).where(users.c.user_id.in_(ids))
                                .order_by(users.c.user_id)).all()
            return dict(ownerId=event["owner_id"], members=[dict(id=r.user_id, nickname=r.display_name) for r in rows])

    def cohost_event(self, conn, actor, event_id, lock=True):
        table = self.t("event")
        event = self.event_locked(conn, event_id) if lock else conn.execute(
            select(table).where(table.c.event_id == event_id, table.c.deleted_at.is_(None))).mappings().first()
        require(event and actor["user_id"] in self.host_ids(conn, event), "找不到活動", 404)
        require(actor["user_id"] == event["owner_id"], "只有現任 Owner 可以管理共同主辦人", 403)
        require(event["status"] not in ("CANCELLED", "TAKEN_DOWN"), "活動已取消或下架，不能管理共同主辦人", 409)
        return event

    def cohost_team(self, conn, event_id):
        orgs = self.t("event_organizer")
        return conn.execute(select(orgs).where(orgs.c.event_id == event_id,
                            orgs.c.removed_at.is_(None)).order_by(orgs.c.organizer_id)).mappings().all()

    def eligible_cohost(self, conn, event, member):
        error = "找不到可任命的有效會員，請確認資格與完整 Email 或會員 ID"
        require(member and member["account_status"] == "ACTIVE" and member["email_verified_at"]
                and member["user_id"] != event["owner_id"], error, 404)
        member_id = member["user_id"]
        require(member_id not in {r["user_id"] for r in self.cohost_team(conn, event["event_id"])}, error, 404)
        regs, checks, offers = [self.t(t) for t in ("registration", "check_in", "waitlist_offer")]
        participating = conn.scalar(select(regs.c.registration_id).where(regs.c.event_id == event["event_id"],
            regs.c.user_id == member_id, regs.c.status.in_(ACTIVE), regs.c.closed_result.is_(None)).limit(1))
        checked = conn.scalar(select(checks.c.checkin_id).join(regs, regs.c.registration_id == checks.c.registration_id)
            .where(regs.c.event_id == event["event_id"], regs.c.user_id == member_id).limit(1))
        offered = conn.scalar(select(offers.c.offer_id).where(offers.c.event_id == event["event_id"],
            offers.c.invitee_id == member_id, offers.c.status == "OFFERED", offers.c.expires_at > now()).limit(1))
        require(not participating and not checked and not offered, error, 404)

    @retry_deadlock
    def preview_cohost(self, token, event_id, reference):
        require(1 <= len(reference.strip()) <= 254, "請輸入完整 Email 或會員 ID", 422)
        with self.db.engine.begin() as conn:
            actor = self.current(conn, token, verified=True)
            self.cohost_event(conn, actor, event_id, lock=False)
            require(self.rate(f"cohost-lookup:{actor['user_id']}", 30, 300), "操作太頻繁，請稍後重試", 429)
            users = self.t("user")
            value = reference.strip()
            condition = exact_email(users.c.email, value) if "@" in value else users.c.user_id.collate("utf8mb4_bin") == value
            member = conn.execute(select(users).where(condition).with_for_update()).mappings().first()
            event = self.cohost_event(conn, actor, event_id)
            self.eligible_cohost(conn, event, member)
            require(len(self.cohost_team(conn, event_id)) < 4, "最多只能有 4 位共同主辦人", 409)
            return dict(id=member["user_id"], nickname=member["display_name"])

    @retry_deadlock
    def appoint_cohost(self, token, event_id, values):
        require(values.confirmed, "請確認共同主辦人任命", 422)
        with self.db.engine.begin() as conn:
            actor = self.current(conn, token, verified=True)
            self.cohost_event(conn, actor, event_id, lock=False)
            users = self.t("user")
            # The target account is locked before the event, matching participant operations.
            member = conn.execute(select(users).where(users.c.user_id == values.userId).with_for_update()).mappings().first()
            event = self.cohost_event(conn, actor, event_id)
            self.eligible_cohost(conn, event, member)
            team = self.cohost_team(conn, event_id)
            require(len(team) < 4, "最多只能有 4 位共同主辦人", 409)
            conn.execute(self.t("event_organizer").insert().values(organizer_id=str(uuid.uuid4()), event_id=event_id,
                         user_id=member["user_id"], assigned_by=actor["user_id"], assigned_at=now()))
            self.governance_audit(conn, actor, "EVENT", event_id, "APPOINT_COHOST",
                {"cohostIds": sorted(r["user_id"] for r in team)},
                {"cohostIds": sorted([r["user_id"] for r in team] + [member["user_id"]]), "memberId": member["user_id"]}, "指定共同主辦人")
            return dict(id=member["user_id"], nickname=member["display_name"])

    @retry_deadlock
    def remove_cohost(self, token, event_id, member_id, confirmed):
        require(confirmed, "請確認移除共同主辦人", 422)
        with self.db.engine.begin() as conn:
            actor = self.current(conn, token, verified=True)
            self.cohost_event(conn, actor, event_id)
            team = self.cohost_team(conn, event_id)
            selected = next((r for r in team if r["user_id"] == member_id), None)
            require(selected, "找不到此活動的在任共同主辦人", 404)
            orgs = self.t("event_organizer")
            conn.execute(orgs.update().where(orgs.c.organizer_id == selected["organizer_id"]).values(removed_at=now()))
            self.governance_audit(conn, actor, "EVENT", event_id, "REMOVE_COHOST",
                {"cohostIds": sorted(r["user_id"] for r in team)},
                {"cohostIds": sorted(r["user_id"] for r in team if r["user_id"] != member_id), "memberId": member_id}, "移除共同主辦人")
