"""Prepare expiry and a suspended demo account in the isolated AT-05 database."""

import argparse
from datetime import datetime, timedelta, timezone

from sqlalchemy import text

from fixture_db import fixture_database


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("suspend-demo")
    expire = commands.add_parser("expire-email-change")
    expire.add_argument("email")
    args = parser.parse_args()

    with fixture_database("AT-05") as conn:
        if args.action == "suspend-demo":
            result = conn.execute(text("""
                UPDATE user SET account_status = 'SUSPENDED'
                WHERE user_id = 'sanji' AND email = 'sanji@example.com'
                    AND email_verified_at IS NOT NULL AND account_status = 'ACTIVE'
            """))
        else:
            now = datetime.now(timezone(timedelta(hours=8))).replace(tzinfo=None, microsecond=0)
            result = conn.execute(text("""
                UPDATE email_verification v JOIN user u ON u.user_id = v.user_id
                SET v.expires_at = :past
                WHERE v.target_email = :email AND v.target_email LIKE 'at05-%-expired@example.com'
                    AND u.email LIKE 'at05-%-original@example.com'
                    AND v.purpose = 'EMAIL_CHANGE' AND v.used_at IS NULL AND v.expires_at > :past
            """), {"email": args.email, "past": now - timedelta(seconds=1)})
        if result.rowcount != 1:
            raise RuntimeError(f"AT-05 fixture {args.action} did not update exactly one row")


if __name__ == "__main__":
    main()
