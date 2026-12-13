"""PF-01 open-loop query and publication load against the local full stack."""

import asyncio
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import sys
import time

from pf01_monitor import monitor, monitoring_coverage


QUERIES = ("list", "search", "detail")
MIX = ("list", "search", "detail", "list", "search", "detail", "list", "search", "detail", "list")
SEARCH_WORD = "pf01needle"
OBSERVATION_SECONDS = 10


def connection_limit(pilot, workers):
    if pilot:
        return 32
    if sys.platform == "win32" and workers > 1:
        # Leave room below the Windows selector's per-worker 512-socket limit.
        return 384
    return 2304


@dataclass(frozen=True)
class Profile:
    members: int
    ramp: int
    steady: int
    waves: int
    publishers_per_wave: int

    def operations(self):
        """Yield /api/state requests at 5-second intervals per user."""
        interval = 5
        queue = []
        for member in range(self.members):
            sequence = 0
            offset = self.ramp * (member + 1) / self.members
            while offset < self.ramp:
                queue.append((offset, "ramp", MIX[(member + sequence) % len(MIX)], member))
                sequence += 1
                offset += interval
            for round_ in range(self.steady // interval):
                offset = self.ramp + interval * (round_ + member / self.members)
                queue.append((offset, "steady", MIX[(member + round_) % len(MIX)], member))
        for wave in range(self.waves):
            offset = self.ramp + self.steady * wave / self.waves
            for member in range(wave * self.publishers_per_wave, (wave + 1) * self.publishers_per_wave):
                queue.append((offset, "steady", "publish", member))
        return sorted(queue)


def seed_events(fixture, users):
    events, links, search_ids = [], [], set()
    for index in range(200):
        marker = SEARCH_WORD if index % 4 != 3 else "pf01other"
        event = fixture.event_row(users[index % len(users)], f"PF-01 seed {marker} {index:03}", 50)
        if index % 4 == 1:
            event["region"] = "新北市"
        category = "CAT-001" if index % 4 == 2 else "CAT-006"
        events.append(event)
        links.append(dict(event_id=event["event_id"], category_id=category))
        if index % 4 == 0:
            search_ids.add(event["event_id"])
    with fixture.db.engine.begin() as conn:
        conn.execute(fixture.db.table("event").insert(), events)
        conn.execute(fixture.db.table("event_category").insert(), links)
    return events, search_ids


def event_payload(event, title):
    time_inputs = {"startAt": "start_at", "endAt": "end_at",
                   "regStartAt": "registration_start_at", "regEndAt": "registration_end_at"}
    return dict(publish=True, values=dict(title=title, description=event["description"], region="臺北市",
                location="QA", type="SOCIAL", approvalMode="AUTO", categories=["CAT-006"],
                capacity=50, visibility="PUBLIC",
                **{field: event[column].strftime("%Y-%m-%dT%H:%M") for field, column in time_inputs.items()}))


def matches_search(event):
    content = " ".join(str(event.get(key) or "") for key in ("title", "description", "location")).lower()
    return (SEARCH_WORD in content and event.get("region") == "臺北市"
            and "CAT-006" in (event.get("categories") or []))


def validate_snapshot(code, body, member, kind, seed_ids, expected_search, target):
    user = body.get("user")
    rows = body.get("events")
    if (code != 200 or body.get("source") != "api" or not isinstance(rows, list)
            or not all(isinstance(event, dict) and isinstance(event.get("id"), str)
                       and isinstance(event.get("categories"), list) for event in rows)
            or not isinstance(user, dict) or user.get("id") != member.id
            or user.get("verified") is not True or user.get("active") is not True):
        return False
    if kind == "list":
        matching = [event["id"] for event in rows if event.get("id") in seed_ids
                    and event.get("visibility") == "PUBLIC" and event.get("status") == "OPEN"]
        return len(matching) == len(seed_ids) and set(matching) == seed_ids
    if kind == "search":
        matching = [event.get("id") for event in rows if matches_search(event)]
        return len(matching) == len(expected_search) and set(matching) == expected_search
    matches = [event for event in rows if event.get("id") == target["event_id"]]
    return len(matches) == 1 and all(matches[0].get(key) == target[column] for key, column in
        (("title", "title"), ("ownerId", "owner_id"), ("region", "region"), ("visibility", "visibility")))


async def headers_sent(_session, context, _params):
    markers = context.trace_request_ctx
    markers["sent"] = time.monotonic()
    markers["deadline"].reschedule(asyncio.get_running_loop().time() + OBSERVATION_SECONDS)


async def request(fixture, client, phase, kind, method, path, user, scheduled, validate, payload=None):
    from aiohttp import ClientError

    queued = time.monotonic()
    markers = {"sent": None}
    received = code = failure = os_error = None
    body = {}
    try:
        async with asyncio.timeout(OBSERVATION_SECONDS) as deadline:
            markers["deadline"] = deadline
            headers = {"Cookie": f"joinpal_session={user.token}"}
            async with client.request(method, path, headers=headers, json=payload,
                                      allow_redirects=False, trace_request_ctx=markers) as response:
                code = response.status
                data = await response.read()
                received = time.monotonic()
        body = json.loads(data)
        if not isinstance(body, dict) or not validate(code, body):
            failure = "business_result"
    except (ClientError, TimeoutError, ValueError) as error:
        failure = type(error).__name__
        cause = getattr(error, "os_error", None)
        os_error = getattr(cause, "winerror", None) or getattr(cause, "errno", None)
    end = time.monotonic()
    sent = markers["sent"]
    safe = {"id": body["id"]} if kind == "publish" and isinstance(body, dict) and "id" in body else {}
    sample = dict(operation=kind, phase=phase, method=method, path=path, account=user.id,
                  scheduled=scheduled, queued=queued, sent=sent, received=received, finished=end,
                  latency=((received if received is not None else end) - sent if sent is not None else None),
                  http=code, outcome=failure or "ok", socket_error=os_error, response=safe)
    fixture.samples.write(json.dumps(sample) + "\n")
    return sample


async def drive(fixture, client, users, events, search_ids, plan, clock):
    seed_ids = {row["event_id"] for row in events}
    results = []
    titles = {member: f"PF-01 publish {fixture.run_id} {member:04}" for _, _, kind, member in plan if kind == "publish"}
    payloads = {member: event_payload(events[0], title) for member, title in titles.items()}
    start = clock["start"]

    async def execute(offset, phase, kind, index):
        user = users[index]
        if kind == "publish":
            sample = await request(fixture, client, phase, kind, "POST", "/api/events", user,
                                   start + offset, payload=payloads[index],
                                   validate=lambda code, body: code == 201 and isinstance(body.get("id"), str))
        else:
            target = events[index % len(events)]
            sample = await request(fixture, client, phase, kind, "GET", "/api/state", user, start + offset,
                                   validate=lambda code, body: validate_snapshot(
                                       code, body, user, kind, seed_ids, search_ids, target))
        results.append(sample)

    async with asyncio.TaskGroup() as group:
        position = 0
        while position < len(plan):
            await asyncio.sleep(max(0, start + plan[position][0] - time.monotonic()))
            ready = time.monotonic() - start
            while position < len(plan) and plan[position][0] <= ready + 0.001:
                group.create_task(execute(*plan[position]))
                position += 1
    return results, {users[index].id: title for index, title in titles.items()}


def metric(samples, window=None):
    sent = [row for row in samples if row["sent"] is not None]
    eligible = [row for row in sent if window is None or window[0] <= row["sent"] < window[1]]
    delays = sorted(row["latency"] for row in eligible if row["outcome"] == "ok")
    failed_sent = sum(row["outcome"] != "ok" for row in sent)
    unsent = len(samples) - len(sent)
    rank = math.ceil(0.95 * len(samples))
    within = sum(value <= 3 for value in delays)
    return dict(planned=len(samples), sent=len(sent), missing=unsent,
                ok=len(delays), failed_sent=failed_sent, outside_window=len(sent) - len(eligible),
                error_rate=failed_sent / len(sent) if sent else None,
                attempt_error_rate=(failed_sent + unsent) / len(samples) if samples else None,
                within_3s=within, within_3s_rate=within / len(samples) if samples else 0,
                p95_seconds=round(delays[rank - 1], 5) if 0 < rank <= len(delays) else ">10",
                http=dict(Counter(str(row["http"]) for row in sent)),
                outcomes=dict(Counter(row["outcome"] for row in samples)),
                max_dispatch_lag_seconds=max((row["queued"] - row["scheduled"] for row in samples), default=0),
                max_send_lag_seconds=max((row["sent"] - row["scheduled"] for row in sent), default=0))


def summarize(fixture, profile, samples, clock):
    steady_start = clock["start"] + profile.ramp
    end = steady_start + profile.steady
    actual = defaultdict(Counter)
    expected_steady = [row for row in samples if row["phase"] == "steady"]
    steady_queries = [row for row in expected_steady if row["operation"] in QUERIES]
    attempts = [row for row in samples if row["operation"] in QUERIES
                and steady_start <= (row["sent"] if row["sent"] is not None else row["queued"]) < end]
    sent_steady = [row for row in attempts if row["sent"] is not None]
    for row in samples:
        if row["sent"] is not None:
            actual[math.floor(row["sent"] - clock["start"])][row["operation"]] += 1
    fixture.write("throughput.json", [
        dict(second=second, phase="ramp" if second < profile.ramp else
             "steady" if second < profile.ramp + profile.steady else "drain",
             sent={name: actual[second][name] for name in (*QUERIES, "publish")})
        for second in range(min([0, *actual]), max([profile.ramp + profile.steady - 1, *actual]) + 1)])
    metrics = {kind: metric([row for row in expected_steady if row["operation"] == kind], (steady_start, end))
               for kind in (*QUERIES, "publish")}
    # Requests that fail before sending headers still count as attempts in their start window.
    actual_metrics = {kind: metric([row for row in attempts if row["operation"] == kind]) for kind in QUERIES}
    planned = profile.members * profile.steady // 5
    expected_accounts = {row["account"] for row in steady_queries}
    active_accounts = {row["account"] for row in sent_steady}
    correct_accounts = {row["account"] for row in sent_steady if row["outcome"] == "ok"}
    spill = sum(not (row["sent"] is not None and steady_start <= row["sent"] < end) for row in steady_queries)
    bucket_scores = [
        sum(sum(actual[second][op] for op in QUERIES) for second in range(begin, begin + 5))
        for begin in range(profile.ramp, profile.ramp + profile.steady, 5)]
    target_bucket = profile.members
    # The plan says approximately 200/s. State the numeric tolerances used for
    # local driver validation independently of the product thresholds.
    pacing = (len(steady_queries) == planned and active_accounts == expected_accounts
              and len(expected_accounts) == profile.members
              and abs(len(sent_steady) - planned) <= math.ceil(planned * .01)
              and spill <= math.ceil(planned * .01)
              and all(abs(count - target_bucket) <= max(2, math.ceil(target_bucket * .05))
                      for count in bucket_scores))
    publications = [row for row in expected_steady if row["operation"] == "publish"]
    paced_publications = sum(row["sent"] is not None and steady_start <= row["sent"] < end
                             and row["sent"] < row["scheduled"] + 1 for row in publications)
    errors = sum(row["outcome"] != "ok" for row in sent_steady)
    pre_send_failures = len(attempts) - len(sent_steady)
    facts = dict(planned_steady_queries=planned, attempted_steady_queries=len(attempts),
                 sent_steady_queries=len(sent_steady), pre_send_failures=pre_send_failures,
                 steady_query_rps=len(sent_steady) / profile.steady, steady_failures=errors,
                 steady_error_rate=errors / len(sent_steady) if sent_steady else None,
                 attempt_error_rate=(errors + pre_send_failures) / len(attempts) if attempts else None,
                 missing_or_outside_steady=spill, participating_accounts=len(active_accounts),
                 accounts_with_valid_http_snapshot=len(correct_accounts & expected_accounts),
                 all_accounts_valid=correct_accounts == expected_accounts,
                 publications_sent_on_schedule=paced_publications,
                 publication_pacing_valid=paced_publications == profile.waves * profile.publishers_per_wave,
                 expected_queries_per_5s=target_bucket, min_queries_per_5s=min(bucket_scores),
                 max_queries_per_5s=max(bucket_scores), pacing_valid=pacing)
    return metrics, actual_metrics, facts


async def pf01(fixture, pilot):
    try:
        import aiohttp
    except ImportError:
        sys.path.append(str(Path(__file__).resolve().parents[2] / "output/test-runs/.pf01-deps"))
        import aiohttp

    profile = Profile(20, 5, 15, 1, 2) if pilot else Profile(1000, 60, 300, 5, 10)
    expected_workers = int(os.environ["JOINPAL_B_APP_WORKERS"])
    users = fixture.users(profile.members)
    events, search_ids = seed_events(fixture, users)
    baseline = fixture.rows("SELECT COUNT(DISTINCT u.user_id) AS total FROM user u JOIN api_session s USING(user_id) "
                            "WHERE u.email_verified_at IS NOT NULL AND u.account_status='ACTIVE' AND s.expires_at > NOW()")[0]["total"]
    before = fixture.rows("SELECT event_id, title, owner_id, created_by, published_at FROM event ORDER BY title")
    plan = profile.operations()
    trace = aiohttp.TraceConfig()
    trace.on_request_headers_sent.append(headers_sent)
    limit = connection_limit(pilot, expected_workers)
    async with aiohttp.ClientSession(base_url=fixture.origin, trace_configs=[trace], trust_env=False,
                                     cookie_jar=aiohttp.DummyCookieJar(), connector=aiohttp.TCPConnector(limit=limit),
                                     headers={"X-JoinPal-Request": "1", "Origin": fixture.origin}) as client:
        # aiohttp 3.13.3 otherwise retries a disconnected idempotent request internally.
        client._retry_connection = False
        with monitor(fixture, expected_workers) as resource_samples:
            clock = dict(monotonic=time.monotonic(), utc=datetime.now(timezone.utc).isoformat())
            clock["start"] = clock["monotonic"] + 3
            clock["steady_start"] = clock["start"] + profile.ramp
            clock["steady_end"] = clock["steady_start"] + profile.steady
            fixture.write("schedule.json", dict(clock=clock, workload=vars(profile), warmup=False,
                          generator="open loop", transport=f"aiohttp {aiohttp.__version__}", connection_limit=limit,
                          send_clock="headers write hook on acquired socket", automatic_retries=False,
                          query_period_seconds=5, publication_wave_offsets=[
                              profile.steady * index / profile.waves for index in range(profile.waves)]))
            samples, expected = await drive(fixture, client, users, events, search_ids, plan, clock)
    after = fixture.rows("SELECT event_id, title, owner_id, created_by, published_at FROM event ORDER BY title")
    seeded_ids = {row["event_id"] for row in before}
    new = [row for row in after if row["event_id"] not in seeded_ids]
    publications = [row for row in samples if row["operation"] == "publish"]
    recorded = {row["account"]: row["response"].get("id") for row in publications if row["outcome"] == "ok"}
    matches = [(row["owner_id"], row["title"]) for row in new
               if row["owner_id"] == row["created_by"] and row["published_at"]
               and recorded.get(row["owner_id"]) == row["event_id"]]
    changes_match = (len(new) == len(matches) == len(expected) == len(recorded)
                     and dict(matches) == expected and len(after) == len(before) + len(expected))
    fixture.write("reconciliation.json", dict(seed_verified_sessions=baseline, before=before, new_events=new,
                  expected_publications=expected, http_publication_ids=recorded, after_count=len(after),
                  duplicate_new_titles=len(new) - len({row["title"] for row in new}), exact_match=changes_match))
    metrics, actual, facts = summarize(fixture, profile, samples, clock)
    coverage = monitoring_coverage(fixture.output, clock, expected_workers)
    measurement = dict(seed=baseline == profile.members and len(before) == 200,
                       pacing=facts["pacing_valid"],
                       publication_pacing=facts["publication_pacing_valid"],
                       monitoring=not resource_samples["observer_error"] and coverage["complete"])
    checks = dict(**measurement, account_snapshots=facts["all_accounts_valid"],
                  query_errors=facts["steady_error_rate"] is not None and facts["steady_error_rate"] <= .001
                  and facts["attempt_error_rate"] <= .001,
                  timings=all(value["within_3s_rate"] >= .95 for value in metrics.values()),
                  publications=changes_match and metrics["publish"]["ok"] == len(expected))
    verdict = "BLOCKED" if not all(measurement.values()) else "PASS" if all(checks.values()) else "FAIL"
    return dict(case="PF-01", pilot=pilot, workload=vars(profile), clock=clock, checks=checks, verdict=verdict,
                pacing=facts, planned_window_metrics=metrics, actual_steady_query_metrics=actual,
                monitoring={**resource_samples, "coverage": coverage}, publications=dict(
                    planned=len(expected), stored=len(new), http_ok=len(recorded), matched=len(matches),
                    events_before=len(before), events_after=len(after)))
