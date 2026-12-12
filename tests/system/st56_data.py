"""Synthetic ST-05 tasks and independent MySQL reconciliation."""

from collections import Counter, defaultdict, deque
from dataclasses import dataclass
from datetime import timedelta
import random
import secrets

from app.domain import millis
from app.service import hasher, uid


@dataclass(frozen=True)
class Target:
    event: str
    user: str
    expected: str
    registration: str | None = None


@dataclass
class Actor:
    user: object
    event: str
    tasks: dict
    rng: random.Random


def seed(fixture, count, seed_number):
    rng = random.Random(seed_number)
    member_count = count * 4 // 5
    password = secrets.token_urlsafe(24) + "Aa1!"
    fixture.password_hash = hasher.hash(password)
    # The recovery probe exercises the real login validator, which rejects .test.
    all_users = fixture.users(count + 10, email_domain="example.com")
    members, hosts, probes = all_users[:member_count], all_users[member_count:count], all_users[count:]
    event_rows, registrations = [], []

    def event(host, label, capacity, mode="AUTO", checkin=False):
        start = fixture.at + timedelta(minutes=15) if checkin else None
        row = fixture.event_row(host, f"ST-05 {label}", capacity, mode, start)
        event_rows.append(row)
        return row["event_id"]

    def enroll(event_id, user, status):
        rid = uid()
        registrations.append(dict(registration_id=rid, event_id=event_id, user_id=user.id,
                                  status=status, registered_at=fixture.at - timedelta(hours=1)))
        return rid

    hot = event(hosts[0], "hot", 20)
    recovery_event = event(hosts[0], "recovery", len(probes))
    apply_events = [(event(hosts[i % len(hosts)], f"application-{i}", member_count + 1, mode),
                     "APPROVED" if mode == "AUTO" else "PENDING")
                    for i in range(64) for mode in ["AUTO" if i % 2 == 0 else "MANUAL"]]
    self_events = [event(hosts[i % len(hosts)], f"self-checkin-{i}", member_count, checkin=True)
                   for i in range(24)]
    priority = set(rng.sample(range(len(members)), len(members) // 2))
    actors = dict(member=[], host=[])
    for i, user in enumerate(members):
        choices = [Target(eid, user.id, status) for eid, status in apply_events]
        rng.shuffle(choices)
        if i in priority:
            choices.insert(0, Target(hot, user.id, "HOT"))
        checks = [Target(eid, user.id, "SELF", enroll(eid, user, "APPROVED")) for eid in self_events]
        actors["member"].append(Actor(user, hot, {"apply": deque(choices), "self-checkin": deque(checks)},
                                      random.Random(seed_number + i)))
    # A reviewer/check-in operator receives each pre-existing registration only once.
    # On the small pilot reuse members on different events to keep the ID pairs distinct.
    for i, host in enumerate(hosts):
        reviews, manual = [], []
        for offset in range(0, 48, member_count):
            review_event = event(host, f"review-{i}-{offset}", member_count, "MANUAL")
            for user in members[:min(member_count, 48 - offset)]:
                reviews.append(Target(review_event, user.id, "APPROVED", enroll(review_event, user, "PENDING")))
        for offset in range(0, 24, member_count):
            manual_event = event(host, f"manual-checkin-{i}-{offset}", member_count, checkin=True)
            for user in members[:min(member_count, 24 - offset)]:
                manual.append(Target(manual_event, user.id, "MANUAL", enroll(manual_event, user, "APPROVED")))
        actors["host"].append(Actor(host, reviews[0].event, {"review": deque(reviews), "manual-checkin": deque(manual)},
                                    random.Random(seed_number + member_count + i)))
    with fixture.db.engine.begin() as conn:
        conn.execute(fixture.db.table("event").insert(), event_rows)
        conn.execute(fixture.db.table("event_category").insert(),
                     [dict(event_id=row["event_id"], category_id="CAT-006") for row in event_rows])
        conn.execute(fixture.db.table("registration").insert(), registrations)
    baseline = dict(users=count, verified_sessions=fixture.rows(
        "SELECT COUNT(DISTINCT u.user_id) AS total FROM user u JOIN api_session s USING(user_id) "
        "WHERE u.email_verified_at IS NOT NULL AND u.account_status='ACTIVE' AND s.expires_at > NOW()")[0]["total"],
        roles={role: len(group) for role, group in actors.items()},
        events=len(event_rows), registrations=len(registrations), notifications=0, checkins=0,
        seed=seed_number, planned_first_hot_applicants=len(priority), hot_event=hot,
        windows={key: [min(row[key] for row in event_rows), max(row[key] for row in event_rows)]
                 for key in ("registration_start_at", "registration_end_at", "start_at", "end_at")})
    return actors, probes, password, recovery_event, {row["registration_id"] for row in registrations}, baseline


def reconcile(fixture, baseline, seeded, attempts):
    events = {r["event_id"]: r for r in fixture.rows("SELECT event_id, owner_id, capacity FROM event")}
    registrations = fixture.rows("SELECT registration_id, event_id, user_id, status, reviewed_by, closed_result FROM registration")
    reservations = {r["event_id"]: r["total"] for r in fixture.rows(
        "SELECT event_id, COUNT(*) AS total FROM waitlist_offer "
        "WHERE status='OFFERED' AND resolved_at IS NULL AND expires_at > NOW() GROUP BY event_id")}
    checkins = fixture.rows("SELECT registration_id, operator_id, method, checked_at FROM check_in")
    notes = fixture.rows("SELECT source_event_key, user_id FROM notification")
    reg_by_id = {r["registration_id"]: r for r in registrations}
    new_regs = {(r["event_id"], r["user_id"]): r for r in registrations if r["registration_id"] not in seeded}
    by_check = {r["registration_id"]: r for r in checkins}
    active_pairs = Counter()
    approved = Counter()
    for row in registrations:
        if row["closed_result"] is None and row["status"] in {"APPROVED", "PENDING", "WAITLISTED"}:
            active_pairs[row["event_id"], row["user_id"]] += 1
        if row["closed_result"] is None and row["status"] == "APPROVED":
            approved[row["event_id"]] += 1
    expected_notes, checked_attempts, write_evidence, errors = Counter(), set(), [], []
    for row in attempts:
        target = row["target"]
        op, actor = row["operation"], row["account"]
        if op == "apply":
            actual = new_regs.get((target["event"], target["user"]))
            committed = actual is not None
            if committed:
                expected_notes.update((actual["registration_id"], recipient)
                                      for recipient in (target["user"], events[target["event"]]["owner_id"]))
                expected = ("APPROVED", "WAITLISTED") if target["expected"] == "HOT" else (target["expected"],)
                valid = actual["status"] in expected
                if row["outcome"] == "ok":
                    valid &= actual["registration_id"] == row["response"].get("id")
                    valid &= actual["status"] == row["response"].get("status")
                checked_attempts.add(("apply", actual["registration_id"]))
        elif op == "review":
            actual = reg_by_id.get(target["registration"])
            committed = actual is not None and actual["status"] != "PENDING"
            if committed:
                valid = actual["status"] == "APPROVED" and actual["reviewed_by"] == actor
                expected_notes[f"review:{target['registration']}", target["user"]] += 1
                checked_attempts.add(("review", target["registration"]))
        else:
            actual = by_check.get(target["registration"])
            committed = actual is not None
            if committed:
                valid = actual["method"] == target["expected"] and actual["operator_id"] == actor
                if row["outcome"] == "ok":
                    valid &= millis(actual["checked_at"]) == row["response"].get("checkedAt")
                checked_attempts.add(("checkin", target["registration"]))
        if (committed and not valid) or (row["outcome"] == "ok" and not committed):
            errors.append((op, actor, target["event"], "unexpected_database_result"))
        write_evidence.append(dict(operation=op, account=actor, target=target, outcome=row["outcome"],
                                   committed=committed, database=actual))
    actual_notes = Counter((note["source_event_key"], note["user_id"]) for note in notes)
    expected_writes = ({("apply", row["registration_id"]) for row in new_regs.values()} |
                       {("review", rid) for rid in seeded if reg_by_id[rid]["reviewed_by"] is not None} |
                       {("checkin", row["registration_id"]) for row in checkins})
    unique_checks = {(reg_by_id[r["registration_id"]]["event_id"], reg_by_id[r["registration_id"]]["user_id"])
                     for r in checkins}
    hot = baseline["hot_event"]
    hot_counts = Counter(row["status"] for row in new_regs.values() if row["event_id"] == hot)
    hot_total = sum(hot_counts.values())
    invariants = dict(
        capacity=all(approved[eid] + reservations.get(eid, 0) <= event["capacity"] for eid, event in events.items()),
        unique_registration=max(active_pairs.values(), default=0) <= 1,
        unique_checkin=len(checkins) == len(unique_checks),
        notifications=actual_notes == expected_notes, attributed_writes=checked_attempts == expected_writes,
        write_results=not errors, hot_distribution=hot_counts["APPROVED"] == min(20, hot_total)
        and hot_counts["WAITLISTED"] == max(0, hot_total - 20))
    return dict(checks=invariants, hot_counts=hot_counts, writes=write_evidence,
                errors=errors, unexplained_writes=sorted(expected_writes - checked_attempts),
                unexpected_notes=list((actual_notes - expected_notes).elements()),
                missing_notes=list((expected_notes - actual_notes).elements()),
                counts=dict(registrations=len(registrations), checkins=len(checkins), notifications=len(notes),
                            expected_notifications=sum(expected_notes.values())))
