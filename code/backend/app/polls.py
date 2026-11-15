"""Time polls: account-bound access, own replies, and aggregate-only results."""
from datetime import date, datetime, timedelta
import re
import secrets
from sqlalchemy import select, func
from pydantic import StrictStr, StrictBool
from fastapi import Request
from .domain import Input, Problem, require, now, millis, clean, text_error, room_code_error


class PollDate(Input):
    date: StrictStr
    start: StrictStr
    end: StrictStr


class PollText(Input):
    title: StrictStr | None = None
    description: StrictStr | None = None


class PollInput(Input):
    title: StrictStr
    description: StrictStr = ""
    dates: list[PollDate]
    deadline: StrictStr
    accessMode: StrictStr
    roomCode: StrictStr = ""
    invitees: list[StrictStr] = []


class PollReply(Input):
    slotIds: list[StrictStr]
    confirmed: StrictBool


class PollConvert(Input):
    slotIds: list[StrictStr]


class InviteeLookup(Input):
    reference: StrictStr


def minute(value, endpoint=False):
    require(bool(re.fullmatch(r"(?:[01][0-9]|2[0-3]):(?:00|30)|24:00", value)), "時間須為半小時格點", 422)
    hour, minutes = map(int, value.split(":"))
    result = hour * 60 + minutes
    require(result < 1440 or endpoint, "24:00 只能作為結束時間", 422)
    return result


def poll_text(values):
    data, errors = {}, {}
    for key, maximum, minimum in (("title", 100, 1), ("description", 2000, 0)):
        if key not in values.model_fields_set:
            continue
        value = getattr(values, key)
        if message := text_error(value or "", minimum, maximum, key == "description"):
            errors[key] = message
        data[key] = clean(value or "") or None
    if errors:
        raise Problem(next(iter(errors.values())), 422, errors)
    return data


def poll_values(values):
    data = poll_text(values)
    require(values.accessMode in ("PUBLIC", "PRIVATE_ROOM", "INVITATION_ONLY"), "請選擇有效的存取模式", 422)
    code = values.roomCode.strip()
    require(values.accessMode == "PRIVATE_ROOM" or not code, "只有私人房間需要房間碼", 422)
    if values.accessMode == "PRIVATE_ROOM":
        if message := room_code_error(code):
            raise Problem(message, 422, {"roomCode": message})
    require(values.accessMode == "INVITATION_ONLY" or not values.invitees, "只有指定名單調查可設定邀請名單", 422)
    require(values.accessMode != "INVITATION_ONLY" or values.invitees, "指定名單至少需要一位有效受邀會員", 422)
    try:
        require(bool(re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}", values.deadline)), "請填寫有效截止時間", 422)
        deadline = datetime.strptime(values.deadline, "%Y-%m-%dT%H:%M")
        dates = {}
        for candidate in values.dates:
            require(bool(re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", candidate.date)), "請填寫有效候選日期", 422)
            day = date.fromisoformat(candidate.date)
            start, end = minute(candidate.start), minute(candidate.end, True)
            require(start < end, "每日結束時間須晚於開始", 422)
            require(day.year >= 1000 and not (day == date.max and end == 1440), "候選日期超出資料庫可儲存的時間範圍", 422)
            require(day not in dates or dates[day] == (start, end), "同一日期只能設定一段範圍", 422)
            dates[day] = (start, end)
    except ValueError:
        raise Problem("請填寫有效日期與時間", 422)
    require(1 <= len(dates) <= 5, "請選擇 1～5 個不同候選日期", 422)
    require(deadline > now(), "調查截止須晚於目前時間", 422)
    data.update(access_mode=values.accessMode, deadline_at=deadline)
    return data, sorted(dates.items()), code


class PollService:
    def poll_manager(self, user, poll):
        return user["user_id"] == poll["creator_id"] or user["platform_role"] == "ADMIN"

    def poll_access(self, conn, user, poll):
        if self.poll_manager(user, poll) or poll["access_mode"] == "PUBLIC":
            return True
        if poll["access_mode"] == "INVITATION_ONLY":
            invitations = self.t("poll_invitation")
            return bool(conn.scalar(select(invitations.c.invitation_id).where(invitations.c.poll_id == poll["poll_id"], invitations.c.invitee_id == user["user_id"], invitations.c.status.in_(("ISSUED", "ACCEPTED")))))
        codes, access = self.t("room_code"), self.t("room_access")
        return bool(conn.scalar(select(access.c.access_id).join(codes, codes.c.code == access.c.code).where(access.c.user_id == user["user_id"], codes.c.poll_id == poll["poll_id"], codes.c.retired_at.is_(None)).limit(1)))

    def get_poll(self, conn, user, poll_id, lock=False):
        polls = self.t("time_poll")
        query = select(polls).where(polls.c.poll_id == poll_id)
        poll = conn.execute(query.with_for_update() if lock else query).mappings().first()
        require(poll and self.poll_access(conn, user, poll), "找不到調查或沒有存取權限", 404)
        return poll

    def resolve_poll_invitee(self, conn, user, reference):
        users = self.t("user")
        reference = reference.strip()
        require(1 <= len(reference) <= 254, "請輸入完整 Email 或會員 ID", 422)
        condition = func.lower(users.c.email) == reference.lower() if "@" in reference else users.c.user_id == reference
        invitee = conn.execute(select(users).where(condition)).mappings().first()
        require(invitee and invitee["account_status"] == "ACTIVE" and invitee["email_verified_at"] and invitee["user_id"] != user["user_id"], "找不到可邀請的會員", 404)
        return invitee

    def lookup_poll_invitee(self, token, reference):
        with self.db.engine.connect() as conn:
            user = self.current(conn, token, verified=True)
            require(self.rate(f"poll-invite:{user['user_id']}", 30, 300), "操作太頻繁，請稍後再試", 429)
            row = self.resolve_poll_invitee(conn, user, reference)
            return dict(id=row["user_id"], nickname=row["display_name"])

    def create_poll(self, token, values):
        from .service import uid, digest
        data, dates, code = poll_values(values)
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            require(self.rate(f"poll-create:{user['user_id']}", 10, 300), "建立調查太頻繁，請稍後再試", 429)
            # Creation receives IDs confirmed by preview, never raw Email lookup
            # batches. The common 64 KiB request limit bounds the collection;
            # FORM-1.0 does not impose an arbitrary product-level invitee cap.
            invitees = set(values.invitees)
            require(all(1 <= len(ref) <= 128 and "@" not in ref and ref == ref.strip() for ref in invitees), "請先查詢會員並確認暱稱，再加入邀請名單", 422)
            if invitees:
                users = self.t("user")
                eligible = set(conn.scalars(select(users.c.user_id).where(users.c.user_id.in_(invitees), users.c.account_status == "ACTIVE", users.c.email_verified_at.is_not(None), users.c.user_id != user["user_id"])).all())
                require(eligible == invitees, "找不到可邀請的會員", 404)
            require(data["deadline_at"] > now(), "調查截止須晚於目前時間", 422)
            poll_id = uid()
            conn.execute(self.t("time_poll").insert().values(**data, poll_id=poll_id, creator_id=user["user_id"], opened_at=now()))
            for day, (start, end) in dates:
                day_id = uid()
                conn.execute(self.t("poll_date").insert().values(poll_date_id=day_id, poll_id=poll_id, candidate_date=day,
                             range_start=timedelta(minutes=start), range_end=timedelta(minutes=end)))
                base = datetime.combine(day, datetime.min.time())
                conn.execute(self.t("poll_slot").insert(), [dict(slot_id=uid(), poll_date_id=day_id, slot_start=base + timedelta(minutes=m), slot_end=base + timedelta(minutes=m + 30)) for m in range(start, end, 30)])
            if code:
                codes = self.t("room_code")
                require(not conn.scalar(select(codes.c.code).where(codes.c.code == code)), "此房間碼已被使用，請換一組", 409)
                conn.execute(codes.insert().values(code=code, poll_id=poll_id, assigned_at=now()))
            for invitee_id in sorted(invitees):
                invitation_id = uid()
                conn.execute(self.t("poll_invitation").insert().values(invitation_id=invitation_id, poll_id=poll_id, invitee_id=invitee_id, issued_by=user["user_id"], token_hash=digest(secrets.token_urlsafe(32)), status="ISSUED"))
                # FR-044: an Invitation-only poll reaches the invitee through the notification center, not the Polls page.
                self.notify(conn, invitee_id, None, "時間調查邀請", f"{user['display_name']} 邀請你參與時間調查「{data['title']}」，請接受或拒絕。", f"poll-invitation:{invitation_id}")
            return poll_id

    def edit_poll(self, token, poll_id, values):
        data = poll_text(values)
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            poll = self.get_poll(conn, user, poll_id, True)
            require(poll["creator_id"] == user["user_id"], "只有建立者可以修改調查", 403)
            if data:
                table = self.t("time_poll")
                conn.execute(table.update().where(table.c.poll_id == poll_id).values(**data))

    def poll_summary(self, conn, user, poll):
        users = self.t("user")
        creator = conn.execute(select(users).where(users.c.user_id == poll["creator_id"])).mappings().one()
        return dict(id=poll["poll_id"], title=poll["title"], description=poll["description"] or "", creator=self.public_user(creator),
                    accessMode=poll["access_mode"], deadline=millis(poll["deadline_at"]), closed=now() >= poll["deadline_at"],
                    canManage=self.poll_manager(user, poll), canEdit=poll["creator_id"] == user["user_id"], canConvert=poll["creator_id"] == user["user_id"] and now() >= poll["deadline_at"])

    def list_polls(self, token):
        with self.db.engine.connect() as conn:
            user = self.current(conn, token, verified=True)
            polls = self.t("time_poll")
            rows = conn.execute(select(polls).order_by(polls.c.opened_at.desc(), polls.c.poll_id)).mappings().all()
            invitations = self.t("poll_invitation")
            own = conn.execute(select(invitations, polls.c.title, polls.c.deadline_at).join(polls, polls.c.poll_id == invitations.c.poll_id).where(invitations.c.invitee_id == user["user_id"])).mappings().all()
            accepted = {i["poll_id"] for i in own if i["status"] == "ACCEPTED"}
            # Invited members only see the poll here after accepting; pending or declined invitations stay in the notification center.
            listed = lambda p: (p["access_mode"] != "INVITATION_ONLY" or self.poll_manager(user, p) or p["poll_id"] in accepted) and self.poll_access(conn, user, p)
            return dict(polls=[self.poll_summary(conn, user, p) for p in rows if listed(p)],
                        invitations=[dict(id=i["invitation_id"], pollId=i["poll_id"], title=i["title"], status=i["status"], deadline=millis(i["deadline_at"])) for i in own])

    def poll_note_fields(self, conn, notes):
        """Invitation state for poll-invitation notifications, keyed by notification id."""
        keys = {n["notification_id"]: n["source_event_key"].removeprefix("poll-invitation:") for n in notes if n["source_event_key"].startswith("poll-invitation:")}
        if not keys:
            return {}
        table, polls = self.t("poll_invitation"), self.t("time_poll")
        rows = {r["invitation_id"]: r for r in conn.execute(select(table.c.invitation_id, table.c.poll_id, table.c.status, polls.c.deadline_at).join(polls, polls.c.poll_id == table.c.poll_id).where(table.c.invitation_id.in_(set(keys.values())))).mappings()}
        return {nid: dict(pollInvitation=dict(id=key, pollId=rows[key]["poll_id"], status=rows[key]["status"], deadline=millis(rows[key]["deadline_at"]))) for nid, key in keys.items() if key in rows}

    def poll_slots(self, conn, poll_id):
        slots, dates = self.t("poll_slot"), self.t("poll_date")
        return conn.execute(select(slots, dates.c.candidate_date).join(dates, dates.c.poll_date_id == slots.c.poll_date_id).where(dates.c.poll_id == poll_id).order_by(slots.c.slot_start)).mappings().all()

    def poll_detail(self, token, poll_id):
        with self.db.engine.connect().execution_options(isolation_level="REPEATABLE READ") as conn, conn.begin():
            user = self.current(conn, token, verified=True)
            poll = self.get_poll(conn, user, poll_id)
            result = self.poll_summary(conn, user, poll)
            slots = self.poll_slots(conn, poll_id)
            responses, available, users, invitations = [self.t(t) for t in ("poll_response", "availability", "user", "poll_invitation")]
            own = conn.execute(select(responses).where(responses.c.poll_id == poll_id, responses.c.user_id == user["user_id"])).mappings().first()
            result["slots"] = [dict(id=s["slot_id"], date=s["candidate_date"].isoformat(), start=millis(s["slot_start"]), end=millis(s["slot_end"])) for s in slots]
            result["ownReply"] = dict(slotIds=list(conn.scalars(select(available.c.slot_id).where(available.c.response_id == own["response_id"])).all()), updatedAt=millis(own["updated_at"])) if own else None
            invitation = conn.execute(select(invitations).where(invitations.c.poll_id == poll_id, invitations.c.invitee_id == user["user_id"])).mappings().first()
            result["invitation"] = dict(id=invitation["invitation_id"], status=invitation["status"]) if invitation else None
            result["canReply"] = now() < poll["deadline_at"] and (poll["access_mode"] != "INVITATION_ONLY" or poll["creator_id"] == user["user_id"] or bool(invitation and invitation["status"] == "ACCEPTED"))
            if self.poll_manager(user, poll):
                counts = dict(conn.execute(select(available.c.slot_id, func.count()).join(responses, responses.c.response_id == available.c.response_id).where(responses.c.poll_id == poll_id).group_by(available.c.slot_id)).all())
                result["counts"] = {s["slot_id"]: counts.get(s["slot_id"], 0) for s in slots}
                respondents = conn.execute(select(users).join(responses, responses.c.user_id == users.c.user_id).where(responses.c.poll_id == poll_id).order_by(users.c.display_name, users.c.user_id)).mappings().all()
                result["respondents"] = [dict(id=u["user_id"], nickname=u["display_name"]) for u in respondents]
            if poll["creator_id"] == user["user_id"]:
                codes = self.t("room_code")
                result["roomCode"] = conn.scalar(select(codes.c.code).where(codes.c.poll_id == poll_id, codes.c.retired_at.is_(None)))
                result["invitees"] = [dict(id=i.user_id, nickname=i.display_name, status=i.status) for i in conn.execute(select(users.c.user_id, users.c.display_name, invitations.c.status).join(invitations, invitations.c.invitee_id == users.c.user_id).where(invitations.c.poll_id == poll_id))]
            return result

    def reply_poll(self, token, poll_id, values):
        from .service import uid
        require(values.confirmed, "請確認提交回覆", 422)
        require(len(values.slotIds) <= 240 and len(set(values.slotIds)) == len(values.slotIds), "格點不得重複或超過 240 格", 422)
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            poll = self.get_poll(conn, user, poll_id, True)
            require(now() < poll["deadline_at"], "調查已截止，不能修改回覆", 409)
            if poll["access_mode"] == "INVITATION_ONLY" and user["user_id"] != poll["creator_id"]:
                invitations = self.t("poll_invitation")
                require(conn.scalar(select(invitations.c.invitation_id).where(invitations.c.poll_id == poll_id, invitations.c.invitee_id == user["user_id"], invitations.c.status == "ACCEPTED")), "請先接受自己的調查邀請", 403)
            require(set(values.slotIds) <= {s["slot_id"] for s in self.poll_slots(conn, poll_id)}, "只能選取本調查的格點", 422)
            table, available = self.t("poll_response"), self.t("availability")
            response_id = conn.scalar(select(table.c.response_id).where(table.c.poll_id == poll_id, table.c.user_id == user["user_id"]))
            if response_id:
                conn.execute(available.delete().where(available.c.response_id == response_id))
                conn.execute(table.update().where(table.c.response_id == response_id).values(updated_at=now()))
            else:
                response_id = uid()
                conn.execute(table.insert().values(response_id=response_id, poll_id=poll_id, user_id=user["user_id"], submitted_at=now(), updated_at=now()))
            if values.slotIds:
                conn.execute(available.insert(), [dict(response_id=response_id, slot_id=s) for s in values.slotIds])

    def respond_poll_invitation(self, token, invitation_id, status):
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            table, polls = self.t("poll_invitation"), self.t("time_poll")
            row = conn.execute(select(table).where(table.c.invitation_id == invitation_id, table.c.invitee_id == user["user_id"])).mappings().first()
            require(row, "找不到這筆邀請", 404)
            poll = conn.execute(select(polls).where(polls.c.poll_id == row["poll_id"]).with_for_update()).mappings().one()
            require(now() < poll["deadline_at"], "調查已截止", 409)
            row = conn.execute(select(table).where(table.c.invitation_id == invitation_id).with_for_update()).mappings().one()
            require(row["status"] == "ISSUED", "邀請已回覆", 409)
            conn.execute(table.update().where(table.c.invitation_id == invitation_id).values(status=status))
            notes = self.t("notification")
            conn.execute(notes.update().where(notes.c.user_id == user["user_id"], notes.c.source_event_key == f"poll-invitation:{invitation_id}",
                         notes.c.read_at.is_(None)).values(read_at=now()))

    def convert_poll(self, token, poll_id, values):
        from .service import uid
        require(values.slotIds and len(values.slotIds) <= 48 and len(set(values.slotIds)) == len(values.slotIds), "請選擇同一天的連續時段", 422)
        with self.db.engine.begin() as conn:
            user = self.current(conn, token, verified=True)
            poll = self.get_poll(conn, user, poll_id, True)
            require(user["user_id"] == poll["creator_id"], "只有建立者可以轉成活動草稿", 403)
            require(now() >= poll["deadline_at"], "調查截止後才能建立活動草稿", 409)
            slots = [s for s in self.poll_slots(conn, poll_id) if s["slot_id"] in values.slotIds]
            require(len(slots) == len(values.slotIds) and len({s["poll_date_id"] for s in slots}) == 1 and all(a["slot_end"] == b["slot_start"] for a, b in zip(slots, slots[1:])), "請選擇候選日期內的一段連續時段", 422)
            event_id = uid()
            conn.execute(self.t("event").insert().values(event_id=event_id, created_by=user["user_id"], owner_id=user["user_id"], source_poll_id=poll_id,
                         title=poll["title"], description=poll["description"], visibility="PUBLIC", start_at=slots[0]["slot_start"], end_at=slots[-1]["slot_end"]))
            return event_id


def register_poll_routes(app, service, token, throttle):
    @app.get("/api/polls")
    def listing(request: Request):
        return service.list_polls(token(request))

    @app.post("/api/polls/invitees/preview")
    def preview(values: InviteeLookup, request: Request):
        throttle(request, "poll-invite", 60)
        return service.lookup_poll_invitee(token(request), values.reference)

    @app.post("/api/polls", status_code=201)
    def create(values: PollInput, request: Request):
        return {"id": service.create_poll(token(request), values)}

    @app.get("/api/polls/{poll_id}")
    def detail(poll_id: str, request: Request):
        return service.poll_detail(token(request), poll_id)

    @app.patch("/api/polls/{poll_id}")
    def edit(poll_id: str, values: PollText, request: Request):
        service.edit_poll(token(request), poll_id, values)
        return {"ok": True}

    @app.put("/api/polls/{poll_id}/reply")
    def reply(poll_id: str, values: PollReply, request: Request):
        service.reply_poll(token(request), poll_id, values)
        return {"ok": True}

    @app.post("/api/polls/{poll_id}/convert", status_code=201)
    def convert(poll_id: str, values: PollConvert, request: Request):
        return {"id": service.convert_poll(token(request), poll_id, values)}

    @app.post("/api/poll-invitations/{invitation_id}/{action}")
    def respond(invitation_id: str, action: str, request: Request):
        require(action in ("accept", "decline"), "不支援此操作", 404)
        service.respond_poll_invitation(token(request), invitation_id, "ACCEPTED" if action == "accept" else "DECLINED")
        return {"ok": True}
