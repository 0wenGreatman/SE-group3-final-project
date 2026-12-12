"""JoinPal v1.4 acceptance entry point for Person B."""

import argparse
from contextlib import contextmanager, suppress
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import time
from urllib.request import ProxyHandler, build_opener

from run_local import BACKEND, FRONTEND, NPM, ROOT, Run, local_docker, local_stack

WINDOWS = os.name == "nt"


def stop_server(server):
    """Stop uvicorn and every worker it started. On Windows, Popen.terminate() is TerminateProcess: it ends only the
    supervisor and runs none of its handlers, so with --workers the workers keep serving on the port."""
    if WINDOWS:
        with suppress(OSError, subprocess.TimeoutExpired):
            subprocess.run(["taskkill.exe", "/pid", str(server.pid), "/t", "/f"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15)
        if server.poll() is None:
            server.kill()
        server.wait()
        return
    # The server leads its own process group. SIGTERM lets uvicorn stop its workers; SIGKILL then ends whatever is
    # left in the group, workers included, even when the supervisor is already gone.
    with suppress(ProcessLookupError):
        os.killpg(server.pid, signal.SIGTERM)
    with suppress(subprocess.TimeoutExpired):
        server.wait(timeout=15)
    with suppress(ProcessLookupError):
        os.killpg(server.pid, signal.SIGKILL)
    server.wait()


def listening(port, wait=5):
    """Whether something still accepts connections on the port after up to `wait` seconds."""
    deadline = time.monotonic() + wait
    while True:
        try:
            socket.create_connection(("127.0.0.1", port), timeout=1).close()
        except OSError:
            return False
        if time.monotonic() >= deadline:
            return True
        time.sleep(0.25)


@contextmanager
def app_server(run, env, port, workers=1):
    origin = f"http://127.0.0.1:{port}"
    factory = env.get("JOINPAL_B_FACTORY", "app.main:create_app")
    command = [sys.executable, "-m", "uvicorn", factory, "--factory",
               "--host", "127.0.0.1", "--port", str(port), "--no-access-log", "--workers", str(workers)]
    with (run.logs / "fastapi.log").open("wb") as log:
        group = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if WINDOWS else {"start_new_session": True}
        server = subprocess.Popen(command, cwd=BACKEND, env=env, stdout=log, stderr=subprocess.STDOUT, **group)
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
            yield command
        finally:
            stop_server(server)
            if listening(port):
                run.record("停止 FastAPI", "BLOCKED", f"結束後仍有程序在埠 {port} 監聽，下一輪可能連到這一輪的服務")


def stress(run, args, docker, env):
    image = f"joinpal-local-st56:{run.revision[:12]}"
    container = f"joinpal-{run.run_id}-app"
    network = f"joinpal-{run.run_id}_default"
    start = [*docker, "run", "-d", "--name", container, "--network", network,
             "-p", f"127.0.0.1:{args.port}:8080",
             "--mount", f"type=bind,source={ROOT / 'tests/system/st56_pool.py'},target=/app/code/backend/st56_pool.py,readonly",
             "--mount", f"type=bind,source={run.logs},target=/evidence"]
    settings = ["APP_ENV", "DEV_TOOLS", "COOKIE_SECURE", "CLIENT_IP_SOURCE",
                "DATABASE_URL", "FRONTEND_URL", "ALLOWED_ORIGINS", "MAIL_TRANSPORT",
                "SMTP_HOST", "SMTP_PORT", "SMTP_STARTTLS", "SMTP_FROM"]
    for key in settings:
        start.extend(["-e", key])
    start += [image, "uvicorn", "st56_pool:make_app", "--factory", "--host", "0.0.0.0",
              "--port", "8080", "--workers", "1", "--no-access-log", "--no-proxy-headers"]
    app_env = {**env, "DATABASE_URL": env["DATABASE_URL"].replace("127.0.0.1:13307", "mysql:3306"),
               "SMTP_HOST": "mailpit", "SMTP_PORT": "1025"}
    if not run.run("部署映像可用", [*docker, "image", "inspect", "--format", "{{.Id}}", image],
                   error_status="BLOCKED")[0]:
        run.record("ST-05／06", "BLOCKED", "本機部署映像尚未建置")
        return
    try:
        if not run.run("隔離 FastAPI 容器", start, env=app_env, error_status="BLOCKED")[0]:
            return
        opener = build_opener(ProxyHandler({}))
        until = time.monotonic() + 45
        while time.monotonic() < until:
            try:
                with opener.open(f"{env['FRONTEND_URL']}/api/health", timeout=2) as response:
                    if json.load(response) == {"status": "ok", "database": "mysql"}:
                        break
            except (OSError, ValueError):
                pass
            time.sleep(.5)
        else:
            run.record("ST-05／06", "BLOCKED", "隔離 FastAPI 健康檢查未就緒")
            return
        cmd = [sys.executable, "tests/system/st56.py", "--users", str(args.users), "--round", str(args.round)]
        if args.pilot:
            cmd.append("--pilot")
        run.run("ST-05 負載與 ST-06 恢復探測", cmd, timeout=820,
                env={**env, "JOINPAL_B_APP_CONTAINER": container},
                block_on="ST56 fixture unavailable")
    finally:
        run.run("FastAPI 日誌", [*docker, "logs", container], env=env)
        run.run("清理本輪 FastAPI 容器", [*docker, "rm", "-f", container],
                env=env, accept_missing_container=True)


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
        migrated, _ = run.run("隔離 MySQL 遷移", [sys.executable, "-m", "app.cli", "migrate"], BACKEND, env)
        if not migrated:
            run.record(args.case, "BLOCKED", "遷移失敗")
            return
        if args.case == "ST-05":
            stress(run, args, docker, env)
            return
        if args.case == "SMOKE-LOCAL":
            built, _ = run.run("前端 build", [NPM, "run", "build"], FRONTEND, env)
            if not built:
                run.record(args.case, "BLOCKED", "前端 build 失敗")
                return
        with app_server(run, env, args.port, args.workers) as command:
            if command is None:
                run.record(args.case, "BLOCKED", "FastAPI 尚未就緒，見 fastapi.log")
                return
            if args.case == "SMOKE-LOCAL":
                env.pop("JOINPAL_SMOKE_ID_TOKEN", None)
                run.run("SMK-01～03（本機預跑）", ["node", "--test", "tests/smoke/deployment.test.mjs"],
                        env={**env, "JOINPAL_SMOKE_URL": origin}, timeout=55)
            else:
                driver = (ROOT / "tests/system/person_b.py").relative_to(ROOT)
                cmd = [sys.executable, str(driver), args.case]
                if args.pilot:
                    cmd.append("--pilot")
                run.run(args.case, cmd, env=env, timeout=180)
            run.extra.extend([f"- 本機 FastAPI `{' '.join(command[1:])}`，入口 `{origin}`。",
                              f"- [FastAPI 日誌](../test-runs/{run.run_id}/fastapi.log)"])


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=["SMOKE-LOCAL", "ST-01", "ST-04", "ST-05"])
    parser.add_argument("--port", type=int, default=15185)
    parser.add_argument("--pilot", action="store_true", help="短輪次預跑，不作正式判定")
    parser.add_argument("--users", choices=(100, 200, 300, 400, 500, 1000), type=int, default=100)
    parser.add_argument("--round", choices=(1, 2, 3), type=int, default=1)
    parser.add_argument("--workers", type=int, default=1, choices=range(1, 17), metavar="1-16",
                        help="Uvicorn 程序數；一個 Python 程序只用得到一顆 CPU")
    args = parser.parse_args()
    if args.case == "ST-05" and args.workers > 1:
        parser.error("ST-05 的 FastAPI 容器固定以 1 個程序執行，不使用 --workers")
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
                         f"{f' --users {args.users} --round {args.round}' if args.case == 'ST-05' else ''}"
                         f"{' --pilot' if args.pilot else ''}{f' --workers {args.workers}' if args.workers > 1 else ''}`。\n")
            if args.pilot or args.case == "SMOKE-LOCAL":
                report.write("- 本報告記錄預跑。正式結果依計畫環境及門檻判定。\n")
            report.write("\n".join(run.extra + files) + "\n")
            result = run.logs / "result.json"
            if result.is_file():
                report.write("\n```json\n" + result.read_text(encoding="utf-8").strip() + "\n```\n")
    return int(status != "PASS")


if __name__ == "__main__":
    raise SystemExit(main())
