"""Compare Cloud Run's request log against a marked PF arrival-rate run."""

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from sys04_cloud import cloud


def utc(epoch):
    return datetime.fromtimestamp(epoch, timezone.utc).isoformat().replace("+00:00", "Z")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    parser.add_argument("--service", required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"local-[0-9]{8}-[0-9]{6}-[a-f0-9]{6}", args.run_id):
        parser.error("Expected a recorded acceptance run identifier.")
    if not re.fullmatch(r"joinpal-final-qa-pf-[a-z][a-z0-9]{0,10}", args.service):
        parser.error("Expected an isolated performance service name.")
    run = Path("output/test-runs") / args.run_id
    window = json.loads((run / "schedule.json").read_text(encoding="utf-8"))
    start, end = (window[key] / 1000 for key in ("windowStart", "windowEnd"))
    clauses = [
        'resource.type="cloud_run_revision"',
        f'resource.labels.service_name="{args.service}"',
        'log_id("run.googleapis.com/requests")',
        f'httpRequest.requestUrl:"qa_load={args.run_id}"',
        f'timestamp>="{utc(start - 60)}"', f'timestamp<="{utc(end + 60)}"',
    ]
    limit = 85000
    rows = json.loads(cloud("logging", "read", " AND ".join(clauses), f"--limit={limit}",
                            "--format=json(timestamp,httpRequest.requestUrl,httpRequest.status,httpRequest.latency)",
                            timeout=300))
    counters = {"state": Counter(), "publish": Counter()}
    cadence = Counter()
    for row in rows:
        when = datetime.fromisoformat(row["timestamp"]).timestamp()
        if not start <= when < end:
            continue
        request = row["httpRequest"]
        if urlsplit(request["requestUrl"]).path == "/api/state":
            counters["state"][str(request["status"])] += 1
            cadence[int(when - start)] += 1
        else:
            counters["publish"][str(request["status"])] += 1
    result = dict(run_id=args.run_id, service=args.service, collected=len(rows), capped=len(rows) == limit,
                  hold_status_counts={category: dict(counts) for category, counts in counters.items()},
                  state_per_second=[cadence[second] for second in range(300)])
    raw = run / "gcp-ingress-requests.json"
    raw.write_text(json.dumps(rows, separators=(",", ":")) + "\n", encoding="utf-8")
    (run / "gcp-ingress-summary.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"{len(rows)} Cloud Run records, cap reached {result['capped']}; hold {result['hold_status_counts']}")
    return int(not rows or result["capped"])


if __name__ == "__main__":
    raise SystemExit(main())
