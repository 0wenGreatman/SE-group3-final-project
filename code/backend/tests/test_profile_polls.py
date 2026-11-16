"""HTTP regressions using independent cookies and a disposable local MySQL database."""
import re
import uuid
from datetime import timedelta
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from app.domain import now
from app.service import DEMO_PASSWORD, digest
from test_api import app, client, fresh_rate_limits, HEADERS, post, login, registration, email_token, form


def patch(client, path, values, status=200):
    response = client.patch("/api" + path, json=values)
    assert response.status_code == status, response.text
    return response.json()


def outbox_token(app, address, route="verify"):
    with app.state.db.engine.connect() as conn:
        table = app.state.db.table("api_mail_outbox")
        bodies = conn.scalars(select(table.c.body).where(table.c.recipient == address)).all()
    matches = [match[1] for body in bodies if (match := re.search(r"/#/" + route + r"/([\w-]+)", body))]
    assert len(matches) == 1, "Use a unique recipient for each token purpose in this fixture"
    return matches[0]


def new_member(app, client):
    values = registration()
    post(client, "/auth/register", values, 201)
    post(client, "/auth/verify", {"token": outbox_token(app, values["email"])})
    return values


def poll_form(**changes):
    result = dict(title="週末聚會調查", description="一起找到時間", accessMode="PUBLIC", deadline=(now() + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M"), dates=[dict(date=(now() + timedelta(days=5)).date().isoformat(), start="22:00", end="24:00")])
    result.update(changes)
    return result


def create_poll(client, **changes):
    return post(client, "/polls", poll_form(**changes), 201)["id"]


def detail(client, poll_id, status=200):
    response = client.get(f"/api/polls/{poll_id}")
    assert response.status_code == status, response.text
    return response.json()


def reply(client, poll_id, ids, status=200, **extra):
    response = client.put(f"/api/polls/{poll_id}/reply", json=dict(slotIds=ids, confirmed=True, **extra))
    assert response.status_code == status, response.text
    return response.json()


def close_poll(app, poll_id):
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE time_poll SET deadline_at=:at WHERE poll_id=:id"), dict(at=now(), id=poll_id))


def test_verification_other_account_preserves_identity(app, client):
    values = registration()
    with TestClient(app, headers=HEADERS) as other:
        post(other, "/auth/register", values, 201)
        link = email_token(app, values["email"], "verify")
        login(client, "zoro")
        result = post(client, "/auth/verify", {"token": link})
        assert result == dict(ok=True, purpose="REGISTRATION", sessionMatch="different")
        assert client.get("/api/state").json()["user"]["id"] == "zoro"
        assert other.get("/api/state").json()["user"]["verified"]
        post(client, "/auth/verify", {"token": link}, 400)
        post(client, "/auth/verify", {"token": "invalid"}, 400)


def test_profile_partial_private_projection_and_overposting(app, client):
    values = new_member(app, client)
    user_id = client.get("/api/state").json()["user"]["id"]
    patch(client, "/profile", dict(nickname="新暱稱😀", bio="第一行\r\n第二行", city="臺北市"))
    patch(client, "/profile", dict(nickname="更新暱稱"))
    patch(client, "/account/name", {"name": "私人真實姓名"})
    with TestClient(app, headers=HEADERS) as guest:
        public = guest.get(f"/api/profiles/{user_id}").json()
        assert public == dict(id=user_id, nickname="更新暱稱", bio="第一行\n第二行", city="臺北市", tint="sage")
        assert "私人真實姓名" not in str(public) and values["email"] not in str(public)
        patch(guest, "/profile", dict(nickname="越權"), 401)
    for invalid in ({"nickname": " "}, {"nickname": "字" * 31}, {"bio": "😀" * 101}, {"city": "不存在"}, {"nickname": None}, {"role": "ADMIN"}, {"user_id": "zoro"}, {"birthday": "1990-01-01"}):
        patch(client, "/profile", invalid, 422)
    patch(client, "/profile", {"bio": "", "city": None})
    assert client.get("/api/state").json()["user"]["bio"] == ""
    assert client.get("/api/state").json()["user"]["name"] == "私人真實姓名"


def test_email_change_supersede_unique_old_login_reset_revocation(app, client):
    values = new_member(app, client)
    first, second = f"first-{uuid.uuid4().hex}@example.com", f"second-{uuid.uuid4().hex}@example.com"
    post(client, "/account/email-change", {"email": first, "password": "wrong"}, 403)
    post(client, "/account/email-change", {"email": values["email"].upper(), "password": values["password"]}, 422)
    post(client, "/account/email-change", {"email": "zoro@example.com", "password": values["password"]}, 409)
    post(client, "/auth/password-email", {"email": values["email"]})
    reset = outbox_token(app, values["email"], "reset")
    post(client, "/account/email-change", {"email": first, "password": values["password"]})
    superseded = outbox_token(app, first)
    post(client, "/account/email-change", {"email": second, "password": values["password"]})
    valid = email_token(app, second, "verify")
    post(client, "/auth/verify", {"token": superseded}, 400)
    with TestClient(app, headers=HEADERS) as other:
        post(other, "/auth/login", {"email": values["email"], "password": values["password"]})
        post(other, "/auth/login", {"email": second, "password": values["password"]}, 401)
    assert post(client, "/auth/verify", {"token": valid})["purpose"] == "EMAIL_CHANGE"
    assert client.get("/api/state").json()["user"]["email"] == second
    post(client, "/auth/verify", {"token": valid}, 400)
    post(client, "/auth/reset-password", dict(token=reset, password="New-password-2026!", confirmPassword="New-password-2026!"), 400)
    post(client, "/auth/login", {"email": values["email"], "password": values["password"]}, 401)
    post(client, "/auth/login", {"email": second, "password": values["password"]})
    with app.state.db.engine.connect() as conn:
        outbox = app.state.db.table("api_mail_outbox")
        assert conn.scalar(select(outbox.c.mail_id).where(outbox.c.recipient == values["email"], outbox.c.subject == "你的 JoinPal 登入信箱已變更"))
    third = f"third-{uuid.uuid4().hex}@example.com"
    post(client, "/account/email-change", {"email": third, "password": values["password"]})
    pending = outbox_token(app, third)
    post(client, "/auth/password-email", {"email": second})
    post(client, "/auth/reset-password", dict(token=outbox_token(app, second, "reset"), password="New-password-2026!", confirmPassword="New-password-2026!"))
    post(client, "/auth/verify", {"token": pending}, 400)


def test_email_change_expiry_and_transactional_collision(app, client):
    first = new_member(app, client)
    target = f"collision-{uuid.uuid4().hex}@example.com"
    post(client, "/account/email-change", {"email": target, "password": first["password"]})
    pending = outbox_token(app, target)
    with TestClient(app, headers=HEADERS) as second:
        values = registration(); values["email"] = target
        post(second, "/auth/register", values, 201)
    post(client, "/auth/verify", {"token": pending}, 409)
    assert client.get("/api/state").json()["user"]["email"] == first["email"]
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE email_verification SET expires_at=:at WHERE token_hash=:hash"), dict(at=now(), hash=digest(pending)))
    post(client, "/auth/verify", {"token": pending}, 400)


def test_poll_validation_dates_and_immutable_fields(client):
    login(client)
    date = poll_form()["dates"][0]
    invalid = [dict(dates=[]), dict(dates=[dict(date=f"2030-01-0{n}", start="10:00", end="11:00") for n in range(1, 7)]), dict(dates=[dict(date="2030-02-30", start="10:00", end="11:00")]), dict(dates=[dict(date=date["date"], start="24:00", end="24:00")]), dict(dates=[dict(date=date["date"], start="10:15", end="11:00")]), dict(dates=[dict(date=date["date"], start="11:00", end="10:00")]), dict(title=" "), dict(description="字" * 2001), dict(deadline=now().strftime("%Y-%m-%dT%H:%M")), dict(accessMode="PRIVATE_ROOM", roomCode="１２３４５６"), dict(accessMode="INVITATION_ONLY", invitees=[]), dict(accessMode="PUBLIC", invitees=["zoro"])]
    for changes in invalid:
        post(client, "/polls", poll_form(**changes), 422)
    post(client, "/polls", poll_form(accessMode="INVITATION_ONLY", invitees=["missing"]), 404)
    poll_id = create_poll(client, dates=[date, date])
    data = detail(client, poll_id)
    assert len(data["slots"]) == 4
    assert data["slots"][-1]["end"] - data["slots"][0]["start"] == 2 * 3600000
    for field in ({"deadline": "2030-01-01T10:00"}, {"dates": []}, {"creator_id": "zoro"}, {"accessMode": "PRIVATE_ROOM"}, {"roomCode": "999888"}, {"invitees": []}):
        patch(client, f"/polls/{poll_id}", field, 422)
    patch(client, f"/polls/{poll_id}", {"title": "新的主題", "description": ""})
    assert detail(client, poll_id)["description"] == ""


def test_poll_private_room_shared_namespace_and_account_bound_invites(app, client):
    login(client)
    code = "932701"
    private = create_poll(client, accessMode="PRIVATE_ROOM", roomCode=code)
    preview = post(client, "/polls/invitees/preview", {"reference": "ZORO@example.com"})
    invited = create_poll(client, accessMode="INVITATION_ONLY", invitees=["zoro", preview["id"]])
    post(client, "/polls", poll_form(accessMode="PRIVATE_ROOM", roomCode=code), 409)
    values = form(); values.update(visibility="PRIVATE_ROOM", roomCode=code)
    post(client, "/events", dict(values=values, publish=True), 409)
    assert post(client, "/events", dict(values=values, publish=False), 201)["roomCodeTaken"] is True
    post(client, "/polls", poll_form(accessMode="PRIVATE_ROOM", roomCode="024680"), 409)
    with TestClient(app, headers=HEADERS) as outsider:
        login(outsider, "sanji")
        detail(outsider, private, 404); detail(outsider, invited, 404)
        assert private not in str(outsider.get("/api/polls").json())
        login(client, "zoro")
        invitation = next(i for i in client.get("/api/polls").json()["invitations"] if i["pollId"] == invited)
        post(outsider, f"/poll-invitations/{invitation['id']}/accept", expected=404)
        data = detail(client, invited)
        assert "invitees" not in data and not data["canReply"]
        reply(client, invited, [], 403)
        post(client, f"/poll-invitations/{invitation['id']}/accept")
        reply(client, invited, [])
        assert post(client, "/rooms/verify", {"code": code}) == {"pollId": private}
        detail(client, private)
        detail(outsider, private, 404)
    patch(client, f"/polls/{private}", {"title": "越權"}, 403)


def test_poll_reply_privacy_empty_and_aggregate_independent_clients(app, client):
    login(client)
    poll_id = create_poll(client)
    another = create_poll(client)
    slots = [s["id"] for s in detail(client, poll_id)["slots"]]
    reply(client, poll_id, slots[:1])
    with TestClient(app, headers=HEADERS) as participant:
        login(participant, "zoro")
        reply(participant, poll_id, slots[1:3])
        data = detail(participant, poll_id)
        assert set(data["ownReply"]["slotIds"]) == set(slots[1:3])
        assert all(k not in data for k in ("counts", "respondents", "responses", "availability", "invitees", "roomCode"))
        reply(participant, poll_id, [slots[0], slots[0]], 422)
        reply(participant, poll_id, [detail(client, another)["slots"][0]["id"]], 422)
        reply(participant, poll_id, [], 422, user_id="luffy")
        response = participant.put(f"/api/polls/{poll_id}/reply", json={"slotIds": [], "confirmed": False})
        assert response.status_code == 422
        reply(participant, poll_id, [])
        assert detail(participant, poll_id)["ownReply"]["slotIds"] == []
    data = detail(client, poll_id)
    assert len(data["respondents"]) == 2 and data["counts"][slots[0]] == 1 and sum(data["counts"].values()) == 1
    assert all(set(r) == {"id", "nickname"} for r in data["respondents"])
    assert data["ownReply"]["slotIds"] == slots[:1]
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE user SET platform_role='ADMIN' WHERE user_id='nami'"))
    try:
        with TestClient(app, headers=HEADERS) as admin:
            login(admin, "nami")
            result = detail(admin, poll_id)
            assert result["counts"] == data["counts"] and result["ownReply"] is None
            assert result["respondents"] == data["respondents"]
            assert "response_id" not in str(result) and "user_id" not in str(result)
            close_poll(app, poll_id)
            post(admin, f"/polls/{poll_id}/convert", {"slotIds": slots[:1]}, 403)
    finally:
        with app.state.db.engine.begin() as conn:
            conn.execute(text("UPDATE user SET platform_role='USER' WHERE user_id='nami'"))
    reply(client, poll_id, [], 409)
    assert detail(client, poll_id)["ownReply"]["slotIds"] == slots[:1]


def test_closed_conversion_repeated_distinct_drafts_no_registrations(app, client):
    login(client)
    poll_id = create_poll(client)
    slots = detail(client, poll_id)["slots"]
    ids = [s["id"] for s in slots]
    post(client, f"/polls/{poll_id}/convert", {"slotIds": ids}, 409)
    close_poll(app, poll_id)
    for invalid in ([], [ids[0], ids[2]], [ids[0], ids[0]], ["foreign"]):
        post(client, f"/polls/{poll_id}/convert", {"slotIds": invalid}, 422)
    drafts = [post(client, f"/polls/{poll_id}/convert", {"slotIds": ids}, 201)["id"] for _ in range(2)]
    assert drafts[0] != drafts[1]
    state = client.get("/api/state").json()
    for draft_id in drafts:
        draft = next(e for e in state["events"] if e["id"] == draft_id)
        assert draft["sourcePollId"] == poll_id and draft["status"] == "DRAFT"
        assert draft["startAt"] == slots[0]["start"] and draft["endAt"] == slots[-1]["end"]
        assert not [r for r in state["registrations"] if r["eventId"] == draft_id]
        response = client.put(f"/api/events/{draft_id}", json={"values": {"title": "僅名稱"}, "publish": True})
        assert response.status_code == 422
    login(client, "zoro")
    post(client, f"/polls/{poll_id}/convert", {"slotIds": ids}, 403)


def test_concurrent_reply_replacement_is_atomic(app, client):
    login(client)
    poll_id = create_poll(client)
    ids = [s["id"] for s in detail(client, poll_id)["slots"]]
    def submit(chosen):
        with TestClient(app, headers=HEADERS) as member:
            login(member, "zoro")
            reply(member, poll_id, chosen)
    with ThreadPoolExecutor(max_workers=2) as executor:
        list(executor.map(submit, [ids[:2], ids[2:]]))
    login(client, "zoro")
    result = set(detail(client, poll_id)["ownReply"]["slotIds"])
    assert result in (set(ids[:2]), set(ids[2:]))


def test_poll_maximum_grid_cross_day_interval_and_invitation_deadline(app, client):
    login(client)
    dates = [dict(date=(now() + timedelta(days=n + 5)).date().isoformat(), start="00:00", end="24:00") for n in range(5)]
    poll_id = create_poll(client, dates=dates)
    slots = detail(client, poll_id)["slots"]
    assert len(slots) == 240 and len({s["id"] for s in slots}) == 240
    reply(client, poll_id, [s["id"] for s in slots])
    close_poll(app, poll_id)
    post(client, f"/polls/{poll_id}/convert", {"slotIds": [slots[47]["id"], slots[48]["id"]]}, 422)
    invited = create_poll(client, accessMode="INVITATION_ONLY", invitees=["zoro", "sanji"])
    login(client, "zoro")
    invitation = detail(client, invited)["invitation"]["id"]
    post(client, f"/poll-invitations/{invitation}/decline")
    detail(client, invited, 404)
    login(client, "sanji")
    invitation = detail(client, invited)["invitation"]["id"]
    close_poll(app, invited)
    post(client, f"/poll-invitations/{invitation}/accept", expected=409)
    reply(client, invited, [], 409)


def test_concurrent_room_claim_rolls_back_losing_poll(app, client):
    code = "932702"
    def claim(who):
        with TestClient(app, headers=HEADERS) as member:
            login(member, who)
            response = member.post("/api/polls", json=poll_form(accessMode="PRIVATE_ROOM", roomCode=code))
            return response.status_code
    with ThreadPoolExecutor(max_workers=2) as executor:
        assert sorted(executor.map(claim, ["luffy", "zoro"])) == [201, 409]
    with app.state.db.engine.connect() as conn:
        assert conn.scalar(text("SELECT COUNT(*) FROM room_code WHERE code=:code"), dict(code=code)) == 1


def test_concurrent_email_verification_only_one_claims_address(app, client):
    target = f"race-{uuid.uuid4().hex}@example.com"
    credentials, tokens = [], []
    for _ in range(2):
        values = new_member(app, client)
        credentials.append(values)
        post(client, "/account/email-change", {"email": target, "password": values["password"]})
        with app.state.db.engine.connect() as conn:
            outbox = app.state.db.table("api_mail_outbox")
            bodies = conn.scalars(select(outbox.c.body).where(outbox.c.recipient == target)).all()
        tokens = [re.search(r"/#/verify/([\w-]+)", body)[1] for body in bodies]
    def verify(raw):
        with TestClient(app, headers=HEADERS) as member:
            return member.post("/api/auth/verify", json={"token": raw}).status_code
    with ThreadPoolExecutor(max_workers=2) as executor:
        assert sorted(executor.map(verify, tokens)) == [200, 409]
    with app.state.db.engine.connect() as conn:
        assert conn.scalar(text("SELECT COUNT(*) FROM user WHERE email=:email"), dict(email=target)) == 1


def test_poll_creation_accepts_confirmed_ids_only_and_throttles_lookup_bypass(app, client):
    login(client)
    resolved = post(client, "/polls/invitees/preview", {"reference": "zoro@example.com"})
    assert resolved == {"id": "zoro", "nickname": "索隆"}
    post(client, "/polls", poll_form(accessMode="INVITATION_ONLY", invitees=["zoro@example.com", "nami@example.com"]), 422)
    create_poll(client, accessMode="INVITATION_ONLY", invitees=[resolved["id"]])
    for _ in range(8):
        post(client, "/polls", poll_form(accessMode="INVITATION_ONLY", invitees=["missing"]), 404)
    post(client, "/polls", poll_form(accessMode="INVITATION_ONLY", invitees=["zoro"]), 429)


def test_poll_invitation_arrives_in_notification_center_and_lists_only_after_accept(app, client):
    login(client)
    invited = create_poll(client, accessMode="INVITATION_ONLY", invitees=["zoro", "sanji"])
    with TestClient(app, headers=HEADERS) as zoro, TestClient(app, headers=HEADERS) as sanji:
        login(zoro, "zoro"); login(sanji, "sanji")
        for member in (zoro, sanji):
            note = next(n for n in member.get("/api/notifications").json()["notifications"] if n.get("pollInvitation", {}).get("pollId") == invited)
            assert note["eventId"] is None and note["readAt"] is None and note["title"] == "時間調查邀請"
            assert note["pollInvitation"]["status"] == "ISSUED" and note["pollInvitation"]["deadline"] > 0
            state_note = next(n for n in member.get("/api/state").json()["notifications"] if n.get("pollInvitation", {}).get("pollId") == invited)
            assert state_note["eventId"] is None and state_note["readAt"] is None
            assert state_note["pollInvitation"] == note["pollInvitation"]
            assert invited not in [p["id"] for p in member.get("/api/polls").json()["polls"]]
        zoro_note = next(n for n in zoro.get("/api/notifications").json()["notifications"] if n.get("pollInvitation", {}).get("pollId") == invited)
        sanji_note = next(n for n in sanji.get("/api/notifications").json()["notifications"] if n.get("pollInvitation", {}).get("pollId") == invited)
        post(zoro, f"/poll-invitations/{zoro_note['pollInvitation']['id']}/accept")
        post(sanji, f"/poll-invitations/{sanji_note['pollInvitation']['id']}/decline")
        assert invited in [p["id"] for p in zoro.get("/api/polls").json()["polls"]]
        assert invited not in [p["id"] for p in sanji.get("/api/polls").json()["polls"]]
        for member, expected_status in ((zoro, "ACCEPTED"), (sanji, "DECLINED")):
            for endpoint in ("/api/notifications", "/api/state"):
                matched = [n for n in member.get(endpoint).json()["notifications"] if n.get("pollInvitation", {}).get("pollId") == invited]
                assert len(matched) == 1
                assert matched[0]["pollInvitation"]["status"] == expected_status
                assert matched[0]["readAt"] is not None
    assert invited in [p["id"] for p in client.get("/api/polls").json()["polls"]]
