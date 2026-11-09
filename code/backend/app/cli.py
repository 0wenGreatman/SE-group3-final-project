import argparse
import json
from datetime import datetime, timedelta
from pathlib import Path
from sqlalchemy import select
from .config import Settings
from .db import Database
from .domain import now, TZ
from .mail import deliver_pending
from .service import DEMO_PASSWORD, digest, hasher


def seed(db, settings):
    if not settings.dev_tools or settings.environment != "development":
        raise RuntimeError("Demo seed is only permitted in development with DEV_TOOLS=true")
    source = json.loads((Path(__file__).resolve().parents[1] / "data" / "demo.json").read_text(encoding="utf-8"))
    base = now().replace(hour=0, minute=0, second=0)
    def time(value):
        return base + timedelta(milliseconds=value - source["createdAt"])
    with db.engine.begin() as conn:
        users, events, categories, regs, rooms, invitations, notifications = [db.table(t) for t in (
            "user", "event", "event_category", "registration", "room_code", "invitation", "notification")]
        for u in source["users"]:
            if not conn.scalar(select(users.c.user_id).where(users.c.user_id == u["id"])):
                conn.execute(users.insert().values(user_id=u["id"], real_name=u["name"], display_name=u["nickname"], email=u["email"],
                             gender=u["gender"], birth_date=datetime.strptime(u["birthday"], "%Y-%m-%d").date(),
                             password_hash=hasher.hash(DEMO_PASSWORD), email_verified_at=now()))
        inserted = set()
        for e in source["events"]:
            if conn.scalar(select(events.c.event_id).where(events.c.event_id == e["id"])):
                continue
            inserted.add(e["id"])
            conn.execute(events.insert().values(event_id=e["id"], created_by=e["ownerId"], owner_id=e["ownerId"], title=e["title"],
                         description=e["description"], region=e["region"], location=e["location"], event_type=e["type"], visibility=e["visibility"],
                         approval_mode=e["approvalMode"], status="OPEN", capacity=e["capacity"], published_at=time(e["publishedAt"]),
                         start_at=time(e["startAt"]), end_at=time(e["endAt"]), registration_start_at=time(e["regStartAt"]), registration_end_at=time(e["regEndAt"])))
            conn.execute(categories.insert(), [dict(event_id=e["id"], category_id=c) for c in e["categories"]])
            if e.get("roomCode") and not conn.scalar(select(rooms.c.code).where(rooms.c.code == e["roomCode"])):
                conn.execute(rooms.insert().values(code=e["roomCode"], event_id=e["id"], assigned_at=now()))
            for invitee in e.get("invitees", []):
                invitation_id = f"{e['id']}-{invitee}"
                conn.execute(invitations.insert().values(invitation_id=invitation_id, event_id=e["id"], invitee_id=invitee, issued_by=e["ownerId"],
                             token_hash=digest(invitation_id), status="ISSUED", issued_at=now()))
                conn.execute(notifications.insert().values(notification_id=invitation_id, user_id=invitee, event_id=e["id"], title="活動邀請",
                             body=f"{e['title']}：邀請你參加，請同意或拒絕。", source_event_key=f"invitation:{invitation_id}", created_at=now()))
        for r in source["registrations"]:
            if r["eventId"] in inserted:
                conn.execute(regs.insert().values(registration_id=r["id"], event_id=r["eventId"], user_id=r["userId"], status=r["status"], registered_at=time(r["appliedAt"])))
        checks, reviews = db.table("check_in"), db.table("review")
        for c in source.get("checkIns", []):
            r = next(x for x in source["registrations"] if x["id"] == c["registrationId"])
            if r["eventId"] in inserted:
                conn.execute(checks.insert().values(checkin_id=c["id"], registration_id=r["id"], operator_id=r["userId"], method="SELF", checked_at=time(c["checkedAt"])))
        for v in source.get("reviews", []):
            if v["eventId"] in inserted:
                conn.execute(reviews.insert().values(review_id=v["id"], event_id=v["eventId"], author_id=v["authorId"], checkin_id=v["checkinId"],
                             rating=v["rating"], text=v["text"], delete_source="NONE", created_at=time(v["createdAt"])))


def demo_time(db, settings, event_id, phase):
    # An event cannot be published inside its check-in window, so demos need this.
    if not settings.dev_tools or settings.environment != "development":
        raise RuntimeError("Demo time changes are only permitted in development with DEV_TOOLS=true")
    start = now() + timedelta(minutes=20) if phase == "checkin" else now() - timedelta(hours=3)
    events = db.table("event")
    with db.engine.begin() as conn:
        changed = conn.execute(events.update().where(events.c.event_id == event_id, events.c.published_at.is_not(None)).values(
            registration_start_at=start - timedelta(days=2), registration_end_at=start - timedelta(hours=2),
            start_at=start, end_at=start + timedelta(hours=2))).rowcount
    if not changed:
        raise RuntimeError("Published event not found")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["migrate", "seed", "send-mail", "demo-time"])
    parser.add_argument("event", nargs="?", help="demo-time: event ID")
    parser.add_argument("phase", nargs="?", choices=["checkin", "ended"], help="demo-time: move the event into this phase")
    args = parser.parse_args()
    command = args.command
    if command == "demo-time" and not (args.event and args.phase):
        parser.error("demo-time needs an event ID and a phase")
    settings = Settings()
    settings.validate()
    db = Database(settings.database_url)
    if command == "migrate":
        db.migrate()
        print("Schema ready; existing data preserved.")
    else:
        db.reflect()
        if command == "seed":
            seed(db, settings)
            print("Demo seed ready; existing accounts and events preserved.")
        elif command == "demo-time":
            demo_time(db, settings, args.event, args.phase)
            print(f"Event {args.event} moved to phase: {args.phase}.")
        else:
            print(f"Delivered {deliver_pending(db, settings)} messages.")
    db.engine.dispose()


if __name__ == "__main__":
    main()
