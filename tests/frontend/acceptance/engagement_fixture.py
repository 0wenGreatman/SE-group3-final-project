"""Prepare two additional verified members for AT-07's announcement audience."""

from sqlalchemy import bindparam, text

from fixture_db import fixture_database


def main():
    members = [
        {"id": "at07-rejected", "email": "at07-rejected@example.com", "name": "驗收拒絕會員"},
        {"id": "at07-cancelled", "email": "at07-cancelled@example.com", "name": "驗收取消會員"},
    ]
    with fixture_database("AT-07") as conn:
        conn.execute(text("""
            INSERT INTO user (user_id, email, password_hash, real_name, display_name, gender,
                              birth_date, email_verified_at)
            SELECT :id, :email, seed.password_hash, :name, :name, seed.gender,
                   seed.birth_date, seed.email_verified_at
            FROM user AS seed
            WHERE seed.user_id = 'zoro' AND seed.email_verified_at IS NOT NULL
              AND NOT EXISTS (SELECT 1 FROM user AS existing WHERE existing.user_id = :id)
        """), members)
        verify_members = text("""
            SELECT user_id, email FROM user
            WHERE user_id IN :ids AND email_verified_at IS NOT NULL
        """).bindparams(bindparam("ids", expanding=True))
        expected = {member["id"]: member["email"] for member in members}
        created = dict(conn.execute(verify_members, {"ids": list(expected)}).all())
        if created != expected:
            raise RuntimeError("Could not prepare both AT-07 members")


if __name__ == "__main__":
    main()
