"""Set AT-06 timing and role fixtures, and observe deadline settlement in MySQL."""

import argparse
from datetime import datetime, timedelta, timezone
import json

from sqlalchemy import text

from fixture_db import fixture_database


PHASES = {
    "cancellation-request": timedelta(hours=36),
    "manual-offer": timedelta(hours=20),
    "check-in": timedelta(minutes=20),
}


def change_deadline(conn, args, now):
    if args.action == "expire-request":
        return conn.execute(text("""
            UPDATE cancellation_request q JOIN registration r USING (registration_id)
            SET q.deadline_at = :deadline
            WHERE r.event_id = :event_id AND q.request_id = :id
                AND q.status = 'PENDING' AND q.deadline_at > :deadline
        """), {"event_id": args.event_id, "id": args.record_id, "deadline": now + timedelta(seconds=2)})
    return conn.execute(text("""
        UPDATE waitlist_offer SET expires_at = :deadline
        WHERE event_id = :event_id AND offer_id = :id
            AND status = 'OFFERED' AND expires_at > :deadline
    """), {"event_id": args.event_id, "id": args.record_id, "deadline": now + timedelta(seconds=2)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("prepare-member")
    for action in ("schedule", "handoff", "expire-request", "expire-offer", "read-request"):
        command = commands.add_parser(action)
        command.add_argument("event_id")
        if action == "schedule":
            command.add_argument("phase", choices=PHASES)
        elif action in {"expire-request", "expire-offer", "read-request"}:
            command.add_argument("record_id")
    args = parser.parse_args()

    with fixture_database("AT-06") as conn:
        if args.action == "prepare-member":
            insert = conn.execute(text("""
                INSERT INTO user (user_id, email, password_hash, real_name, display_name, gender,
                                  birth_date, email_verified_at)
                SELECT 'at06-next', 'at06-next@example.com', password_hash, '驗收候補會員',
                       '驗收候補會員', gender, birth_date, email_verified_at
                FROM user WHERE user_id = 'zoro' AND email_verified_at IS NOT NULL
            """))
            if insert.rowcount != 1:
                raise RuntimeError("Could not prepare the AT-06 member")
            return

        conn.execute(text("""
            SELECT event_id FROM event WHERE event_id = :event_id AND created_by = 'luffy' AND title LIKE 'AT-06 %'
        """), {"event_id": args.event_id}).scalar_one()
        now = datetime.now(timezone(timedelta(hours=8))).replace(tzinfo=None, microsecond=0)
        if args.action == "read-request":
            row = conn.execute(text("""
                SELECT q.status AS requestStatus, r.status AS registrationStatus, r.closed_result AS closedResult
                FROM cancellation_request q JOIN registration r USING (registration_id)
                WHERE r.event_id = :event_id AND q.request_id = :id
            """), {"event_id": args.event_id, "id": args.record_id}).mappings().one()
            print(json.dumps(dict(row)))
            return
        if args.action == "schedule":
            start = now + PHASES[args.phase]
            result = conn.execute(text("""
                UPDATE event SET start_at = :start, end_at = :end,
                    registration_start_at = :reg_start, registration_end_at = :reg_end
                WHERE event_id = :event_id AND published_at IS NOT NULL
            """), {"event_id": args.event_id, "start": start, "end": start + timedelta(hours=2),
                   "reg_start": now - timedelta(days=2), "reg_end": start - timedelta(hours=2)})
        elif args.action == "handoff":
            # Model the post-transfer roles used by AT-06. The transfer workflow is AT-09.
            result = conn.execute(text("""
                UPDATE event SET owner_id = 'nami' WHERE event_id = :event_id AND owner_id = 'luffy'
            """), {"event_id": args.event_id})
        else:
            result = change_deadline(conn, args, now)
        if result.rowcount != 1:
            raise RuntimeError(f"AT-06 fixture {args.action} did not update exactly one row")


if __name__ == "__main__":
    main()
