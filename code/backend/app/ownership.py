"""Owner nomination, consent and transfer, independently of event availability."""

import uuid
from typing import Literal

from sqlalchemy import select

from .domain import ACTIVE, Input, StrictBool, StrictStr, event_status, millis, now, require
from .governance import GovernanceInput, retry_deadlock

OPEN_NOMINATIONS = ("PENDING", "ACCEPTED")


class NominationInput(GovernanceInput):
    successorId: StrictStr
    basis: Literal["OWNER_SUSPENDED", "OWNER_CONSENT", "OTHER_VERIFIABLE"]


class NominationResponseInput(Input):
    accept: StrictBool


class TransferInput(Input):
    nominationId: StrictStr
    confirmed: StrictBool


def nomination_details(row):
    return dict(id=row["nomination_id"], eventId=row["event_id"], status=row["status"],
                createdAt=millis(row["created_at"]), respondedAt=millis(row["responded_at"]))


def admin_nomination_details(row, nickname):
    return dict(**nomination_details(row), candidateId=row["candidate_id"], candidateNickname=nickname,
                basis=row["basis"], reason=row["reason"])


class OwnershipService:
    def succession_candidates(self, event, cohost_ids):
        users, regs, checks, offers = (self.t(name) for name in ("user", "registration", "check_in", "waitlist_offer"))
        event_id = event["event_id"]
        attending = select(regs.c.registration_id).where(
            regs.c.event_id == event_id, regs.c.user_id == users.c.user_id,
            regs.c.status.in_(ACTIVE), regs.c.closed_result.is_(None),
        ).exists()
        checked_in = select(checks.c.checkin_id).join(regs, regs.c.registration_id == checks.c.registration_id).where(
            regs.c.event_id == event_id, regs.c.user_id == users.c.user_id,
        ).exists()
        reserved = select(offers.c.offer_id).where(
            offers.c.event_id == event_id, offers.c.invitee_id == users.c.user_id,
            offers.c.status == "OFFERED", offers.c.expires_at > now(),
        ).exists()
        stmt = select(users.c.user_id, users.c.display_name).where(
            users.c.user_id != event["owner_id"], users.c.account_status == "ACTIVE",
            users.c.email_verified_at.is_not(None), ~attending, ~checked_in, ~reserved,
        )
        return stmt.where(users.c.user_id.in_(cohost_ids)) if cohost_ids else stmt

    def ownership_admin_details(self, conn, event):
        users, nominations = self.t("user"), self.t("ownership_nomination")
        cohosts = {row["user_id"] for row in self.cohost_team(conn, event["event_id"])}
        candidates = conn.execute(self.succession_candidates(event, cohosts)
                                  .order_by(users.c.display_name, users.c.user_id)).all()
        rows = conn.execute(select(nominations, users.c.display_name.label("nickname")).join(
            users, users.c.user_id == nominations.c.candidate_id,
        ).where(nominations.c.event_id == event["event_id"])
            .order_by(nominations.c.created_at.desc(), nominations.c.nomination_id)).mappings().all()
        return dict(hasCohosts=bool(cohosts), successors=[dict(id=row.user_id, nickname=row.display_name) for row in candidates],
                    nominations=[admin_nomination_details(row, row["nickname"]) for row in rows])

    def require_succession_basis(self, conn, event, basis):
        if basis == "OWNER_SUSPENDED":
            owner = self.governance_user(conn, event["owner_id"], lock=True)
            require(owner and owner["account_status"] == "SUSPENDED", "現任主辦未停權，請確認移轉依據", 409)

    @retry_deadlock
    def nominate_owner(self, token, event_id, values):
        reason = self.governance_reason(values)
        nominations = self.t("ownership_nomination")
        with self.db.engine.begin() as conn:
            actor = self.admin(conn, token)
            candidate = self.governance_user(conn, values.successorId, lock=True)
            event = self.event_locked(conn, event_id)
            event_id = event["event_id"]
            self.require_succession_basis(conn, event, values.basis)
            cohosts = {row["user_id"] for row in self.cohost_team(conn, event_id)}
            eligible = candidate and conn.scalar(self.succession_candidates(event, cohosts)
                                                 .where(self.t("user").c.user_id == candidate["user_id"]))
            require(eligible, "候選人不符合接任資格，請重新選擇", 409)
            candidate_id = candidate["user_id"]
            existing = conn.execute(select(nominations).where(
                nominations.c.event_id == event_id, nominations.c.current_owner == event["owner_id"],
                nominations.c.candidate_id == candidate_id, nominations.c.status.in_(OPEN_NOMINATIONS),
            )).mappings().first()
            if existing:
                same_nomination = (existing["basis"], existing["reason"], bool(existing["requires_cohost"])) == (
                    values.basis, reason, bool(cohosts))
                require(not same_nomination, "此候選人已有相同依據的接任提名", 409)
                conn.execute(nominations.update().where(nominations.c.nomination_id == existing["nomination_id"])
                             .values(status="SUPERSEDED"))
            nomination = dict(
                nomination_id=str(uuid.uuid4()), event_id=event_id, event_title=event["title"],
                current_owner=event["owner_id"], candidate_id=candidate_id, admin_id=actor["user_id"],
                basis=values.basis, reason=reason, requires_cohost=bool(cohosts),
                status="PENDING", created_at=now(), responded_at=None,
            )
            conn.execute(nominations.insert().values(**nomination))
            before = {"ownerId": event["owner_id"]}
            if existing:
                before["supersededNominationId"] = existing["nomination_id"]
            self.governance_audit(conn, actor, "EVENT", event_id, "NOMINATE_OWNER", before,
                                  {"nominationId": nomination["nomination_id"], "candidateId": candidate_id,
                                   "basis": values.basis, "status": "PENDING"}, reason)
            self.notify(conn, candidate_id, None, "主辦接任提名", "你收到接任主辦的提名，請在通知中心查看並回覆。",
                        "ownership-nomination:" + nomination["nomination_id"])
            return admin_nomination_details(nomination, candidate["display_name"])

    def own_ownership_nominations(self, token):
        nominations, events = self.t("ownership_nomination"), self.t("event")
        with self.db.engine.connect() as conn:
            user = self.current(conn, token, required=True)
            rows = conn.execute(select(nominations, events.c.deleted_at).join(events, events.c.event_id == nominations.c.event_id)
                                .where(nominations.c.candidate_id == user["user_id"])
                                .order_by(nominations.c.created_at.desc(), nominations.c.nomination_id)).mappings().all()
            return dict(userId=user["user_id"], nominations=[
                dict(**nomination_details({**row, "status": "SUPERSEDED"} if row["deleted_at"]
                                          and row["status"] in OPEN_NOMINATIONS else row), title=row["event_title"])
                for row in rows
            ])

    @retry_deadlock
    def respond_ownership_nomination(self, token, nomination_id, values):
        nominations = self.t("ownership_nomination")
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            target = select(nominations).where(nominations.c.nomination_id == nomination_id,
                                                nominations.c.candidate_id == user["user_id"])
            nomination = conn.execute(target).mappings().first()
            require(nomination, "找不到這筆接任提名", 404)
            event = self.event_locked(conn, nomination["event_id"])
            row = conn.execute(target.with_for_update()).mappings().one()
            require(row["status"] == "PENDING" and row["current_owner"] == event["owner_id"],
                    "這筆接任提名已結束，請重新整理", 409)
            status = "ACCEPTED" if values.accept else "DECLINED"
            at = now()
            conn.execute(nominations.update().where(nominations.c.nomination_id == row["nomination_id"])
                         .values(status=status, responded_at=at))
            self.governance_audit(conn, user, "EVENT", event["event_id"], "RESPOND_OWNERSHIP_NOMINATION",
                                  {"status": "PENDING"}, {"nominationId": row["nomination_id"], "status": status},
                                  "接受接任提名" if values.accept else "拒絕接任提名")
            self.notices.mark_read(conn, user["user_id"], at, source="ownership-nomination:" + row["nomination_id"])
            return dict(**nomination_details({**row, "status": status, "responded_at": at}), title=row["event_title"])

    def transfer_owner(self, token, event_id, values):
        require(values.confirmed, "請確認主辦權移轉", 422)
        with self.governance_attempt(token, event_id, "TRANSFER_OWNER", {"nominationId": values.nominationId[:36]}):
            return self._transfer_owner(token, event_id, values.nominationId)

    @retry_deadlock
    def _transfer_owner(self, token, event_id, nomination_id):
        nominations, orgs, events = (self.t(name) for name in ("ownership_nomination", "event_organizer", "event"))
        with self.db.engine.begin() as conn:
            actor = self.admin(conn, token)
            target = select(nominations).where(nominations.c.event_id == event_id, nominations.c.nomination_id == nomination_id)
            nomination = conn.execute(target).mappings().first()
            require(nomination, "找不到這筆接任提名", 404)
            candidate_id = nomination["candidate_id"]
            self.governance_user(conn, candidate_id, lock=True)
            event = self.event_locked(conn, event_id)
            event_id = event["event_id"]
            nomination = conn.execute(target.with_for_update()).mappings().one()
            require(nomination["status"] == "ACCEPTED" and nomination["current_owner"] == event["owner_id"],
                    "候選人尚未同意，或原主辦身分已變更", 409)
            self.require_succession_basis(conn, event, nomination["basis"])
            team = self.cohost_team(conn, event_id)
            cohosts = {row["user_id"] for row in team}
            require(len(team) == len(cohosts) and len(team) <= 4, "主辦團隊資料不符合人數或唯一性限制", 409)
            require(bool(cohosts) == bool(nomination["requires_cohost"]) and
                    conn.scalar(self.succession_candidates(event, cohosts).where(self.t("user").c.user_id == candidate_id)),
                    "候選人資格已變更，請重新確認接任人選", 409)
            at = now()
            conn.execute(orgs.update().where(orgs.c.event_id == event_id, orgs.c.user_id == candidate_id,
                                             orgs.c.removed_at.is_(None)).values(removed_at=at))
            conn.execute(events.update().where(events.c.event_id == event_id).values(owner_id=candidate_id, version=event["version"] + 1))
            conn.execute(self.t("ownership_transfer").insert().values(
                transfer_id=str(uuid.uuid4()), event_id=event_id, from_owner=event["owner_id"],
                to_owner=candidate_id, admin_id=actor["user_id"], transferred_at=at, outcome="SUCCESS",
            ))
            conn.execute(nominations.update().where(nominations.c.nomination_id == nomination["nomination_id"])
                         .values(status="TRANSFERRED"))
            conn.execute(nominations.update().where(nominations.c.event_id == event_id,
                         nominations.c.current_owner == event["owner_id"], nominations.c.status.in_(OPEN_NOMINATIONS))
                         .values(status="SUPERSEDED"))
            status = event_status(event, at)
            remaining_cohosts = cohosts - {candidate_id}
            before = dict(status=status, ownerId=event["owner_id"], cohostIds=sorted(cohosts))
            after = dict(status=status, ownerId=candidate_id, cohostIds=sorted(remaining_cohosts),
                         nominationId=nomination["nomination_id"], basis=nomination["basis"])
            key = self.governance_audit(conn, actor, "EVENT", event_id, "TRANSFER_OWNER", before, after, nomination["reason"])
            for recipient in sorted({event["owner_id"], candidate_id, *remaining_cohosts}):
                self.notify(conn, recipient, event_id, "主辦權已移轉", "活動已由新主辦接任，活動狀態與原訂時間維持。",
                            "governance:" + key)
            return dict(id=event_id, status=status, ownerId=candidate_id)
