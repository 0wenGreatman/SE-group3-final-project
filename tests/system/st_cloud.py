"""Repeat the concurrency cases or exercise the notification pilot on isolated Cloud Run."""

import argparse
import asyncio
from contextlib import AsyncExitStack, asynccontextmanager
from datetime import timedelta
import json
import os
import re
import secrets
import sys
import time

import httpx
from sqlalchemy import event
from sqlalchemy.engine import URL, make_url

from person_a import st02, st03
from person_b import Fixture, st01
from pf02_pilot import pilot
from st04 import st04
from sys04_cloud import DATABASE, PROJECT, REGION, SOURCE, cloud, instance, utc
from run_local import Run
from google.cloud.sql.connector import Connector
from google.oauth2.credentials import Credentials
from app.config import Settings
from app.db import Database
from app.domain import now
from app.service import Service, hasher


class CloudFixture(Fixture):
    def __init__(self, run, performance_run=None, *, proxy_port=None):
        instance(SOURCE)
        service_name = "joinpal-final-qa"
        database = DATABASE
        if performance_run is not None:
            if not re.fullmatch(r"[a-z][a-z0-9]{0,10}", performance_run):
                raise ValueError("Invalid isolated performance run identifier.")
            service_name += f"-pf-{performance_run}"
            database = f"joinpal_pf_{performance_run}"
        service = json.loads(cloud("run", "services", "describe", service_name, f"--region={REGION}", "--format=json"))
        project_number = cloud("projects", "describe", PROJECT, "--format=value(projectNumber)")
        if not project_number.isdecimal():
            raise ValueError("Could not resolve the isolated service's HTTPS origin.")
        self.origin = f"https://{service_name}-{project_number}.{REGION}.run.app"
        self.run_id = run.run_id
        self.output = run.logs
        cloud_template = service["spec"]["template"]
        expected = f"{PROJECT}:{REGION}:{SOURCE}"
        traffic = [item for item in service["status"]["traffic"] if item.get("percent", 0) > 0]
        self.revision = service["status"]["latestReadyRevisionName"]
        self.minimum = service["metadata"].get("annotations", {}).get("run.googleapis.com/minScale", "default")
        app, = [container for container in cloud_template["spec"]["containers"] if container["name"] == "app"]
        self.runtime_profile = {
            "region": REGION,
            "image": app["image"],
            "app_limits": app.get("resources", {}).get("limits", {}),
            "container_concurrency": cloud_template["spec"].get("containerConcurrency"),
            "max_instances": cloud_template["metadata"]["annotations"].get("autoscaling.knative.dev/maxScale"),
            "instance": SOURCE,
            "schema": database,
        }
        configured = {value["name"]: value.get("value") for value in app["env"]}
        if (cloud_template["metadata"]["annotations"]["run.googleapis.com/cloudsql-instances"] != expected
                or configured.get("ALLOWED_ORIGINS") != self.origin
                or service["status"]["latestCreatedRevisionName"] != self.revision
                or len(traffic) != 1 or traffic[0]["percent"] != 100 or traffic[0]["revisionName"] != self.revision):
            raise ValueError("The fixture requires one active revision on the isolated DB.")
        self.authorization = f"Bearer {cloud('auth', 'print-identity-token')}"
        with httpx.Client(base_url=self.origin, trust_env=False, timeout=25,
                          headers={"Authorization": self.authorization}) as client:
            if client.get("/api/health").json() != {"status": "ok", "database": "mysql"}:
                raise ValueError("The isolated revision is not healthy.")
        secret = make_url(cloud("secrets", "versions", "access", "latest", f"--secret={service_name}-db-url"))
        if secret.database != database or secret.query.get("unix_socket") != f"/cloudsql/{expected}":
            raise ValueError("The fixture database secret does not match the isolated instance.")
        settings = Settings(database_url="mysql+pymysql://", dev_tools=False)
        self.connector = None
        if proxy_port is None:
            token = cloud("auth", "print-access-token")
            expiry = utc().replace(tzinfo=None) + timedelta(minutes=35)
            self.connector = Connector(credentials=Credentials(token=token, expiry=expiry), refresh_strategy="lazy")
            self.db = Database(settings.database_url)
        else:
            self.db = Database(URL.create("mysql+pymysql", username=secret.username, password=secret.password,
                                          host="127.0.0.1", port=proxy_port, database=database))
        try:
            if self.connector is not None:
                @event.listens_for(self.db.engine, "do_connect")
                def connect(dialect, record, args, parameters):
                    return self.connector.connect(expected, "pymysql", user=secret.username,
                                                  password=secret.password, db=database)

            self.db.reflect()
            self.service = Service(self.db, settings)
            self.at = now()
            self.password_hash = hasher.hash(secrets.token_urlsafe(24) + "Aa1!")
            self.samples = (run.logs / "http.jsonl").open("a", encoding="utf-8")
        except Exception:
            self.db.engine.dispose()
            if self.connector is not None:
                self.connector.close()
            raise

    def client(self, connections, timeout):
        client = super().client(connections, timeout)
        client.headers["Authorization"] = self.authorization
        return client

    @asynccontextmanager
    async def registration_clients(self, size, timeout):
        # Keep each HTTP/2 connection well below Cloud Run's 100-stream limit.
        shard_size = 25
        async with AsyncExitStack() as stack:
            shards = [
                await stack.enter_async_context(httpx.AsyncClient(
                    base_url=self.origin, http2=True, timeout=timeout, trust_env=False,
                    limits=httpx.Limits(max_connections=1, max_keepalive_connections=1, keepalive_expiry=45),
                    headers={"Authorization": self.authorization, "X-JoinPal-Request": "1", "Origin": self.origin},
                ))
                for _ in range((size + shard_size - 1) // shard_size)
            ]
            for offset in range(0, len(shards), 5):
                responses = await asyncio.gather(*(client.get("/api/health") for client in shards[offset:offset + 5]))
                if any(response.status_code != 200 or response.http_version != "HTTP/2" for response in responses):
                    raise RuntimeError("Preflight could not establish the verified HTTP/2 connections.")
            self.write("transport.json", {"protocol": "HTTP/2", "warm_connections": len(shards),
                                          "registrations_per_connection": shard_size})
            yield [shards[index // shard_size] for index in range(size)], shards[0]

    def close(self):
        try:
            super().close()
        finally:
            if self.connector is not None:
                self.connector.close()


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=["ST-01", "ST-02", "ST-03", "ST-04", "PF-02-PILOT"])
    parser.add_argument("--pilot", action="store_true", help="Run the 20-member ST-01 pilot")
    parser.add_argument("--warm", action="store_true", help="Temporarily warm two instances on the same ST-01 revision")
    args = parser.parse_args()
    if (args.pilot or args.warm) and args.case != "ST-01":
        parser.error("--pilot and --warm apply only to ST-01")
    qualifier = " 預跑" if args.pilot else " 預熱複測" if args.warm else ""
    run = Run(f"{args.case}-CLOUD", f"JoinPal {args.case} 隔離雲端複測{qualifier}（測試計畫 v1.4）")
    fixture = None
    warm_setup = None
    try:
        fixture = CloudFixture(run)
        if args.warm:
            warm_setup = ["gcloud.cmd" if sys.platform == "win32" else "gcloud", "run", "services", "update",
                          "joinpal-final-qa", f"--project={PROJECT}", f"--region={REGION}", "--quiet"]
            ready, _ = run.run("預熱兩個隔離 Cloud Run 執行個體", [*warm_setup, "--min=2"], timeout=120)
            if not ready:
                raise RuntimeError("Cloud Run prewarming could not be configured.")
            time.sleep(25)
            revision = cloud("run", "services", "describe", "joinpal-final-qa", f"--region={REGION}",
                             "--format=value(status.latestReadyRevisionName)")
            if revision != fixture.revision:
                raise ValueError("The acceptance revision changed during prewarming.")
        if args.case == "PF-02-PILOT":
            env = {**os.environ, "JOINPAL_PF02_ID_TOKEN": fixture.authorization.removeprefix("Bearer ")}
            passed = pilot(fixture, fixture.revision, env) == 0
            count = 2
        else:
            clock = dict(monotonic=time.monotonic(), utc=utc().isoformat())
            if args.case == "ST-01":
                results = {"mass-registration": asyncio.run(st01(fixture, args.pilot, lock_start=True))}
            elif args.case == "ST-04":
                fixture.live_clock = True
                results = {"concurrency-and-boundaries": asyncio.run(st04(fixture, False))}
            else:
                results = asyncio.run({"ST-02": st02, "ST-03": st03}[args.case](fixture))
            passed = all(all(result["checks"].values()) for result in results.values())
            fixture.write("result.json", dict(run_id=run.run_id, case=args.case, clock=clock,
                                              origin=fixture.origin, revision=fixture.revision,
                                              instance=SOURCE, warm_instances=2 if args.warm else None,
                                              scenarios=results, passed=passed))
            count = len(results)
        run.record(args.case, "PASS" if passed else "FAIL", f"{count} 子案例，修訂版 {fixture.revision}")
    except KeyboardInterrupt:
        run.record(args.case, "BLOCKED", "執行中斷")
    except Exception as error:
        run.record(args.case, "BLOCKED", f"隔離雲端測試未完成（{type(error).__name__}）")
    finally:
        if warm_setup is not None:
            run.run("恢復隔離 Cloud Run 原本的最低執行個體設定",
                    [*warm_setup, f"--min={fixture.minimum}"], timeout=120)
        if fixture:
            fixture.close()
        status = run.write_report()
        with run.report.open("a", encoding="utf-8") as report:
            suffix = (" --pilot" if args.pilot else "") + (" --warm" if args.warm else "")
            report.write(f"\n- 重跑指令 `python tests/system/st_cloud.py {args.case}{suffix}`。\n")
            for path in sorted(run.logs.iterdir()):
                if path.suffix in {".json", ".jsonl", ".png"}:
                    report.write(f"- [{path.name}](../test-runs/{run.run_id}/{path.name})\n")
    return int(status != "PASS")


if __name__ == "__main__":
    raise SystemExit(main())
