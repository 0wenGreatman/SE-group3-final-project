from pathlib import Path
import re
from sqlalchemy import create_engine, event, inspect, MetaData, text

API_SCHEMA = """
CREATE TABLE IF NOT EXISTS api_rolling_gate (
 gate_key CHAR(64) PRIMARY KEY,
 blocked_until DATETIME NULL,
 cleanup_after DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
 INDEX idx_rolling_gate_cleanup(cleanup_after)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS api_rolling_attempt (
 attempt_id BIGINT AUTO_INCREMENT PRIMARY KEY,
 gate_key CHAR(64) NOT NULL,
 occurred_at DATETIME NOT NULL,
 INDEX(gate_key, occurred_at)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS api_session (
 token_hash CHAR(64) PRIMARY KEY,
 user_id VARCHAR(36) NOT NULL,
 expires_at DATETIME NOT NULL,
 created_at DATETIME NOT NULL,
 FOREIGN KEY (user_id) REFERENCES user(user_id), INDEX(user_id)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS api_rate_limit (
 rate_key CHAR(64) PRIMARY KEY,
 attempts INT NOT NULL,
 expires_at DATETIME NOT NULL
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS api_mail_outbox (
 mail_id VARCHAR(36) PRIMARY KEY,
 recipient VARCHAR(254) NOT NULL,
 subject VARCHAR(200) NOT NULL,
 body TEXT NOT NULL,
 created_at DATETIME NOT NULL,
 sent_at DATETIME NULL,
 attempts INT NOT NULL DEFAULT 0,
 last_error VARCHAR(200) NULL,
 INDEX(sent_at, created_at)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS api_schema_migration (
 version VARCHAR(80) PRIMARY KEY,
 applied_at DATETIME NOT NULL
) ENGINE=InnoDB;
"""


class Database:
    def __init__(self, url):
        # Same cap as the default 5 + 10 overflow, but every connection stays open. Overflow connections close as soon as
        # they are returned, so under steady load each request could pay for a new TLS connection, which slows the
        # requests further until they time out.
        self.engine = create_engine(url, pool_pre_ping=True, isolation_level="READ COMMITTED", pool_size=15, max_overflow=0)

        @event.listens_for(self.engine, "connect")
        def set_timezone(connection, _):
            with connection.cursor() as cursor:
                cursor.execute("SET time_zone = '+08:00'")

        self.meta = MetaData()

    def reflect(self):
        self.meta.reflect(bind=self.engine)

    def table(self, name):
        return self.meta.tables[name]

    def migrate(self):
        # Never run schema.sql directly: its prologue drops the existing database.
        source = Path(__file__).resolve().parents[2] / "database" / "schema.sql"
        schema = re.sub(r"--[^\n]*", "", source.read_text(encoding="utf-8-sig"))
        with self.engine.connect() as conn:
            if conn.scalar(text("SELECT GET_LOCK('joinpal_schema_migration', 30)")) != 1:
                raise RuntimeError("Could not acquire migration lock")
            try:
                for statement in schema.split(";"):
                    statement = statement.strip()
                    if statement.startswith("CREATE TABLE "):
                        conn.exec_driver_sql(statement.replace("CREATE TABLE ", "CREATE TABLE IF NOT EXISTS ", 1))
                    elif statement.startswith("INSERT INTO "):
                        conn.exec_driver_sql(statement.replace("INSERT INTO ", "INSERT IGNORE INTO ", 1))
                    # DROP DATABASE / CREATE DATABASE / USE are intentionally excluded.
                for statement in API_SCHEMA.split(";"):
                    if statement.strip():
                        conn.exec_driver_sql(statement)
                # Additive upgrade for databases created before bounded gate cleanup.
                inspector = inspect(conn)
                if "cleanup_after" not in {c["name"] for c in inspector.get_columns("api_rolling_gate")}:
                    conn.exec_driver_sql("ALTER TABLE api_rolling_gate ADD COLUMN cleanup_after DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP")
                if "idx_rolling_gate_cleanup" not in {i["name"] for i in inspector.get_indexes("api_rolling_gate")}:
                    conn.exec_driver_sql("CREATE INDEX idx_rolling_gate_cleanup ON api_rolling_gate (cleanup_after)")
                # Additive upgrade: F15 cancellation request reason and host review note.
                request_columns = {c["name"] for c in inspector.get_columns("cancellation_request")}
                for column in ("request_reason", "review_note"):
                    if column not in request_columns:
                        conn.exec_driver_sql(f"ALTER TABLE cancellation_request ADD COLUMN {column} VARCHAR(500) NULL")
                if "handling_note" not in {c["name"] for c in inspector.get_columns("report")}:
                    conn.exec_driver_sql("ALTER TABLE report ADD COLUMN handling_note VARCHAR(1000) NULL")
                # Additive upgrade: edit version, so hosts editing at once cannot overwrite each other.
                if "version" not in {c["name"] for c in inspector.get_columns("event")}:
                    conn.exec_driver_sql("ALTER TABLE event ADD COLUMN version INT NOT NULL DEFAULT 1")
                conn.execute(text("INSERT IGNORE INTO api_schema_migration VALUES ('001_week_one_api', NOW())"))
                conn.commit()
            finally:
                conn.execute(text("SELECT RELEASE_LOCK('joinpal_schema_migration')"))
        self.reflect()
