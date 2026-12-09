"""Arrange timeline boundaries and read committed AT-10 evidence in isolated MySQL."""

import argparse
from datetime import datetime, timedelta, timezone
import json
from uuid import uuid4

from sqlalchemy import text

from fixture_db import fixture_database


def prepare_members(conn):
    conn.execute(text("""
        INSERT INTO user (user_id, email, password_hash, real_name, display_name, gender,
                          birth_date, email_verified_at)
        SELECT :id, :email, seed.password_hash, :nickname, :nickname, seed.gender,
               seed.birth_date, seed.email_verified_at
        FROM user AS seed WHERE seed.user_id = 'zoro' AND seed.email_verified_at IS NOT NULL
          AND NOT EXISTS (SELECT 1 FROM user AS existing WHERE existing.user_id = :id)
    """), [
        {"id": "at10-pending", "email": "at10-pending@example.com", "nickname": "驗收待審會員"},
        {"id": "at10-waiting", "email": "at10-waiting@example.com", "nickname": "驗收候補會員"},
        {"id": "at10-ineligible", "email": "at10-ineligible@example.com", "nickname": "驗收資格變更主辦"},
    ])


def event_evidence(conn, event_id):
    values = {"event": event_id}
    event = conn.execute(text("""
        SELECT owner_id AS ownerId, created_by AS createdBy, start_at AS startAt, end_at AS endAt,
               registration_start_at AS regStartAt, registration_end_at AS regEndAt,
               registration_closed_early_at AS earlyClosedAt, takedown_reason AS takedownReason
        FROM event WHERE event_id = :event AND title LIKE 'AT-10 %'
    """), values).mappings().one()
    logs = conn.execute(text("""
        SELECT actor_id AS actorId, action, outcome, summary, before_state AS beforeState, after_state AS afterState
        FROM audit_log WHERE target_type = 'EVENT' AND target_id = :event
          AND action IN ('TAKE_DOWN_EVENT','TRANSFER_OWNER','REOPEN_EVENT')
        ORDER BY occurred_at, log_id
    """), values).mappings().all()
    notices = conn.execute(text("""
        SELECT user_id AS userId, title, body FROM notification
        WHERE event_id = :event
        ORDER BY user_id, notification_id
    """), values).mappings().all()
    transfers = conn.execute(text("""
        SELECT from_owner AS fromOwner, to_owner AS toOwner, admin_id AS adminId, outcome
        FROM ownership_transfer WHERE event_id = :event ORDER BY transferred_at, transfer_id
    """), values).mappings().all()
    offers = conn.execute(text("""
        SELECT offer_id AS id, registration_id AS registrationId, status,
               expires_at AS expiresAt, resolved_at AS resolvedAt
        FROM waitlist_offer WHERE event_id = :event ORDER BY issued_at, offer_id
    """), values).mappings().all()
    return {
        "event": dict(event), "notices": [dict(row) for row in notices],
        "logs": [{**row, "beforeState": json.loads(row["beforeState"]) if row["beforeState"] else None,
                  "afterState": json.loads(row["afterState"]) if row["afterState"] else None} for row in logs],
        "transfers": [dict(row) for row in transfers], "offers": [dict(row) for row in offers],
    }


def arrange(conn, args):
    now = datetime.now(timezone(timedelta(hours=8))).replace(tzinfo=None, microsecond=0)
    values = {"event": args.event_id}
    conn.execute(text("""
        SELECT event_id FROM event WHERE event_id = :event AND title LIKE 'AT-10 %'
          AND status = 'TAKEN_DOWN' AND published_at IS NOT NULL
    """), values).one()
    if args.command == "past-cutoff":
        conn.execute(text("UPDATE event SET registration_end_at = :end WHERE event_id = :event"),
                     {**values, "end": now - timedelta(minutes=1)})
    elif args.command == "past-end":
        conn.execute(text("""
            UPDATE event SET registration_start_at = :reg_start, registration_end_at = :reg_end,
                start_at = :start, end_at = :end WHERE event_id = :event
        """), {**values, "reg_start": now - timedelta(days=1), "reg_end": now - timedelta(hours=4),
               "start": now - timedelta(hours=2), "end": now})
    else:
        values["registration"] = args.reg_id
        member = conn.execute(text("""
            SELECT user_id FROM registration WHERE registration_id = :registration
              AND event_id = :event AND status = 'WAITLISTED'
        """), values).scalar_one()
        offer_id = str(uuid4())
        conn.execute(text("""
            INSERT INTO waitlist_offer (offer_id, event_id, invitee_id, registration_id, offer_type,
                                        status, issued_at, expires_at)
            VALUES (:offer, :event, :member, :registration, 'WAITLIST', 'OFFERED', :issued, :expires)
        """), {**values, "offer": offer_id, "member": member,
               "issued": now - timedelta(hours=13), "expires": now - timedelta(hours=1)})
        print(json.dumps({"offerId": offer_id}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("prepare")
    for command in ("event", "past-cutoff", "past-end", "expired-offer"):
        target = commands.add_parser(command)
        target.add_argument("event_id")
        if command == "expired-offer":
            target.add_argument("reg_id")
    args = parser.parse_args()
    with fixture_database("AT-10") as conn:
        if args.command == "prepare":
            prepare_members(conn)
        elif args.command == "event":
            print(json.dumps(event_evidence(conn, args.event_id), default=str))
        else:
            arrange(conn, args)


if __name__ == "__main__":
    main()
