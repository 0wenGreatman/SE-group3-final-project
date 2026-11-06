import argparse
import json
from datetime import datetime, timedelta
from pathlib import Path
from sqlalchemy import select
from .config import Settings
from .db import Database
from .domain import now, TZ
from .mail import deliver_pending
from .service import DEMO_PASSWORD, hasher


def seed(db, settings):
    if not settings.dev_tools or settings.environment != "development":
        raise RuntimeError("Demo seed is only permitted in development with DEV_TOOLS=true")
    source = json.loads((Path(__file__).resolve().parents[1] / "data" / "demo.json").read_text(encoding="utf-8"))
    base = now().replace(hour=0, minute=0, second=0)
    def time(value):
        return base + timedelta(milliseconds=value - source["createdAt"])
    with db.engine.begin() as conn:
        users, events, categories, regs, rooms = [db.table(t) for t in ("user", "event", "event_category", "registration", "room_code")]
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
        for r in source["registrations"]:
            if r["eventId"] in inserted:
                conn.execute(regs.insert().values(registration_id=r["id"], event_id=r["eventId"], user_id=r["userId"], status=r["status"], registered_at=time(r["appliedAt"])))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["migrate", "seed", "send-mail"])
    command = parser.parse_args().command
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
        else:
            print(f"Delivered {deliver_pending(db, settings)} messages.")
    db.engine.dispose()


if __name__ == "__main__":
    main()
