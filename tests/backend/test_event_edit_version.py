"""Hosts editing the same event at once: a save based on an out-of-date copy is refused (optimistic lock)."""
import uuid
from fastapi.testclient import TestClient
from sqlalchemy import text
from test_api import app, client, fresh_rate_limits, login, form, create_event, HEADERS

STALE = "活動已被其他主辦成員修改，請重新確認後再儲存。"


def add_cohost(app, event_id, who):
    with app.state.db.engine.begin() as conn:
        conn.execute(text("INSERT INTO event_organizer (organizer_id, event_id, user_id, assigned_by, assigned_at) "
                          "VALUES (:id, :event, :who, 'luffy', NOW())"), {"id": str(uuid.uuid4()), "event": event_id, "who": who})


def row(app, event_id):
    with app.state.db.engine.connect() as conn:
        return conn.execute(text("SELECT location, description, version FROM event WHERE event_id=:id"), {"id": event_id}).one()


def loaded_version(client, event_id):
    return next(e for e in client.get("/api/state").json()["events"] if e["id"] == event_id)["version"]


def save(client, event_id, values, version):
    return client.put(f"/api/events/{event_id}", json={"values": values, "publish": False, "version": version})


def test_cohost_saving_an_old_copy_cannot_put_back_the_hosts_change(app, client):
    event_id = create_event(client)
    add_cohost(app, event_id, "zoro")
    with TestClient(app, headers=HEADERS) as cohost:
        login(cohost, "zoro")
        # Both open the editor on the same version.
        host_copy, cohost_copy = loaded_version(client, event_id), loaded_version(cohost, event_id)
        assert host_copy == cohost_copy == 1

        moved = save(client, event_id, {**form(), "location": "新的集合地點 Y"}, host_copy)
        assert moved.status_code == 200 and moved.json()["version"] == 2

        # The co-host only changed the description, but the form still carries the old location.
        stale = save(cohost, event_id, {**form(), "description": "共辦補充的活動介紹。"}, cohost_copy)
        assert stale.status_code == 409 and stale.json() == {"message": STALE, "fields": {"version": "stale"}}
        assert tuple(row(app, event_id)) == ("新的集合地點 Y", "這是後端整合測試建立的活動。", 2)

        # After reloading, the co-host's save keeps the host's location.
        fresh = loaded_version(cohost, event_id)
        assert fresh == 2
        assert save(cohost, event_id, {**form(), "location": "新的集合地點 Y", "description": "共辦補充的活動介紹。"}, fresh).status_code == 200
        assert tuple(row(app, event_id)) == ("新的集合地點 Y", "共辦補充的活動介紹。", 3)


def test_edit_without_a_version_is_refused(app, client):
    event_id = create_event(client)
    response = save(client, event_id, {**form(), "location": "別的地點"}, None)
    assert response.status_code == 409 and "重新整理" in response.json()["message"]
    assert row(app, event_id).version == 1


def test_refused_or_invalid_saves_do_not_bump_the_version(app, client):
    event_id = create_event(client)
    assert save(client, event_id, {**form(), "title": ""}, 1).status_code == 422
    assert save(client, event_id, form(), 7).status_code == 409
    assert row(app, event_id).version == 1


def test_only_the_hosting_team_sees_the_version(app, client):
    event_id = create_event(client)
    assert loaded_version(client, event_id) == 1
    login(client, "nami")
    assert loaded_version(client, event_id) is None


def test_new_events_and_drafts_start_at_version_one(app, client):
    login(client)
    draft = client.post("/api/events", json={"values": {"title": "版本草稿"}, "publish": False}).json()
    assert draft["version"] == 1
    assert save(client, draft["id"], {"title": "版本草稿（改）"}, 1).json()["version"] == 2
