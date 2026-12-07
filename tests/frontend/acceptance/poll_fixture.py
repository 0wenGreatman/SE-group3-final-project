"""Set up the AT-03 Admin and control its poll deadline in the disposable database."""

import argparse
from datetime import datetime, timedelta, timezone

from sqlalchemy import text

from fixture_db import fixture_database


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("prepare-admin")
    expire = commands.add_parser("expire")
    expire.add_argument("poll_id")
    expire.add_argument("title")
    args = parser.parse_args()

    with fixture_database("AT-03") as conn:
        if args.action == "prepare-admin":
            result = conn.execute(text("""
                UPDATE user SET platform_role = 'ADMIN'
                WHERE user_id = 'sanji' AND email = 'sanji@example.com' AND platform_role = 'USER'
            """))
        else:
            taipei = timezone(timedelta(hours=8))
            deadline = datetime.now(taipei).replace(tzinfo=None, microsecond=0) - timedelta(seconds=1)
            result = conn.execute(text("""
                UPDATE time_poll SET deadline_at = :deadline
                WHERE poll_id = :poll_id AND title = :title AND title LIKE 'AT-03 %'
                    AND creator_id = 'luffy' AND opened_at <= :deadline AND deadline_at > :deadline
            """), {"deadline": deadline, "poll_id": args.poll_id, "title": args.title})
        if result.rowcount != 1:
            raise RuntimeError(f"AT-03 fixture {args.action} did not update exactly one row")


if __name__ == "__main__":
    main()
