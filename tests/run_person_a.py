"""Run Person A's repeatable acceptance cases on a separate disposable stack."""

import argparse
import re
import sys

from run_local import BACKEND, FRONTEND, NPM, Run, local_docker, local_stack
from run_person_b import app_server
from system.person_a_ports import MAILPIT_PORT, MYSQL_PORT, SMTP_PORT


def recover_fault_services(run, docker, env):
    compose = docker + ["compose", "--project-name", f"joinpal-{run.run_id}", "-f", "tests/local-compose.yaml"]
    ready, output = run.run("確認本輪剩餘暫停容器", compose + ["ps", "--status", "paused", "-q"], env=env, timeout=20)
    paused = [line for line in output.splitlines() if re.fullmatch(r"[0-9a-f]{12,64}", line)]
    if ready and paused:
        run.run("恢復本輪剩餘暫停容器", docker + ["unpause", *paused], env=env, timeout=20)


def local(run, case, port):
    docker, reason = local_docker(run)
    if docker is None:
        run.record(case, "BLOCKED", reason)
        return
    with local_stack(run, docker, mysql_port=MYSQL_PORT, smtp_port=SMTP_PORT, mailpit_port=MAILPIT_PORT) as env:
        if env is None:
            run.record(case, "BLOCKED", "隔離 MySQL／Mailpit 尚未就緒")
            return
        origin = f"http://127.0.0.1:{port}"
        env.update(DATABASE_URL=f"mysql+pymysql://root:{env['MYSQL_ROOT_PASSWORD']}@127.0.0.1:{MYSQL_PORT}/joinpal",
                   FRONTEND_URL=origin, ALLOWED_ORIGINS=origin, DEV_TOOLS="false",
                   MAIL_TRANSPORT="smtp", SMTP_HOST="127.0.0.1", SMTP_PORT=str(SMTP_PORT),
                   SMTP_STARTTLS="false", SMTP_USERNAME="", SMTP_PASSWORD="",
                   MAILPIT_URL=f"http://127.0.0.1:{MAILPIT_PORT}",
                   JOINPAL_B_RUN=run.run_id, JOINPAL_B_ARTIFACTS=str(run.logs))
        migrated, _ = run.run("隔離 MySQL 遷移", [sys.executable, "-m", "app.cli", "migrate"], BACKEND, env)
        if not migrated:
            run.record(case, "BLOCKED", "遷移失敗")
            return
        if case in {"PF-02-PILOT", "PF-01-02"}:
            built, _ = run.run("前端 build", [NPM, "run", "build"], FRONTEND, env)
            if not built:
                run.record(case, "BLOCKED", "前端 build 失敗")
                return
        server_env = env.copy()
        if case == "SYS-03":
            server_env["DATABASE_URL"] += "?read_timeout=2&connect_timeout=2&write_timeout=2"
        with app_server(run, server_env, port) as command:
            if command is None:
                run.record(case, "BLOCKED", "FastAPI 尚未就緒，見 fastapi.log")
                return
            drivers = {"PF-02-PILOT": ["tests/system/pf02_pilot.py"], "PF-01-02": ["tests/system/pf_joint.py"]}
            driver = drivers.get(case, ["tests/system/person_a.py", case])
            completed = False
            try:
                completed, _ = run.run(case, [sys.executable, *driver], env=env,
                                       timeout=1200 if case == "PF-01-02" else 180)
            finally:
                if case == "SYS-03" and not completed:
                    recover_fault_services(run, docker, env)
        if case == "SYS-03":
            run.run("交易回滾、提交後回應遺失及 Outbox 上限",
                    [sys.executable, "-m", "pytest", "-q", "--tb=short",
                     "../../tests/backend/test_registration_write_failures.py",
                     "../../tests/backend/test_check_in_response_loss.py",
                     "../../tests/backend/test_gmail.py"], BACKEND, {**env, "DEV_TOOLS": "true"},
                    timeout=240, test_suite=True)


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=["ST-02", "ST-03", "SYS-03", "PF-02-PILOT", "PF-01-02"])
    parser.add_argument("--port", type=int, default=15186)
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error("--port must be from 1024 to 65535")
    run = Run(args.case, f"JoinPal {args.case} 本機隔離驗收（測試計畫 v1.4）")
    try:
        local(run, args.case, args.port)
    except KeyboardInterrupt:
        run.record(args.case, "BLOCKED", "執行中斷")
    except Exception as error:
        run.record(args.case, "FAIL", f"驗收程式中止（{type(error).__name__}）")
        raise
    finally:
        status = run.write_report()
        with run.report.open("a", encoding="utf-8") as report:
            report.write(f"\n## 驗收證據\n\n- 重跑指令 `python tests/run_person_a.py {args.case} --port {args.port}`。\n")
            report.write(f"- HTTP `http://127.0.0.1:{args.port}` 與 Docker Compose 專用 MySQL／Mailpit。\n")
            for path in sorted(run.logs.iterdir()):
                if path.suffix in {".json", ".jsonl", ".png"} or path.name == "fastapi.log":
                    report.write(f"- [{path.name}](../test-runs/{run.run_id}/{path.name})\n")
    return int(status != "PASS")


if __name__ == "__main__":
    raise SystemExit(main())
