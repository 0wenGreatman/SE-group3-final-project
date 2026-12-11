"""JoinPal v1.4 acceptance entry point for Person B."""

import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from urllib.request import ProxyHandler, build_opener

from run_local import BACKEND, FRONTEND, NPM, ROOT, Run, local_docker, local_stack


@contextmanager
def app_server(run, env, port):
    origin = f"http://127.0.0.1:{port}"
    factory = env.get("JOINPAL_B_FACTORY", "app.main:create_app")
    command = [sys.executable, "-m", "uvicorn", factory, "--factory",
               "--host", "127.0.0.1", "--port", str(port), "--no-access-log"]
    with (run.logs / "fastapi.log").open("wb") as log:
        server = subprocess.Popen(command, cwd=BACKEND, env=env, stdout=log, stderr=subprocess.STDOUT)
        try:
            opener = build_opener(ProxyHandler({}))
            deadline = time.monotonic() + 30
            while server.poll() is None and time.monotonic() < deadline:
                try:
                    with opener.open(f"{origin}/api/health", timeout=1) as response:
                        healthy = json.load(response) == {"status": "ok", "database": "mysql"}
                    if healthy:
                        break
                except OSError:
                    pass
                time.sleep(0.25)
            else:
                yield None
                return
            yield command, server.pid
        finally:
            if server.poll() is None:
                server.terminate()
                try:
                    server.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait()


def local(run, args):
    docker, reason = local_docker(run)
    if docker is None:
        run.record(args.case, "BLOCKED", reason)
        return
    with local_stack(run, docker) as env:
        if env is None:
            run.record(args.case, "BLOCKED", "隔離 MySQL／Mailpit 尚未就緒")
            return
        origin = f"http://127.0.0.1:{args.port}"
        env.update(DATABASE_URL=f"mysql+pymysql://root:{env['MYSQL_ROOT_PASSWORD']}@127.0.0.1:13307/joinpal",
                   FRONTEND_URL=origin, ALLOWED_ORIGINS=origin, DEV_TOOLS="false",
                   MAIL_TRANSPORT="smtp", SMTP_HOST="127.0.0.1", SMTP_PORT="11025",
                   SMTP_STARTTLS="false", SMTP_USERNAME="", SMTP_PASSWORD="",
                   MAILPIT_URL="http://127.0.0.1:18025",
                   JOINPAL_B_RUN=run.run_id, JOINPAL_B_ARTIFACTS=str(run.logs))
        if args.case == "ST-04":
            env.update(JOINPAL_B_FACTORY="st04_app:make_app", PYTHONPATH=str(ROOT / "tests/system"))
        if args.case == "PF-01":
            env.update(JOINPAL_B_FACTORY="pf01_monitor:make_app", PYTHONPATH=str(ROOT / "tests/system"))
        migrated, _ = run.run("隔離 MySQL 遷移", [sys.executable, "-m", "app.cli", "migrate"], BACKEND, env)
        if not migrated:
            run.record(args.case, "BLOCKED", "遷移失敗")
            return
        if args.case == "SMOKE-LOCAL":
            built, _ = run.run("前端 build", [NPM, "run", "build"], FRONTEND, env)
            if not built:
                run.record(args.case, "BLOCKED", "前端 build 失敗")
                return
        with app_server(run, env, args.port) as server:
            if server is None:
                run.record(args.case, "BLOCKED", "FastAPI 尚未就緒，見 fastapi.log")
                return
            command, pid = server
            if args.case == "SMOKE-LOCAL":
                env.pop("JOINPAL_SMOKE_ID_TOKEN", None)
                run.run("SMK-01～03（本機預跑）", ["node", "--test", "tests/smoke/deployment.test.mjs"],
                        env={**env, "JOINPAL_SMOKE_URL": origin}, timeout=55)
            else:
                driver = (ROOT / "tests/system/person_b.py").relative_to(ROOT)
                cmd = [sys.executable, str(driver), args.case]
                if args.pilot:
                    cmd.append("--pilot")
                run.run(args.case, cmd, env={**env, "JOINPAL_B_APP_PID": str(pid)},
                        timeout=540 if args.case == "PF-01" else 180)
            run.extra.extend([f"- 本機 FastAPI `{' '.join(command[1:])}`，入口 `{origin}`。",
                              f"- [FastAPI 日誌](../test-runs/{run.run_id}/fastapi.log)"])


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=["SMOKE-LOCAL", "ST-01", "ST-04", "PF-01"])
    parser.add_argument("--port", type=int, default=15185)
    parser.add_argument("--pilot", action="store_true", help="短輪次預跑，不作正式判定")
    args = parser.parse_args()
    run = Run(args.case, f"JoinPal {args.case} 人員 B 執行報告")
    run.extra = []
    try:
        local(run, args)
    except KeyboardInterrupt:
        run.record(args.case, "BLOCKED", "執行中斷")
    except Exception as error:
        run.record(args.case, "BLOCKED", f"執行入口異常（{type(error).__name__}）")
    finally:
        status = run.write_report()
        entry = Path(__file__).relative_to(ROOT)
        files = [f"- [{item.name}](../test-runs/{run.run_id}/{item.name})"
                 for item in sorted(run.logs.iterdir()) if item.suffix in {".json", ".jsonl", ".csv"}]
        with run.report.open("a", encoding="utf-8") as report:
            report.write("\n## 驗收依據與取證\n\n")
            report.write(f"- 測試計畫 v1.4（2026-12-09），本機工作區基線。\n"
                         f"- 入口 `python {entry.as_posix()} {args.case} --port {args.port}"
                         f"{' --pilot' if args.pilot else ''}`。\n")
            if args.pilot or args.case == "SMOKE-LOCAL":
                report.write("- 本報告記錄預跑。正式結果依計畫環境及門檻判定。\n")
            report.write("\n".join(run.extra + files) + "\n")
            result = run.logs / "result.json"
            if result.is_file():
                report.write("\n```json\n" + result.read_text(encoding="utf-8").strip() + "\n```\n")
    return int(status != "PASS")


if __name__ == "__main__":
    raise SystemExit(main())
