"""Prepare two PF-02 pilot samples in a disposable database."""

from datetime import timedelta
import json
import subprocess

from person_b import Fixture
from person_a_ports import MYSQL_PORT
from app.service import uid


def pilot(fixture, revision, env=None):
    host, approvable, waitlisted = fixture.users(3)
    events = []
    for action, user in (("approval", approvable), ("offer", waitlisted)):
        title = f"PF-02 {action} {fixture.run_id}"
        event = fixture.event(host, title, capacity=2, mode="MANUAL",
                              start=fixture.at + timedelta(hours=4))
        registration = uid()
        fixture.insert("registration", dict(registration_id=registration, event_id=event, user_id=user.id,
                                             status="PENDING" if action == "approval" else "WAITLISTED",
                                             registered_at=fixture.at - timedelta(minutes=1)))
        events.append(dict(action=action, eventId=event, title=title, recipientId=user.id,
                           registrationId=registration, recipientSession=user.token, hostSession=host.token))
    metadata = dict(origin=fixture.origin, runId=fixture.run_id, pilot=True,
                    revision=revision,
                    clock="Same Windows host UTC clock for Node request and Playwright visibility observation",
                    events=events)
    result = subprocess.run(["node", "tests/frontend/pf-02.mjs", str(fixture.output)],
                            input=json.dumps(metadata), text=True, timeout=100, env=env)
    proof = {}
    for event in events:
        notes = fixture.rows("SELECT user_id, title, source_event_key FROM notification "
                             "WHERE event_id=:id", id=event["eventId"])
        proof[event["action"]] = notes
    fixture.write("notification-db.json", proof)
    matches = {
        "approval": len(proof["approval"]) == 1 and proof["approval"][0] == {
            "user_id": approvable.id, "title": "報名已核准",
            "source_event_key": f"review:{events[0]['registrationId']}",
        },
        "offer": len(proof["offer"]) == 1 and proof["offer"][0]["user_id"] == waitlisted.id
        and proof["offer"][0]["title"] == "遞補邀請" and proof["offer"][0]["source_event_key"].startswith("offer:"),
    }
    print(f"PF-02 database reconciliation: {matches}", flush=True)
    return int(result.returncode != 0 or not all(matches.values()))


def main():
    fixture = Fixture(mysql_port=MYSQL_PORT)
    try:
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
        return pilot(fixture, revision)
    finally:
        fixture.close()


if __name__ == "__main__":
    raise SystemExit(main())
