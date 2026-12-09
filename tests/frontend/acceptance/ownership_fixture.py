"""Create isolated AT-09 accounts and read ownership evidence from MySQL."""

import argparse
import json

from sqlalchemy import text

from fixture_db import fixture_database


def prepare_members(conn):
    conn.execute(text("""
        UPDATE user SET platform_role = 'ADMIN'
        WHERE user_id = 'sanji' AND email_verified_at IS NOT NULL AND account_status = 'ACTIVE'
    """))
    conn.execute(text("""
        INSERT INTO user (user_id, email, password_hash, real_name, display_name, gender,
                          birth_date, email_verified_at)
        SELECT :id, :email, seed.password_hash, :nickname, :nickname, seed.gender,
               seed.birth_date, seed.email_verified_at
        FROM user AS seed WHERE seed.user_id = 'zoro' AND seed.email_verified_at IS NOT NULL
          AND NOT EXISTS (SELECT 1 FROM user AS existing WHERE existing.user_id = :id)
    """), [
        {"id": "at09-owner", "email": "at09-owner@example.com", "nickname": "驗收停權主辦"},
        {"id": "at09-transfer", "email": "at09-transfer@example.com", "nickname": "驗收交接主辦"},
    ])


def event_evidence(conn, event_id):
    values = {"event": event_id}
    event = conn.execute(text("""
        SELECT owner_id AS ownerId, created_by AS createdBy, start_at AS startAt, end_at AS endAt,
               registration_start_at AS regStartAt, registration_end_at AS regEndAt
        FROM event WHERE event_id = :event AND title LIKE 'AT-09 %'
    """), values).mappings().one()
    notices = conn.execute(text("""
        SELECT n.user_id AS userId, n.title, n.body, n.event_id AS eventId,
               nomination.nomination_id AS nominationId
        FROM notification AS n
        LEFT JOIN ownership_nomination AS nomination
          ON n.source_event_key = CONCAT('ownership-nomination:', nomination.nomination_id)
        WHERE n.event_id = :event OR nomination.event_id = :event
        ORDER BY n.user_id, n.notification_id
    """), values).mappings().all()
    cohosts = conn.execute(text("""
        SELECT user_id AS userId, removed_at IS NULL AS active FROM event_organizer
        WHERE event_id = :event ORDER BY user_id
    """), values).mappings().all()
    transfers = conn.execute(text("""
        SELECT from_owner AS fromOwner, to_owner AS toOwner, admin_id AS adminId,
               transferred_at AS transferredAt, outcome
        FROM ownership_transfer WHERE event_id = :event ORDER BY transferred_at, transfer_id
    """), values).mappings().all()
    return {
        "event": dict(event), "notices": [dict(row) for row in notices],
        "cohosts": [dict(row) for row in cohosts], "transfers": [dict(row) for row in transfers],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("prepare")
    commands.add_parser("event").add_argument("event_id")
    args = parser.parse_args()
    with fixture_database("AT-09") as conn:
        if args.command == "prepare":
            prepare_members(conn)
        else:
            print(json.dumps(event_evidence(conn, args.event_id), default=str))


if __name__ == "__main__":
    main()
