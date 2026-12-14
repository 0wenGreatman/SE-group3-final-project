"""Run the local JoinPal checks and write a Markdown report for this run."""

import argparse
from contextlib import contextmanager, suppress
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import platform
import re
import secrets
import shlex
import signal
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener
from zipfile import ZipFile


TESTS = Path(__file__).resolve().parent
ROOT = TESTS.parent
FRONTEND = ROOT / "code" / "frontend"
BACKEND = ROOT / "code" / "backend"
TAIPEI = timezone(timedelta(hours=8))
NPM = "npm.cmd" if os.name == "nt" else "npm"
ISOLATED = ["../../tests/backend/test_client_ip.py", "../../tests/backend/test_gmail.py"]
ACCEPTANCE_CASES = {
    "AT-01": "公開招募與報名",
    "AT-02": "受限活動存取",
    "AT-03": "時間調查轉活動草稿",
    "AT-04": "簽到與活動後分享",
    "AT-05": "帳號驗證與密碼重設",
    "AT-06": "取消報名、候補遞補與活動管理",
    "AT-07": "收藏、公告與通知",
    "AT-08": "檢舉、行政處置與稽核",
    "AT-09": "停復權與主辦權移轉",
    "AT-10": "獨立復開與活動期限",
}


def now():
    return datetime.now(TAIPEI)


def command_text(command):
    if os.name == "nt":
        return subprocess.list2cmdline(command)
    return shlex.join(command)


def summary(output):
    lines = [line.strip().strip("=").strip() for line in output.splitlines()]
    playwright_counts = [
        line for line in lines if re.fullmatch(r"\d+ (?:passed|failed|flaky|skipped)(?: \([^)]+\))?", line)
    ]
    if len(playwright_counts) > 1:
        return ", ".join(playwright_counts)
    for pattern in (r"^(?:ℹ )?pass \d+$", r"^Ran \d+ tests? in ",
                    r"^\d+ (?:passed|failed|error|skipped)\b"):
        match = next((line for line in reversed(lines) if re.search(pattern, line)), None)
        if match:
            return match
    return ""


def run_process(command, cwd, env, timeout):
    process_group = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt"
                     else {"start_new_session": True})
    with subprocess.Popen(command, cwd=cwd, env=env, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, **process_group) as process:
        try:
            output, _ = process.communicate(timeout=timeout)
            return process.returncode, output
        except (subprocess.TimeoutExpired, KeyboardInterrupt):
            if os.name == "nt":
                with suppress(OSError, subprocess.TimeoutExpired):
                    subprocess.run(["taskkill.exe", "/pid", str(process.pid), "/t", "/f"],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
                if process.poll() is None:
                    process.kill()
            else:
                with suppress(ProcessLookupError):
                    os.killpg(process.pid, signal.SIGKILL)
            raise


def sanitize(output, password):
    if password:
        output = output.replace(password, "[redacted]")
    output = re.sub(r"(/#/(?:verify|reset)/)[\w-]+", r"\1[redacted]", output)
    return re.sub(r"(?<![\w-])[A-Za-z0-9_-]{43}(?![\w-])", "[redacted]", output)


def has_skipped_cases(output):
    return re.search(r"(?m)^(?:ℹ )?skipped [1-9]\d*$|\b[1-9]\d* skipped\b|\bskipped=[1-9]\d*\b", output)


def redact_acceptance_traces(artifacts):
    source = (FRONTEND / "src" / "domain.js").read_bytes()
    demo_password = re.search(rb'DEMO_PASSWORD\s*=\s*"([^"]+)"', source).group(1)
    cookie_pattern = re.compile(rb'(?:joinpal_session=|"name"\s*:\s*"joinpal_session"\s*,\s*"value"\s*:\s*")([\w-]{43})')
    for trace in artifacts.rglob("trace.zip"):
        temporary = trace.with_suffix(".redacted.zip")
        with ZipFile(trace) as original, ZipFile(temporary, "w") as redacted:
            credentials = {demo_password}
            for entry in original.namelist():
                if entry.endswith(".network"):
                    credentials.update(cookie_pattern.findall(original.read(entry)))
            for entry in original.infolist():
                data = original.read(entry)
                for credential in credentials:
                    data = data.replace(credential, b"*" * len(credential))
                redacted.writestr(entry, data)
        # Windows can briefly hold a handle to a newly closed trace archive.
        for attempt in range(5):
            try:
                temporary.replace(trace)
                break
            except PermissionError:
                if attempt == 4:
                    raise
                time.sleep(0.25 * (attempt + 1))


def probe(command):
    try:
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=10)
        return result.stdout.strip() if result.returncode == 0 else "無法讀取"
    except (OSError, subprocess.TimeoutExpired):
        return "無法讀取"


class Run:
    def __init__(self, report_name="LOCAL-INTEGRATION", title="JoinPal 本機整合測試報告"):
        self.started = now()
        self.run_id = f"local-{self.started:%Y%m%d-%H%M%S}-{secrets.token_hex(3)}"
        self.logs = ROOT / "output" / "test-runs" / self.run_id
        self.logs.mkdir(parents=True)
        self.report = ROOT / "output" / "documents" / f"JoinPal-{report_name}-{self.run_id}.md"
        self.title = title
        self.report.parent.mkdir(parents=True, exist_ok=True)
        self.env = {**os.environ, "PYTHONUTF8": "1"}
        self.revision = probe(["git", "rev-parse", "HEAD"])
        self.tree = "有本機變更" if probe(["git", "status", "--porcelain"]) else "乾淨"
        self.node = probe(["node", "--version"])
        self.rows = []

    def run(self, name, command, cwd=ROOT, env=None, timeout=180, error_status="FAIL",
            test_suite=False, accept_missing_container=False, block_on=None, failure_exit_code=None):
        print(f"執行 {name}", flush=True)
        log = self.logs / f"{len(self.rows) + 1:02}.log"
        actual_env = self.env if env is None else env
        start = time.monotonic()
        try:
            code, output = run_process(command, cwd, actual_env, timeout)
        except subprocess.TimeoutExpired as error:
            code = None
            output = (error.stdout or b"") + f"\nTimeout after {timeout}s\n".encode()
        except OSError as error:
            code, output = None, str(error).encode("utf-8")
        output = sanitize(output.decode("utf-8", errors="replace").replace("\r\n", "\n"),
                          actual_env.get("MYSQL_ROOT_PASSWORD"))
        log.write_text(output, encoding="utf-8")
        missing_container = accept_missing_container and "No such container" in output
        status = "PASS" if code == 0 or missing_container else error_status
        if failure_exit_code is not None and code == failure_exit_code:
            status = "FAIL"
        detail = summary(output) or (f"結束碼 {code}" if code is not None else "指令未完成")
        if status == "FAIL" and block_on and block_on in output:
            status, detail = "BLOCKED", "測試環境啟動失敗，詳見執行紀錄"
        if missing_container:
            detail = "本次容器已移除"
        if test_suite and status == "PASS" and has_skipped_cases(output):
            status, detail = "BLOCKED", "有未執行的案例，詳見執行紀錄"
        self.rows.append((name, status, detail, time.monotonic() - start, log, cwd, command))
        print(f"{status} {name}  {detail}  {log.relative_to(ROOT)}", flush=True)
        return status == "PASS", output.strip()

    def record(self, name, status, reason):
        self.rows.append((name, status, reason, None, None, None, None))

    def write_report(self):
        statuses = {row[1] for row in self.rows}
        status = next((value for value in ("FAIL", "BLOCKED") if value in statuses), "PASS")
        lines = [
            f"# {self.title}", "", f"**執行結果 `{status}`。**", "",
            f"- `run_id` `{self.run_id}`",
            f"- 時間 `{self.started:%Y-%m-%d %H:%M:%S %z}` 至 `{now():%Y-%m-%d %H:%M:%S %z}`（Asia/Taipei）",
            f"- Git 基線 `{self.revision}`，工作區{self.tree}",
            f"- 環境 {platform.system()} {platform.version()}、Node.js {self.node}、Python {platform.python_version()}",
            "- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md)。",
            "- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。", "",
            "## 各項結果", "",
            "| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |", "| --- | --- | --- | ---: | --- |",
        ]
        for name, result, detail, duration, log, _, _ in self.rows:
            elapsed = "—" if duration is None else f"{duration:.2f} 秒"
            evidence = "—" if log is None else f"[執行紀錄](../test-runs/{self.run_id}/{log.name})"
            lines.append(f"| {name} | `{result}` | {detail.replace('|', '/')} | {elapsed} | {evidence} |")
        if any((self.logs / "playwright").rglob("trace.zip")):
            lines.extend(["", f"[Playwright trace 與附件](../test-runs/{self.run_id}/playwright/)"])
        lines.extend(["", "## 執行指令", ""])
        for name, _, _, _, _, cwd, command in self.rows:
            if command is not None:
                display = command
                if command[0] == sys.executable and Path(sys.executable).is_relative_to(ROOT):
                    executable = Path(os.path.relpath(sys.executable, cwd)).as_posix()
                    display = [executable if executable.startswith(".") else f"./{executable}", *command[1:]]
                lines.append(f"- {name}，工作目錄 `{cwd.relative_to(ROOT)}`，指令 `{command_text(display)}`")
        self.report.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"報告 {self.report.relative_to(ROOT)}", flush=True)
        return status


def mailpit_is_ready(url):
    opener = build_opener(ProxyHandler({}))
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        try:
            with opener.open(f"{url}/api/v1/messages?limit=1", timeout=2) as response:
                return response.status == 200
        except (TimeoutError, URLError):
            time.sleep(0.5)
    return False


def local_docker(run):
    context_ok, endpoint = run.run("Docker context", ["docker", "context", "inspect", "--format",
                                   "{{.Endpoints.docker.Host}}"], timeout=15, error_status="BLOCKED")
    endpoint = endpoint.rpartition("\n")[2]
    if not context_ok or not endpoint.startswith(("npipe://", "unix://")):
        return None, "無法確認本機 Docker context"
    docker = ["docker", "--host", endpoint]
    ready, _ = run.run("Docker 引擎", docker + ["info", "--format", "{{.ServerVersion}}"],
                       timeout=20, error_status="BLOCKED")
    if not ready:
        return None, "本機 Docker 引擎無法連線"
    return docker, None


def docker_env(run, docker):
    env = {**run.env, "DOCKER_HOST": docker[-1]}
    env.pop("DOCKER_CONTEXT", None)
    return env


@contextmanager
def local_stack(run, docker, *, mysql_port=13307, smtp_port=11025, mailpit_port=18025):
    env = docker_env(run, docker)
    env.update(
        APP_ENV="development", DEV_TOOLS="true", COOKIE_SECURE="false", CLIENT_IP_SOURCE="direct",
        MYSQL_ROOT_PASSWORD=secrets.token_hex(24),
        DATABASE_URL=f"mysql+pymysql://root@127.0.0.1:{mysql_port}/joinpal",
        JOINPAL_TEST_MYSQL_PORT=str(mysql_port), JOINPAL_TEST_SMTP_PORT=str(smtp_port),
        JOINPAL_TEST_MAILPIT_PORT=str(mailpit_port),
    )
    compose = docker + ["compose", "--project-name", f"joinpal-{run.run_id}", "-f", "tests/local-compose.yaml"]
    try:
        started, _ = run.run("隔離 MySQL 8.4／Mailpit", compose + ["up", "-d", "--wait", "--wait-timeout", "120"],
                             env=env, timeout=420, error_status="BLOCKED")
        yield env if started and mailpit_is_ready(f"http://127.0.0.1:{mailpit_port}") else None
    finally:
        run.run("清理本次 Compose 專案", compose + ["down", "--volumes"], env=env, timeout=60)


def integration(run, pytest, backend_filter):
    schema_name = "資料庫 schema（IT-12）"
    integration_name = ("後端 MySQL／Mailpit 整合（篩選案例）" if backend_filter
                        else "後端 MySQL／Mailpit 整合（IT-01～12 既有案例）")
    docker, reason = local_docker(run)
    if docker is None:
        run.record(schema_name, "BLOCKED", reason)
        run.record(integration_name, "BLOCKED", reason)
        return

    # The schema test invokes Docker directly. Bind it and Compose to the checked engine.
    env = docker_env(run, docker)
    schema_container = f"joinpal-schema-test-{secrets.token_hex(16)}"
    schema_ok = False
    try:
        schema_ok, _ = run.run(schema_name, [sys.executable, "tests/database/test_constraints.py"],
                               env={**env, "JOINPAL_SCHEMA_CONTAINER": schema_container}, timeout=360,
                               test_suite=True, block_on="Schema test environment unavailable")
    finally:
        if not schema_ok:
            run.run("清理本次 schema 容器", docker + ["rm", "--force", "--volumes", schema_container],
                    env=env, timeout=30, accept_missing_container=True)
    with local_stack(run, docker) as env:
        if env is not None:
            integration_args = [f"--ignore={path}" for path in ISOLATED]
            if backend_filter:
                integration_args += ["-k", backend_filter]
            run.run(integration_name, pytest + integration_args, BACKEND, env, timeout=900, test_suite=True)
        else:
            run.record(integration_name, "BLOCKED", "隔離 MySQL／Mailpit 尚未就緒")


def seed_governance_admin(password):
    import pymysql

    # The caller has started and seeded this run's disposable database.
    with pymysql.connect(host="127.0.0.1", port=13307, user="root", password=password,
                         database="joinpal", autocommit=True) as connection, connection.cursor() as cursor:
        if cursor.execute("UPDATE user SET platform_role='ADMIN' WHERE user_id='nami'") != 1:
            raise RuntimeError("Expected one seeded account for the governance scenario")


def acceptance(run, case_id, port, *, channel=None, round_number=None, docker=None):
    label = case_id if channel is None else f"{channel} {case_id} 第 {round_number} 輪"
    case = f"{label} {ACCEPTANCE_CASES[case_id]}"
    if docker is None:
        build = [NPM, "run", "build"]
        if run.env.get("JOINPAL_BROWSER_COVERAGE"):
            build.extend(["--", "--mode", "coverage"])
        built, _ = run.run("前端 build", build, FRONTEND)
        if not built:
            run.record(case, "BLOCKED", "前端 build 失敗")
            return
        docker, reason = local_docker(run)
        if docker is None:
            run.record(case, "BLOCKED", reason)
            return
    with local_stack(run, docker) as env:
        if env is None:
            run.record(case, "BLOCKED", "隔離 MySQL／Mailpit 尚未就緒")
            return
        password = env["MYSQL_ROOT_PASSWORD"]
        origin = f"http://127.0.0.1:{port}"
        env.update(DATABASE_URL=f"mysql+pymysql://root:{password}@127.0.0.1:13307/joinpal",
                   FRONTEND_URL=origin, ALLOWED_ORIGINS=origin,
                   MAIL_TRANSPORT="smtp", SMTP_HOST="127.0.0.1", SMTP_PORT="11025",
                   SMTP_STARTTLS="false", SMTP_USERNAME="", SMTP_PASSWORD="",
                   SMTP_FROM="JoinPal <noreply@joinpal.test>", MAILPIT_URL="http://127.0.0.1:18025")
        for task, command in (("遷移驗收資料庫", "migrate"), ("載入驗收用示範帳號和活動", "seed")):
            ready, _ = run.run(task, [sys.executable, "-m", "app.cli", command], BACKEND, env)
            if not ready:
                run.record(case, "BLOCKED", f"{task}失敗")
                return
        if case_id == "AT-10":
            seed_governance_admin(password)
            run.record("設定本次治理驗收的管理員帳號", "PASS", "已授權本次專用的示範帳號")
        artifacts = run.logs / "playwright"
        env.pop("JOINPAL_ACCEPTANCE_CHANNEL", None)
        if channel is not None:
            env["JOINPAL_ACCEPTANCE_CHANNEL"] = channel
            artifacts = artifacts / channel / case_id / str(round_number)
        env.update(DEV_TOOLS="false", JOINPAL_ACCEPTANCE_PYTHON=sys.executable, JOINPAL_ACCEPTANCE_CASE=case_id,
                   JOINPAL_ACCEPTANCE_PORT=str(port), JOINPAL_ACCEPTANCE_ARTIFACTS=str(artifacts))
        try:
            run.run(case, [NPM, "run", "test:acceptance", "--", f"{case_id.lower()}[.]spec[.]js$"],
                    FRONTEND, env, timeout=480 if case_id in {"AT-04", "AT-05", "AT-06", "AT-08", "AT-09", "AT-10"} else 240,
                    test_suite=True, block_on="Process from config.webServer was not able to start")
        finally:
            if channel is not None or case_id in {"AT-07", "AT-08", "AT-09", "AT-10"}:
                redact_acceptance_traces(artifacts)


def desktop_matrix(run, port, channels):
    if os.name != "nt":
        run.record("SYS-02 桌面", "BLOCKED", "測試計畫指定 Windows")
        return
    built, _ = run.run("前端 build", [NPM, "run", "build"], FRONTEND)
    docker, reason = local_docker(run) if built else (None, "前端 build 失敗")
    if docker is None:
        run.record("SYS-02 桌面", "BLOCKED", reason)
        return

    script = (
        'import { chromium } from "./tests/frontend/playwright.js";'
        'const browser = await chromium.launch({ channel: process.argv[1], headless: true });'
        'try { console.log(browser.version()); } finally { await browser.close(); }'
    )
    for channel in channels:
        ready, version = run.run(f"{channel} 實際版本", ["node", "--input-type=module", "-e", script, channel],
                                 error_status="BLOCKED")
        if ready:
            run.record(f"{channel} 瀏覽器", "PASS", version)
        for case_id in ("AT-01", "AT-02", "AT-03", "AT-04"):
            for round_number in range(1, 4):
                if ready:
                    acceptance(run, case_id, port, channel=channel, round_number=round_number, docker=docker)
                else:
                    run.record(f"{channel} {case_id} 第 {round_number} 輪", "BLOCKED", "瀏覽器通道無法啟動")


def browser_regression(run):
    run.run("Playwright 模擬 API 回歸", [NPM, "run", "test:browser"], FRONTEND, timeout=600, test_suite=True)


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--browser", action="store_true", help="Run mocked Chromium regressions with local integration")
    modes.add_argument("--browser-only", action="store_true", help="Run and report only the mocked Chromium regressions")
    modes.add_argument("--sys-02-desktop", action="store_true", help="Run the Windows Chrome and Edge acceptance matrix")
    parser.add_argument("--sys-02-channel", choices=["chrome", "msedge"], help="Rerun one SYS-02 browser channel")
    modes.add_argument("--acceptance", nargs="?", const="AT-01", choices=ACCEPTANCE_CASES,
                       help="Run and report one full-stack Playwright acceptance scenario (default AT-01)")
    parser.add_argument("--acceptance-port", type=int, help="Loopback port for Playwright acceptance (default 5185)")
    parser.add_argument("--backend-k", help="Filter MySQL/Mailpit integration cases using pytest -k")
    args = parser.parse_args()
    if args.backend_k and (args.acceptance or args.browser_only or args.sys_02_desktop):
        parser.error("--backend-k applies only to local integration runs")
    if args.sys_02_channel and not args.sys_02_desktop:
        parser.error("--sys-02-channel requires --sys-02-desktop")
    if args.acceptance_port is not None and (not (args.acceptance or args.sys_02_desktop)
                                             or not 1024 <= args.acceptance_port <= 65535):
        parser.error("--acceptance-port requires --acceptance or --sys-02-desktop and a port from 1024 to 65535")
    if args.acceptance:
        run = Run(args.acceptance, f"JoinPal {args.acceptance} 真實堆疊驗收報告")
    elif args.sys_02_desktop:
        run = Run("SYS-02-DESKTOP", "JoinPal SYS-02 Windows 瀏覽器矩陣（測試計畫 v1.4）")
    elif args.browser_only:
        run = Run("PLAYWRIGHT-REGRESSION", "JoinPal Playwright 瀏覽器回歸報告")
    else:
        run = Run()
    pytest = [sys.executable, "-m", "pytest", "-v", "--tb=short"]
    try:
        if args.acceptance:
            acceptance(run, args.acceptance, args.acceptance_port or 5185)
        elif args.sys_02_desktop:
            channels = (args.sys_02_channel,) if args.sys_02_channel else ("chrome", "msedge")
            desktop_matrix(run, args.acceptance_port or 5185, channels)
        elif args.browser_only:
            browser_regression(run)
        else:
            run.run("前端單元（UT-01～03）", [NPM, "test"], FRONTEND, test_suite=True)
            run.run("前端 build", [NPM, "run", "build"], FRONTEND)
            run.run("後端單元與隔離（UT-04）", pytest + ISOLATED, BACKEND, test_suite=True)
            if args.browser:
                browser_regression(run)
            else:
                run.record("Playwright 模擬 API 回歸", "NOT_RUN", "使用 --browser 時執行")
            integration(run, pytest, args.backend_k)
    except KeyboardInterrupt:
        run.record("本機整合流程", "BLOCKED", "執行中斷")
    except Exception as error:
        run.record("本機整合流程", "FAIL", f"執行入口中止（{type(error).__name__}）")
        raise
    finally:
        status = run.write_report()
    return int(status != "PASS")


if __name__ == "__main__":
    sys.exit(main())
