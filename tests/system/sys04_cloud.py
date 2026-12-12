"""Restore a synthetic SYS-04 backup into the dedicated Cloud SQL target."""

import argparse
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import secrets
import subprocess
import sys
import time

from google.cloud.sql.connector import Connector
from google.oauth2.credentials import Credentials
import httpx
from sqlalchemy.engine import make_url

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from run_local import ROOT, Run
sys.path.insert(0, str(ROOT / "code/backend"))
from app.domain import now
from app.service import hasher, uid


PROJECT = "project-663e79c1-6672-4984-baf"
REGION = "asia-east1"
OPERATOR = "joinpalsystem@gmail.com"
SOURCE = "joinpal-final-qa-db"
TARGET = "joinpal-final-qa-restore-db"
DATABASE = "joinpal_qa"
RESTORE_SERVICE = "joinpal-final-qa-restore"
SETUP = ROOT / "deploy/gcp/setup-acceptance.ps1"
BASELINE = "b023d4af66afa147587c2d4071ce590cd1ffbf17"


def utc():
    return datetime.now(timezone.utc)


def cloud(*args, timeout=120):
    cli = "gcloud.cmd" if sys.platform == "win32" else "gcloud"
    result = subprocess.run([cli, *args, f"--project={PROJECT}", f"--account={OPERATOR}", "--quiet"],
                            cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
                            timeout=timeout)
    if result.returncode:
        # Command output can contain credentials when fetching a secret.
        raise RuntimeError(f"gcloud {' '.join(args[:3])} exited {result.returncode}.")
    return result.stdout.strip()


def instance(name):
    data = json.loads(cloud("sql", "instances", "describe", name, "--format=json"))
    settings = data["settings"]
    if (name not in {SOURCE, TARGET} or (data["name"], data["region"]) != (name, REGION)
            or settings.get("userLabels", {}).get("purpose") != "final-acceptance"):
        raise ValueError("Refusing to operate on an instance outside the acceptance environment.")
    return data


@contextmanager
def db_connection(name):
    token = cloud("auth", "print-access-token")
    expiry = utc().replace(tzinfo=None) + timedelta(minutes=35)
    secret = "joinpal-final-qa-db-url" if name == SOURCE else "joinpal-final-qa-restore-db-url"
    url = make_url(cloud("secrets", "versions", "access", "latest", f"--secret={secret}"))
    if url.database != DATABASE or not url.query.get("unix_socket", "").endswith(f":{REGION}:{name}"):
        raise ValueError("The database secret does not match the acceptance instance.")
    with Connector(credentials=Credentials(token=token, expiry=expiry), refresh_strategy="lazy") as connector:
        connection = connector.connect(f"{PROJECT}:{REGION}:{name}", "pymysql",
                                       user=url.username, password=url.password, db=DATABASE)
        try:
            yield connection
        finally:
            connection.close()


def insert_member(cursor, email, password_hash):
    user_id = uid()
    cursor.execute(
        "INSERT INTO user (user_id, email, real_name, display_name, gender, birth_date, email_verified_at, password_hash) "
        "VALUES (%s, %s, 'JoinPal Acceptance', 'SYS-04 驗收會員', 'OTHER', '2000-01-01', %s, %s)",
        (user_id, email, now(), password_hash),
    )
    return user_id


def insert_event(cursor, owner, title):
    event_id = uid()
    at = now().replace(second=0)
    start = at + timedelta(days=3)
    cursor.execute(
        "INSERT INTO event (event_id, owner_id, created_by, title, description, region, location, event_type, "
        "visibility, approval_mode, status, capacity, published_at, start_at, end_at, "
        "registration_start_at, registration_end_at) VALUES "
        "(%s,%s,%s,%s,'Synthetic SYS-04 fixture','臺北市','QA','SOCIAL','PUBLIC','AUTO','OPEN',2,%s,%s,%s,%s,%s)",
        (event_id, owner, owner, title, at, start, start + timedelta(hours=2), at - timedelta(days=1),
         start - timedelta(minutes=90)),
    )
    cursor.execute("INSERT INTO event_category (event_id, category_id) VALUES (%s,'CAT-006')", (event_id,))
    return event_id


def evidence(name, title, owner, participant):
    with db_connection(name) as connection, connection.cursor() as cursor:
        cursor.execute("SELECT user_id FROM user WHERE user_id IN (%s,%s) ORDER BY user_id", (owner, participant))
        members = [row[0] for row in cursor.fetchall()]
        cursor.execute("SELECT event_id,title,owner_id,capacity FROM event WHERE title LIKE %s ORDER BY title",
                       (title + "%",))
        events = [list(row) for row in cursor.fetchall()]
        cursor.execute("SELECT r.registration_id,r.event_id,r.user_id,r.status FROM registration r "
                       "JOIN event e ON e.event_id=r.event_id WHERE e.title LIKE %s ORDER BY r.registration_id",
                       (title + "%",))
        registrations = [list(row) for row in cursor.fetchall()]
    return dict(members=members, events=events, registrations=registrations)


def setup(title):
    password = secrets.token_urlsafe(26) + "Aa1!"
    owner_email, member_email = [f"sys04-{uid()}@example.com" for _ in range(2)]
    with db_connection(SOURCE) as connection, connection.cursor() as cursor:
        password_hash = hasher.hash(password)
        owner = insert_member(cursor, owner_email, password_hash)
        member = insert_member(cursor, member_email, password_hash)
        event = insert_event(cursor, owner, title + " before")
        connection.commit()
    return owner, member, event, owner_email, member_email, password


def https_recovery(data, details):
    owner, member, event, owner_email, member_email, password = data
    service = json.loads(cloud("run", "services", "describe", RESTORE_SERVICE, f"--region={REGION}", "--format=json"))
    project_number = cloud("projects", "describe", PROJECT, "--format=value(projectNumber)")
    if not project_number.isdecimal():
        raise ValueError("Could not resolve the restore application's HTTPS origin.")
    origin = f"https://{RESTORE_SERVICE}-{project_number}.{REGION}.run.app"
    template = service["spec"]["template"]
    instance_name = template["metadata"]["annotations"]["run.googleapis.com/cloudsql-instances"]
    if instance_name != f"{PROJECT}:{REGION}:{TARGET}":
        raise ValueError("The validation application must use the restore target only.")
    details["restore_app"] = dict(origin=origin, revision=service["status"]["latestReadyRevisionName"])
    auth = f"Bearer {cloud('auth', 'print-identity-token')}"
    with httpx.Client(base_url=origin, timeout=25, trust_env=False, follow_redirects=False,
                      headers={"Authorization": auth, "X-JoinPal-Request": "1"}) as client:
        first = client.post("/api/auth/login", json=dict(email=owner_email, password=password))
        first_state = client.get("/api/state")
        client.cookies.clear()
        second = client.post("/api/auth/login", json=dict(email=member_email, password=password))
        second_state = client.get("/api/state")
        signup = client.post(f"/api/events/{event}/registrations")
        details["api"] = dict(owner_login=first.status_code, member_login=second.status_code,
                              owner_state=first_state.status_code, member_state=second_state.status_code,
                              registration=signup.status_code)
        first_payload = first_state.json() if first_state.is_success else {}
        second_payload = second_state.json() if second_state.is_success else {}
        payload = signup.json() if signup.is_success else {}
        return dict(login=first.status_code == second.status_code == 200
                    and (first_payload.get("user") or {}).get("id") == owner
                    and (second_payload.get("user") or {}).get("id") == member,
                    query=any(row["id"] == event for row in second_payload.get("events", [])),
                    registration=signup.status_code == 201 and payload.get("status") == "APPROVED",
                    registration_id=payload.get("id"))


def drill(run, details, commit):
    details["stage"] = "preflight"
    source = instance(SOURCE)
    target = instance(TARGET)
    if source["state"] != "RUNNABLE" or target["state"] not in {"RUNNABLE", "PENDING_CREATE"} or target.get("replicaNames"):
        raise ValueError("The isolated source and dedicated restore target must be runnable without target replicas.")
    source_service = json.loads(cloud("run", "services", "describe", "joinpal-final-qa",
                                     f"--region={REGION}", "--format=json"))
    registry = f"{REGION}-docker.pkg.dev/{PROJECT}/joinpal/web"
    digest = cloud("artifacts", "docker", "images", "describe", f"{registry}:{commit}",
                   "--format=value(image_summary.digest)")
    source_image, = [item["image"] for item in source_service["spec"]["template"]["spec"]["containers"]
                     if item["name"] == "app"]
    if not re.fullmatch(r"sha256:[a-f0-9]{64}", digest) or source_image != f"{registry}@{digest}":
        raise ValueError("The restore must use the same application image as the isolated source.")
    details["source_app"] = dict(revision=source_service["status"]["latestReadyRevisionName"], image=source_image)
    backup_config = source["settings"]["backupConfiguration"]
    details["backup_config"] = backup_config
    original = json.loads(cloud("sql", "backups", "list", f"--instance={SOURCE}", "--format=json"))
    details["successful_automatic_backups"] = [
        {key: backup.get(key) for key in ("id", "startTime", "endTime")}
        for backup in original if backup.get("type") == "AUTOMATED" and backup.get("status") == "SUCCESSFUL"
    ]
    title = f"SYS-04 {run.run_id}"
    details["stage"] = "seed"
    data = setup(title)
    owner, member, event, *_ = data
    details["before_backup"] = evidence(SOURCE, title, owner, member)
    details["before_backup_at"] = utc().isoformat()
    details["stage"] = "backup"
    print(f"Creating isolated backup for {run.run_id}", flush=True)
    cloud("sql", "backups", "create", f"--instance={SOURCE}", f"--description={run.run_id}", timeout=900)
    backups = json.loads(cloud("sql", "backups", "list", f"--instance={SOURCE}", "--format=json"))
    backup, = [value for value in backups if value.get("description") == run.run_id
               and value.get("status") == "SUCCESSFUL"]
    details["backup"] = {key: backup.get(key) for key in ("id", "type", "startTime", "endTime", "status")}
    recovery_point = datetime.fromisoformat(backup["startTime"].replace("Z", "+00:00"))
    with db_connection(SOURCE) as connection, connection.cursor() as cursor:
        insert_event(cursor, owner, title + " after")
        connection.commit()
    details["after_backup"] = evidence(SOURCE, title, owner, member)
    failure_at = utc()
    details["failure_at"] = failure_at.isoformat()
    details["rpo_seconds_upper_bound"] = (failure_at - recovery_point).total_seconds()

    # Only the fixed, labelled acceptance restore target is overwritten.
    details["stage"] = "prepare-restore-target"
    if target["state"] == "PENDING_CREATE":
        pending = json.loads(cloud("sql", "operations", "list", f"--instance={TARGET}", "--limit=5", "--format=json"))
        operation, = [item["name"] for item in pending if item.get("operationType") == "CREATE"]
        cloud("sql", "operations", "wait", operation, "--timeout=750", timeout=800)
    if instance(TARGET)["state"] != "RUNNABLE":
        raise ValueError("The restore target did not become runnable.")
    restore_start = time.monotonic()
    details["restore_started_at"] = utc().isoformat()
    details["stage"] = "restore"
    print(f"Restoring backup {backup['id']} to {TARGET}", flush=True)
    cloud("sql", "backups", "restore", str(backup["id"]), f"--backup-instance={SOURCE}",
          f"--restore-instance={TARGET}", timeout=1500)
    details["restore_completed_at"] = utc().isoformat()
    details["stage"] = "restore-app"
    if not run.run("部署獨立還原 App",
                   ["pwsh", "-NoProfile", "-File", str(SETUP.relative_to(ROOT)), "-Stage", "Deploy",
                    "-RestoreTarget", "-Commit", commit], timeout=420)[0]:
        raise RuntimeError("Restored app could not be deployed.")
    details["restored"] = evidence(TARGET, title, owner, member)
    details["stage"] = "functional-verification"
    checks = https_recovery(data, details)
    details["functional_recovery_at"] = utc().isoformat()
    details["rto_seconds"] = round(time.monotonic() - restore_start, 3)
    details["restored_after_api"] = evidence(TARGET, title, owner, member)
    registration_id = checks.pop("registration_id")
    checks.update(
        restored_snapshot=details["restored"] == details["before_backup"]
        and len(details["before_backup"]["members"]) == 2 and len(details["before_backup"]["events"]) == 1
        and len(details["after_backup"]["events"]) == 2 and not details["before_backup"]["registrations"],
        registration_db=details["restored_after_api"]["registrations"] == [[registration_id, event, member, "APPROVED"]],
        retention=backup_config.get("enabled") and backup_config["backupRetentionSettings"]["retainedBackups"] >= 14,
        rpo=0 <= details["rpo_seconds_upper_bound"] <= 86_400,
        rto=details["rto_seconds"] <= 1_800,
    )
    details["stage"] = "finished"
    return checks


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commit", default=BASELINE, help="Application commit deployed on the isolated source")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-f0-9]{40}", args.commit):
        parser.error("--commit must be a full Git SHA")
    run = Run("SYS-04-RESTORE", "JoinPal SYS-04 隔離 Cloud SQL 還原（測試計畫 v1.4）")
    details = dict(run_id=run.run_id, project=PROJECT, region=REGION, source=SOURCE, target=TARGET,
                   application_commit=args.commit)
    try:
        checks = drill(run, details, args.commit)
        details["checks"] = checks
        run.record("SYS-04 還原演練", "PASS" if all(checks.values()) else "FAIL", str(checks))
        if not details["successful_automatic_backups"]:
            run.record("SYS-04 每日自動備份", "BLOCKED", "已設每日排程，待第一份自動備份可查")
        run.record("SYS-04 展示前備份", "BLOCKED", "展示時間待確認；本輪已完成演練用隨選備份")
    except KeyboardInterrupt:
        run.record("SYS-04 還原演練", "BLOCKED", f"執行中斷於 {details.get('stage')}")
    except Exception as error:
        details["error_type"] = type(error).__name__
        run.record("SYS-04 還原演練", "BLOCKED",
                   f"執行中止（{details.get('stage')}，{type(error).__name__}），見去敏階段紀錄")
    finally:
        (run.logs / "restore.json").write_text(json.dumps(details, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        status = run.write_report()
        with run.report.open("a", encoding="utf-8") as report:
            report.write(f"\n- [還原與對帳證據](../test-runs/{run.run_id}/restore.json)\n")
            report.write(f"- 重跑指令 `python tests/system/sys04_cloud.py --commit {args.commit}`。"
                         "來源及可覆寫的獨立還原目的地需先就緒。\n")
    return int(status != "PASS")


if __name__ == "__main__":
    raise SystemExit(main())
