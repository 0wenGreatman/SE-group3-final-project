"""Prepare a dedicated Admin and an eligible review author for AT-08."""

import argparse
from datetime import datetime, timedelta, timezone
import json
from uuid import uuid4

from sqlalchemy import text

from fixture_db import fixture_database


def prepare_admin(conn):
    conn.execute(text("""
        UPDATE user SET platform_role = 'ADMIN'
        WHERE user_id = 'sanji' AND account_status = 'ACTIVE' AND email_verified_at IS NOT NULL
    """))
    role = conn.scalar(text("SELECT platform_role FROM user WHERE user_id = 'sanji'"))
    if role != "ADMIN":
        raise RuntimeError("Could not prepare the AT-08 Admin")


def prepare_review(conn, event_id, registration_id):
    binding = {"event": event_id, "registration": registration_id}
    conn.execute(text("""
        SELECT r.registration_id FROM registration AS r
        JOIN event AS e ON e.event_id = r.event_id
        WHERE r.registration_id = :registration AND e.event_id = :event
          AND r.user_id = 'zoro' AND r.status = 'APPROVED'
          AND e.owner_id = 'luffy' AND e.title LIKE 'AT-08 %' AND e.published_at IS NOT NULL
    """), binding).one()
    now = datetime.now(timezone(timedelta(hours=8))).replace(tzinfo=None, microsecond=0)
    start = now - timedelta(hours=4)
    conn.execute(text("""
        UPDATE event
        SET start_at = :start, end_at = :end, published_at = :published_at,
            registration_start_at = :reg_start, registration_end_at = :reg_end
        WHERE event_id = :event
    """), {**binding, "start": start, "end": start + timedelta(hours=2),
           "published_at": start - timedelta(days=3),
           "reg_start": start - timedelta(days=2), "reg_end": start - timedelta(hours=2)})
    conn.execute(text("""
        INSERT INTO check_in (checkin_id, registration_id, operator_id, method, checked_at)
        VALUES (:checkin, :registration, 'zoro', 'SELF', :checked_at)
    """), {**binding, "checkin": str(uuid4()), "checked_at": start})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("admin")
    review = commands.add_parser("review")
    review.add_argument("event_id")
    review.add_argument("registration_id")
    commands.add_parser("correction-audit").add_argument("log_id")
    args = parser.parse_args()
    with fixture_database("AT-08") as conn:
        if args.action == "admin":
            prepare_admin(conn)
        elif args.action == "review":
            prepare_review(conn, args.event_id, args.registration_id)
        else:
            row = conn.execute(text("""
                SELECT before_state, after_state FROM audit_log
                WHERE log_id = :log_id AND action = 'CORRECT_MEMBER'
                  AND actor_id = 'sanji' AND target_id = 'zoro'
            """), {"log_id": args.log_id}).mappings().one()
            print(json.dumps({field: json.loads(value) if value else None for field, value in row.items()}))


if __name__ == "__main__":
    main()
