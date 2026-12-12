"""Prepare the PF-01 Go arrival-rate driver and reconcile its sanitized samples."""

import argparse
import asyncio
from collections import Counter
import json
from pathlib import Path
import subprocess
import time

QUERY_MIX = ("list",) * 4 + ("search",) * 3 + ("detail",) * 3
DEFAULT_DRIVER = Path("output/test-runs/tools/pf-arrival.exe")


def scheduled_queries(seconds, ramp_seconds):
    planned = 0
    for second in range(-ramp_seconds, seconds):
        fraction = (ramp_seconds + second + 1) / ramp_seconds if second < 0 else 1
        count = round(200 * fraction)
        active = max(1, round(1000 * fraction))
        for index in range(count):
            yield dict(OffsetMS=second * 1000 + index * 1000 // count,
                       Operation=QUERY_MIX[planned % 10], Account=((second + ramp_seconds) * 200 + index) % active,
                       Target=planned % 200)
            planned += 1


async def measure_arrival(fixture, users, events, start_ms, driver, payload_factory):
    tasks = list(scheduled_queries(300, 60))
    tasks.extend(dict(OffsetMS=(index // 10) * 60000, Operation="publish", Account=900 + index,
                      Target=0, Payload=payload_factory(fixture, index)) for index in range(50))
    tasks.sort(key=lambda task: task["OffsetMS"])
    config = dict(Origin=fixture.origin, Authorization=fixture.authorization,
                  Marker=fixture.run_id, HoldMS=start_ms, Tasks=tasks,
                  Accounts=[dict(ID=user.id, Token=user.token) for user in users],
                  Activities=[dict(ID=row["event_id"], Title=row["title"]) for row in events])
    evidence = fixture.output / "arrival-http.jsonl"
    with evidence.open("wb") as raw, (fixture.output / "arrival.log").open("wb") as diagnostic:
        process = await asyncio.create_subprocess_exec(str(driver.resolve()),
                    stdin=asyncio.subprocess.PIPE, stdout=raw, stderr=diagnostic)
        try:
            await asyncio.wait_for(process.communicate(json.dumps(config).encode()), 420)
        finally:
            if process.returncode is None:
                process.kill()
                await process.wait()
    if process.returncode:
        raise RuntimeError("Independent arrival-rate process did not finish.")
    return [json.loads(line) for line in evidence.read_text(encoding="utf-8").splitlines()]


def calibrate(driver, output):
    output.mkdir(parents=True, exist_ok=False)
    server = subprocess.Popen([str(driver.resolve()), "--calibration-server"], stdout=subprocess.PIPE,
                              text=True)
    try:
        origin = "http://" + server.stdout.readline().strip()
        start_ms = int(time.time() * 1000) + 4000
        config = dict(Origin=origin, Marker="calibration", HoldMS=start_ms,
                      Accounts=[dict(ID=f"user-{i}", Token=f"user-{i}") for i in range(1000)],
                      Activities=[dict(ID=f"event-{i}", Title="x" * 512) for i in range(200)],
                      Tasks=list(scheduled_queries(30, 0)))
        samples_path = output / "arrival-http.jsonl"
        with samples_path.open("wb") as raw:
            subprocess.run([str(driver.resolve())], input=json.dumps(config).encode(),
                           stdout=raw, check=True, timeout=50)
        samples = [json.loads(line) for line in samples_path.read_text(encoding="utf-8").splitlines()]
    finally:
        server.terminate()
        server.wait(timeout=10)
    start = start_ms / 1000
    counts = Counter(int(row["sent"] - start) for row in samples
                     if row["sent"] is not None and start <= row["sent"] < start + 30)
    successful = sum(row["outcome"] == "ok" for row in samples)
    cadence = [counts[index] for index in range(30)]
    passed = sum(cadence) >= 5990 and min(cadence) >= 190 and successful == 6000
    info = dict(expected=6000, successful=successful, in_window=sum(cadence), second_counts=cadence,
                minimum_per_second=min(cadence), maximum_per_second=max(cadence), passed=passed)
    (output / "calibration.json").write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(info))
    return int(not passed)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, default=DEFAULT_DRIVER)
    parser.add_argument("--calibrate", type=Path, required=True)
    args = parser.parse_args()
    raise SystemExit(calibrate(args.driver, args.calibrate))
