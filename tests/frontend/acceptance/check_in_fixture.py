"""Prepare AT-04 members, schedule its event, and read committed check-ins."""

import argparse
from datetime import datetime, timedelta, timezone
import json

from sqlalchemy import text

from fixture_db import fixture_database


TAIPEI = timezone(timedelta(hours=8))


def millis(value):
    return int(value.replace(tzinfo=TAIPEI).timestamp() * 1000) if value else None


def prepare_members(conn):
    for account, nickname in (("at04-missed", "驗收未到會員"), ("at04-waiting", "驗收候補會員")):
        result = conn.execute(text("""
            INSERT INTO user (user_id, email, password_hash, real_name, display_name, gender,
                              birth_date, email_verified_at)
            SELECT :account, :email, password_hash, :nickname, :nickname, gender, birth_date, email_verified_at
            FROM user WHERE user_id = 'zoro' AND email_verified_at IS NOT NULL
        """), {"account": account, "email": f"{account}@example.com", "nickname": nickname})
        if result.rowcount != 1:
            raise RuntimeError(f"Could not prepare the AT-04 member {account}")


def check_ins(conn, event_id):
    return [
        {**row, "checkedAt": millis(row["checkedAt"]), "auditAt": millis(row["auditAt"])}
        for row in conn.execute(text("""
            SELECT r.user_id AS userId, c.checkin_id AS id, c.method, c.operator_id AS operatorId,
                   c.checked_at AS checkedAt, a.actor_id AS auditActor, a.outcome AS auditOutcome,
                   a.occurred_at AS auditAt
            FROM check_in c
            JOIN registration r ON r.registration_id = c.registration_id
            LEFT JOIN audit_log a ON a.target_id = r.registration_id AND a.target_type = 'REGISTRATION'
                AND a.action = 'MANUAL_CHECK_IN'
            WHERE r.event_id = :event_id
            ORDER BY r.user_id, c.checkin_id, a.log_id
        """), {"event_id": event_id}).mappings()
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("prepare")
    for action in ("open", "end", "check-ins"):
        commands.add_parser(action).add_argument("event_id")
    args = parser.parse_args()

    with fixture_database("AT-04") as conn:
        if args.action == "prepare":
            prepare_members(conn)
            return

        binding = {"event_id": args.event_id}
        event = conn.execute(text("""
            SELECT start_at, end_at FROM event
            WHERE event_id = :event_id AND owner_id = 'luffy'
                AND title LIKE 'AT-04 %' AND published_at IS NOT NULL
        """), binding).mappings().one()
        now = datetime.now(TAIPEI).replace(tzinfo=None, microsecond=0)
        if args.action == "check-ins":
            print(json.dumps(check_ins(conn, args.event_id)))
        elif args.action == "open" and event["start_at"] > now + timedelta(minutes=30):
            start = now - timedelta(minutes=2)
            # The public snapshot cache uses the event version to detect changes.
            conn.execute(text("""
                UPDATE event SET start_at = :start, end_at = :end,
                    registration_start_at = :reg_start, registration_end_at = :reg_end,
                    version = version + 1
                WHERE event_id = :event_id
            """), {**binding, "start": start, "end": start + timedelta(hours=2),
                   "reg_start": start - timedelta(days=2), "reg_end": start - timedelta(hours=2)})
        elif args.action == "end" and event["start_at"] < now < event["end_at"]:
            # Let the database reach the new end normally, after all recorded check-ins.
            conn.execute(text("UPDATE event SET end_at = :end, version = version + 1 WHERE event_id = :event_id"),
                         {**binding, "end": now + timedelta(seconds=2)})
        else:
            raise RuntimeError(f"Cannot move the AT-04 event to {args.action} from its current phase")


if __name__ == "__main__":
    main()
