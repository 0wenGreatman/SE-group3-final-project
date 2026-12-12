"""Save Cloud Run and Cloud SQL utilization series for an acceptance run."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from time import time

import httpx

from sys04_cloud import PROJECT, SOURCE, cloud


def collect(service, start, end, *, diagnostics=False):
    epoch = lambda value: datetime.fromtimestamp(value, timezone.utc).isoformat().replace("+00:00", "Z")
    metrics = {
        "run_cpu": ("run.googleapis.com/container/cpu/utilizations", "cloud_run_revision", "service_name", service),
        "run_memory": ("run.googleapis.com/container/memory/utilizations", "cloud_run_revision", "service_name", service),
        "run_instances": ("run.googleapis.com/container/instance_count", "cloud_run_revision", "service_name", service),
        "sql_cpu": ("cloudsql.googleapis.com/database/cpu/utilization", "cloudsql_database", "database_id", f"{PROJECT}:{SOURCE}"),
        "sql_memory": ("cloudsql.googleapis.com/database/memory/utilization", "cloudsql_database", "database_id", f"{PROJECT}:{SOURCE}"),
    }
    if diagnostics:
        for label, metric in (
            ("run_pending", "request_latency/pending"),
            ("run_execution", "request_latency/user_execution"),
            ("run_concurrency", "container/max_request_concurrencies"),
            ("run_requests", "request_count"),
        ):
            metrics[label] = (f"run.googleapis.com/{metric}", "cloud_run_revision", "service_name", service)
    result = {}
    headers = {"Authorization": f"Bearer {cloud('auth', 'print-access-token')}"}
    with httpx.Client(headers=headers, timeout=15, trust_env=False) as client:
        for label, (metric, kind, field, value) in metrics.items():
            response = client.get(f"https://monitoring.googleapis.com/v3/projects/{PROJECT}/timeSeries",
                params={"filter": f'metric.type="{metric}" AND resource.type="{kind}" AND resource.labels.{field}="{value}"',
                        "interval.startTime": epoch(start), "interval.endTime": epoch(end), "view": "FULL"})
            body = response.json()
            result[label] = {"status": response.status_code, "series": body.get("timeSeries", []),
                             "truncated": bool(body.get("nextPageToken"))}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    parser.add_argument("--service", default="joinpal-final-qa")
    parser.add_argument("--diagnostics", action="store_true", help="Also collect Cloud Run queue and execution metrics")
    args = parser.parse_args()
    root = Path("output/test-runs").resolve()
    directory = (root / args.run_id).resolve()
    if directory.parent != root:
        parser.error("Use a recorded test-run identifier.")
    load = directory / "locust-window.json"
    if load.exists():
        window = json.loads(load.read_text(encoding="utf-8"))
        start, end = window["start"] - 60, window["stop"] + 1
    elif (directory / "environment.json").exists() and (directory / "result.json").exists():
        environment = json.loads((directory / "environment.json").read_text(encoding="utf-8"))
        window = json.loads((directory / "result.json").read_text(encoding="utf-8"))
        anchor = datetime.fromisoformat(environment["utc"]).timestamp() - environment["monotonic"]
        start, end = anchor + window["start"] - window["warmup_seconds"], anchor + window["stopped"] + 1
    else:
        window = json.loads((directory / "schedule.json").read_text(encoding="utf-8"))
        start, end = window["windowStart"] / 1000 - 60, window["windowEnd"] / 1000 + 1
    series = collect(args.service, start, min(end, time()), diagnostics=args.diagnostics)
    (directory / "gcp-metrics.json").write_text(json.dumps(series, indent=2), encoding="utf-8")
    for label, item in series.items():
        print(f"{label}: HTTP {item['status']}, {len(item['series'])} series")
    return int(not all(item["status"] == 200 and item["series"] and not item["truncated"]
                       for label, item in series.items() if label not in {"run_pending", "run_execution"}))


if __name__ == "__main__":
    raise SystemExit(main())
