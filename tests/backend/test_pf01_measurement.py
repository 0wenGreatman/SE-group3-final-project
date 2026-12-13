import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

tests = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(tests), str(tests / "system")]
import run_local
from pf01 import Profile, connection_limit, summarize, validate_snapshot
from pf01_monitor import monitoring_coverage


def scheduled_samples(profile):
    return [dict(scheduled=at, queued=at, sent=at, phase=phase, operation=kind,
                 account=account, latency=.01, outcome="ok", http=200)
            for at, phase, kind, account in profile.operations()]


def test_windows_multiworker_connector_leaves_room_for_other_sockets(monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    assert connection_limit(pilot=False, workers=4) == 384
    assert connection_limit(pilot=False, workers=1) == 2304
    assert connection_limit(pilot=True, workers=4) == 32


def test_steady_error_rates_keep_pre_send_connection_failures():
    profile = Profile(1000, 60, 300, 5, 10)
    samples = scheduled_samples(profile)
    queries = [row for row in samples if row["phase"] == "steady" and row["operation"] != "publish"]
    for round_index in range(60):
        for member in range(round_index, profile.members, 200):
            queries[round_index * profile.members + member].update(
                sent=None, latency=None, http=None, outcome="ClientConnectorError")

    _, actual, facts = summarize(SimpleNamespace(write=lambda *_: None), profile, samples, {"start": 0})

    assert facts["pacing_valid"]
    assert facts["all_accounts_valid"]
    assert facts["pre_send_failures"] == 300
    assert facts["attempted_steady_queries"] == 60_000
    assert facts["steady_error_rate"] == 0
    assert facts["attempt_error_rate"] == .005
    assert sum(value["missing"] for value in actual.values()) == 300


def test_steady_window_requires_success_from_each_account_and_on_time_sends():
    profile = Profile(1000, 60, 300, 5, 10)
    samples = scheduled_samples(profile)
    for row in samples:
        if row["account"] == 999 and row["phase"] == "steady":
            row.update(outcome="business_result", http=401)
    late = next(row for row in samples if row["phase"] == "steady" and row["operation"] == "list")
    late["sent"] = profile.ramp + profile.steady
    publication = next(row for row in samples if row["operation"] == "publish")
    publication["sent"] = publication["scheduled"] + 2

    planned, _, facts = summarize(SimpleNamespace(write=lambda *_: None), profile, samples, {"start": 0})

    assert facts["pacing_valid"]
    assert facts["accounts_with_valid_http_snapshot"] == 999
    assert not facts["all_accounts_valid"]
    assert planned["list"]["outside_window"] == 1
    assert planned["list"]["within_3s"] == 24_000 - 24 - 1
    assert facts["publications_sent_on_schedule"] == 49
    assert not facts["publication_pacing_valid"]


@pytest.mark.parametrize("bad_event", [{"id": [], "categories": []}, {"id": "seed", "categories": 42}])
def test_invalid_event_fields_are_business_failures(bad_event):
    body = {"user": {"id": "user", "verified": True, "active": True},
            "source": "api", "events": [bad_event]}
    assert not validate_snapshot(200, body, SimpleNamespace(id="user"), "search", {"seed"}, {"seed"}, {})


def test_monitoring_requires_each_source_throughout_ramp_and_steady(tmp_path):
    clock = {"start": 0, "steady_start": 10, "steady_end": 40}
    timestamps = [2, 7, 12, 17, 22, 27, 32, 37]
    resources = [dict(at=at, mysql_at=at, docker_at=at, health_at=at) for at in timestamps]
    (tmp_path / "resources.jsonl").write_text("\n".join(map(json.dumps, resources)), encoding="utf-8")
    pool = tmp_path / "pool-123.jsonl"
    other_pool = tmp_path / "pool-456.jsonl"
    complete_pool = "\n".join(json.dumps(dict(at=at)) for at in timestamps)
    other_pool.write_text(complete_pool, encoding="utf-8")
    pool.write_text('{"at": 2}\n{"at": 12}\n', encoding="utf-8")

    coverage = monitoring_coverage(tmp_path, clock, expected_workers=2)
    assert not coverage["complete"]
    assert coverage["phases"]["steady"]["pool-123"]["max_gap_seconds"] == 28

    pool.write_text(complete_pool, encoding="utf-8")
    assert monitoring_coverage(tmp_path, clock, expected_workers=2)["complete"]
    assert not monitoring_coverage(tmp_path, clock, expected_workers=3)["complete"]


@pytest.mark.parametrize(("exit_code", "expected"), [(0, "PASS"), (1, "BLOCKED"), (3, "FAIL")])
def test_runner_distinguishes_invalid_measurement_from_measured_failure(monkeypatch, tmp_path, exit_code, expected):
    monkeypatch.setattr(run_local, "ROOT", tmp_path)
    monkeypatch.setattr(run_local, "run_process", lambda *_: (exit_code, b"result"))
    run = run_local.Run.__new__(run_local.Run)
    run.env, run.logs, run.rows = {}, tmp_path, []

    run.run("PF-01", ["python", "person_b.py"], cwd=tmp_path, error_status="BLOCKED", failure_exit_code=3)

    assert run.rows[0][1] == expected
