"""Run schema regression tests in a disposable MySQL container.

Requires Python 3 and a running Docker engine. No host ports are published and
no existing database is used. Docker downloads the image if needed.
"""

import itertools
import os
from pathlib import Path
import re
import subprocess
import time
import unittest
import uuid


IMAGE = "mysql:26.10.0"
SCHEMA = Path(__file__).resolve().parents[2] / "code" / "database" / "schema.sql"
ENVIRONMENT_ERROR = "Schema test environment unavailable"


class SchemaConstraints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.container = os.getenv("JOINPAL_SCHEMA_CONTAINER", "joinpal-schema-test-" + uuid.uuid4().hex)
        if not re.fullmatch(r"joinpal-schema-test-[a-f0-9]{32}", cls.container):
            raise ValueError("Invalid schema test container name")
        cls.ids = itertools.count()
        # A failed start can still leave a created container behind.
        cls.addClassCleanup(cls.remove_container)
        start = subprocess.run(
            ["docker", "run", "--detach", "--name", cls.container,
             "--network", "none", "--tmpfs", "/var/lib/mysql",
             "--env", "MYSQL_ALLOW_EMPTY_PASSWORD=yes", IMAGE],
            capture_output=True, text=True,
        )
        if start.returncode:
            raise RuntimeError(f"{ENVIRONMENT_ERROR}: {start.stderr}")
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            # TCP waits for the final server, not the temporary initialization server.
            if cls.sql("SELECT 1", database=False).returncode == 0:
                break
            time.sleep(1)
        else:
            logs = subprocess.run(
                ["docker", "logs", cls.container], capture_output=True, text=True,
            )
            raise RuntimeError(f"{ENVIRONMENT_ERROR}: MySQL did not start\n{logs.stdout}{logs.stderr}")
        cls.require_success(cls.sql(SCHEMA.read_text(encoding="utf-8"), database=False))
        cls.require_success(cls.sql("""
            INSERT INTO `user`
                (user_id, email, password_hash, real_name, display_name, gender, birth_date)
            VALUES ('test-user', 'test@example.com', 'unused', 'Test', 'Test', 'OTHER', '2000-01-01');
            INSERT INTO event (event_id, created_by, owner_id, title)
            VALUES ('test-event', 'test-user', 'test-user', 'Valid title');
            INSERT INTO report
                (report_id, reporter_id, reason_id, target_event_id, explanation, created_at)
            VALUES ('test-report', 'test-user', 'RR-001', 'test-event', 'Valid explanation', NOW());
        """))

    @classmethod
    def remove_container(cls):
        result = subprocess.run(
            ["docker", "rm", "--force", "--volumes", cls.container],
            capture_output=True, text=True,
        )
        if result.returncode and "No such container" not in result.stderr:
            raise RuntimeError("Could not remove test container: " + result.stderr)

    @classmethod
    def sql(cls, statement, database=True):
        command = ["docker", "exec", "--interactive", cls.container, "mysql",
                   "--protocol=tcp", "--host=127.0.0.1", "--user=root",
                   "--default-character-set=utf8mb4", "--binary-mode",
                   "--batch", "--skip-column-names"]
        if database:
            command.append("event_registration")
        return subprocess.run(command, input=statement, capture_output=True,
                              text=True, encoding="utf-8", timeout=30)

    @staticmethod
    def require_success(result):
        if result.returncode:
            raise AssertionError(result.stderr)

    @staticmethod
    def literal(value):
        # Hex literals keep test input independent of SQL escaping and sql_mode.
        return "CONVERT(X'" + value.encode("utf-8").hex() + "' USING utf8mb4)"

    def assert_rejected(self, statement, error, constraint=None):
        result = self.sql(statement)
        self.assertNotEqual(result.returncode, 0, "Unexpectedly accepted: " + statement)
        self.assertIn("ERROR " + str(error) + " ", result.stderr)
        if constraint:
            self.assertIn(constraint, result.stderr)

    def insert_text(self, table, value):
        row_id = "case-" + str(next(self.ids))
        if table == "event":
            return ("INSERT INTO event (event_id, created_by, owner_id, title) "
                    f"VALUES ('{row_id}', 'test-user', 'test-user', {value})")
        return ("INSERT INTO report (report_id, reporter_id, reason_id, target_event_id, "
                "explanation, created_at) "
                f"VALUES ('{row_id}', 'test-user', 'RR-001', 'test-event', {value}, NOW())")

    def test_schema_and_seeds(self):
        result = self.sql("""
            SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = DATABASE();
            SELECT COUNT(*) FROM information_schema.referential_constraints
                WHERE constraint_schema = DATABASE();
            SELECT COUNT(*) FROM category;
            SELECT COUNT(*) FROM report_reason;
        """)
        self.require_success(result)
        self.assertEqual(result.stdout.splitlines(), ["29", "65", "9", "6"])

    def test_ownership_nomination_recipient_and_state_constraints(self):
        self.require_success(self.sql("""
            INSERT INTO `user` (user_id, email, password_hash, real_name, display_name, gender, birth_date)
            VALUES ('test-nominee', 'nominee@example.com', 'unused', 'Test', 'Nominee', 'OTHER', '2000-01-01');
        """))

        def insert(row_id, candidate="test-nominee", basis="OWNER_CONSENT", status="PENDING"):
            return f"""
                INSERT INTO ownership_nomination
                    (nomination_id, event_id, event_title, current_owner, candidate_id,
                     admin_id, basis, reason, requires_cohost, status, created_at)
                VALUES ('{row_id}', 'test-event', 'Valid title', 'test-user', '{candidate}',
                        'test-user', '{basis}', 'Recorded consent', FALSE, '{status}', NOW());
            """

        self.require_success(self.sql(insert("valid-nomination")))
        self.assert_rejected(insert("nominate-owner", candidate="test-user"), 3819, "chk_ownership_nomination_not_owner")
        self.assert_rejected(insert("missing-candidate", candidate="missing-user"), 1452, "fk_ownership_nomination_candidate")
        self.assert_rejected(insert("invalid-basis", basis="UNSUPPORTED"), 3819, "chk_ownership_nomination_basis")
        self.assert_rejected(insert("invalid-status", status="UNSUPPORTED"), 3819)
        self.assert_rejected(insert("no-response", status="ACCEPTED"), 3819, "chk_ownership_nomination_response")

    def test_required_text_rejects_blank_inserts_and_updates(self):
        for table, column, constraint in (
            ("event", "title", "chk_event_title_nonblank"),
            ("report", "explanation", "chk_report_explanation_nonblank"),
        ):
            for value in ("", "   ", "\t", "\r\n", "\u00a0", "\u3000", " \t\n\u3000"):
                with self.subTest(table=table, value=repr(value)):
                    literal = self.literal(value)
                    self.assert_rejected(self.insert_text(table, literal), 3819, constraint)
                    self.assert_rejected(
                        f"UPDATE {table} SET {column} = {literal} WHERE {table}_id = 'test-{table}'",
                        3819, constraint,
                    )

    def test_required_text_accepts_unicode_and_length_boundaries(self):
        for table, limit in (("event", 100), ("report", 1000)):
            for value in ("x", "活動", "\U0001f389" * limit, " \u3000有效內容\u3000 "):
                with self.subTest(table=table, length=len(value)):
                    self.require_success(self.sql(self.insert_text(table, self.literal(value))))
            self.assert_rejected(self.insert_text(table, "NULL"), 1048)
            self.assert_rejected(self.insert_text(table, self.literal("字" * (limit + 1))), 1406)

    def test_registration_deadline_boundary(self):
        for end, accepted in (("10:30:00", True), ("10:31:00", False), ("08:59:00", False)):
            with self.subTest(end=end):
                statement = f"""
                    UPDATE event SET start_at = '2030-01-01 12:00:00',
                        end_at = '2030-01-01 13:00:00',
                        registration_start_at = '2030-01-01 09:00:00',
                        registration_end_at = '2030-01-01 {end}'
                    WHERE event_id = 'test-event'
                """
                if accepted:
                    self.require_success(self.sql(statement))
                else:
                    self.assert_rejected(statement, 3819, "chk_event_registration_time")


if __name__ == "__main__":
    unittest.main(verbosity=2)
