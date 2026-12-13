"""JoinPal v1.4 acceptance entry point for Person B."""

import argparse
from contextlib import contextmanager, suppress
from http.client import HTTPException
import json
import os
from pathlib import Path
import secrets
import signal
import socket
import subprocess
import sys
import time
from urllib.error import HTTPError
from urllib.request import ProxyHandler, build_opener

from run_local import BACKEND, FRONTEND, NPM, ROOT, Run, local_docker, local_stack

WINDOWS = os.name == "nt"
# The header person_b_instance adds to the health check of the server this round starts.
INSTANCE_HEADER = "x-joinpal-b-instance"

if WINDOWS:
    import ctypes

    class JobLimits(ctypes.Structure):
        """JOBOBJECT_EXTENDED_LIMIT_INFORMATION, its nested structures written out in place."""
        _fields_ = [("per_process_time", ctypes.c_int64), ("per_job_time", ctypes.c_int64),
                    ("flags", ctypes.c_uint32), ("min_working_set", ctypes.c_size_t),
                    ("max_working_set", ctypes.c_size_t), ("active_process_limit", ctypes.c_uint32),
                    ("affinity", ctypes.c_size_t), ("priority_class", ctypes.c_uint32),
                    ("scheduling_class", ctypes.c_uint32), ("io_counters", ctypes.c_uint64 * 6),
                    ("process_memory", ctypes.c_size_t), ("job_memory", ctypes.c_size_t),
                    ("peak_process_memory", ctypes.c_size_t), ("peak_job_memory", ctypes.c_size_t)]

    class JobAccounting(ctypes.Structure):
        """JOBOBJECT_BASIC_ACCOUNTING_INFORMATION."""
        _fields_ = [("times", ctypes.c_int64 * 4), ("page_faults", ctypes.c_uint32),
                    ("total_processes", ctypes.c_uint32), ("active_processes", ctypes.c_uint32),
                    ("terminated_processes", ctypes.c_uint32)]

    class JobProcesses(ctypes.Structure):
        """JOBOBJECT_BASIC_PROCESS_ID_LIST, with room for a launcher, the supervisor and 16 workers, and to spare."""
        _fields_ = [("assigned", ctypes.c_uint32), ("listed", ctypes.c_uint32), ("ids", ctypes.c_size_t * 64)]

    JOB_ACCOUNTING, JOB_PROCESSES, JOB_LIMITS, KILL_ON_JOB_CLOSE, CREATE_SUSPENDED = 1, 3, 9, 0x2000, 0x4
    KERNEL32 = ctypes.WinDLL("kernel32", use_last_error=True)
    NTDLL = ctypes.WinDLL("ntdll")
    KERNEL32.CreateJobObjectW.restype = ctypes.c_void_p
    KERNEL32.CreateJobObjectW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
    KERNEL32.SetInformationJobObject.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32]
    KERNEL32.QueryInformationJobObject.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32,
                                                   ctypes.c_void_p]
    KERNEL32.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    KERNEL32.TerminateJobObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    KERNEL32.CloseHandle.argtypes = [ctypes.c_void_p]
    NTDLL.NtResumeProcess.argtypes = [ctypes.c_void_p]
    NTDLL.NtResumeProcess.restype = ctypes.c_long

    def win_check(ok):
        if not ok:
            raise ctypes.WinError(ctypes.get_last_error())


def start_server(command, env, log):
    """Start uvicorn so that stop_server ends every worker, however the supervisor went."""
    if not WINDOWS:
        # The server leads its own process group, and its workers stay in it after the supervisor is gone.
        return subprocess.Popen(command, cwd=BACKEND, env=env, stdout=log, stderr=subprocess.STDOUT,
                                start_new_session=True)
    # taskkill /t finds workers through a live supervisor only. A job holds every process started inside it, so the
    # supervisor starts suspended and runs only once it is in the job: no worker can start outside. Closing the job's
    # last handle ends them all, should the runner itself die.
    job = KERNEL32.CreateJobObjectW(None, None)
    win_check(job)
    try:
        limits = JobLimits(flags=KILL_ON_JOB_CLOSE)
        win_check(KERNEL32.SetInformationJobObject(job, JOB_LIMITS, ctypes.byref(limits), ctypes.sizeof(limits)))
        server = subprocess.Popen(command, cwd=BACKEND, env=env, stdout=log, stderr=subprocess.STDOUT,
                                  creationflags=subprocess.CREATE_NEW_PROCESS_GROUP | CREATE_SUSPENDED)
    except BaseException:
        KERNEL32.CloseHandle(job)
        raise
    try:
        win_check(KERNEL32.AssignProcessToJobObject(job, int(server._handle)))
        if NTDLL.NtResumeProcess(int(server._handle)) < 0:
            raise OSError("uvicorn could not be resumed")
    except BaseException:
        server.kill()
        server.wait()
        KERNEL32.CloseHandle(job)
        raise
    server.job = job
    return server


def stop_server(server):
    """Stop uvicorn and every worker it started, also when the supervisor has already exited."""
    if WINDOWS:
        KERNEL32.TerminateJobObject(server.job, 1)
        accounting, deadline = JobAccounting(), time.monotonic() + 15
        while (KERNEL32.QueryInformationJobObject(server.job, JOB_ACCOUNTING, ctypes.byref(accounting),
                                                  ctypes.sizeof(accounting), None)
               and accounting.active_processes and time.monotonic() < deadline):
            time.sleep(0.1)
        KERNEL32.CloseHandle(server.job)
        server.wait()
        return
    # SIGTERM lets uvicorn stop its workers; SIGKILL then ends whatever is left in the group, workers included, even
    # when the supervisor is already gone.
    with suppress(ProcessLookupError):
        os.killpg(server.pid, signal.SIGTERM)
    with suppress(subprocess.TimeoutExpired):
        server.wait(timeout=15)
    with suppress(ProcessLookupError):
        os.killpg(server.pid, signal.SIGKILL)
    server.wait()


def loopback_listeners(netstat, port):
    """PIDs that `netstat -ano -p TCP` shows listening on the port for 127.0.0.1. A listening row has the remote
    address 0.0.0.0:0; its state is not read, as Windows translates it."""
    return {int(fields[4]) for fields in map(str.split, netstat.splitlines())
            if len(fields) == 5 and fields[0] == "TCP" and fields[2] == "0.0.0.0:0" and fields[4].isdigit()
            and fields[1] in (f"127.0.0.1:{port}", f"0.0.0.0:{port}")}


def strangers(server, port):
    """PIDs outside this round's job that listen on the port too. Windows lets a socket with SO_REUSEADDR, as
    uvicorn's is with --workers, bind a port another program already listens on; either may then take a connection.
    Elsewhere the second bind fails and uvicorn exits."""
    if not WINDOWS:
        return set()
    processes = JobProcesses()
    win_check(KERNEL32.QueryInformationJobObject(server.job, JOB_PROCESSES, ctypes.byref(processes),
                                                 ctypes.sizeof(processes), None))
    netstat = subprocess.run(["netstat.exe", "-ano", "-p", "TCP"], capture_output=True, text=True, errors="replace",
                             timeout=15, check=True).stdout
    return loopback_listeners(netstat, port) - set(processes.ids[:processes.listed])


def health(opener, origin, token):
    """"ready" once this round's server passes the health check, "other" when something else answers it."""
    try:
        try:
            response = opener.open(f"{origin}/api/health", timeout=1)
        except HTTPError as error:
            response = error
        with response:
            if response.headers.get(INSTANCE_HEADER) != token:
                return "other"
            status, body = response.status, response.read()
    except OSError:
        return None
    except HTTPException:  # Not even HTTP.
        return "other"
    try:
        return "ready" if status == 200 and json.loads(body) == {"status": "ok", "database": "mysql"} else None
    except ValueError:
        return None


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
def app_server(run, env, port, workers=1, *, windows_proactor=False):
    origin = f"http://127.0.0.1:{port}"
    # Checking the port first leaves a gap until uvicorn binds it, so the health check must also come from the server
    # this round starts: person_b_instance answers it with the round's token.
    token = secrets.token_hex(16)
    env = {**env, "JOINPAL_B_TARGET": env.get("JOINPAL_B_FACTORY", "app.main:create_app"),
           "JOINPAL_B_INSTANCE": token,
           "PYTHONPATH": os.pathsep.join(filter(None, [str(ROOT / "tests/system"), env.get("PYTHONPATH")]))}
    command = [sys.executable, "-m", "uvicorn", "person_b_instance:make_app", "--factory",
               "--host", "127.0.0.1", "--port", str(port), "--no-access-log", "--workers", str(workers)]
    if WINDOWS and workers > 1 and windows_proactor:
        # The Windows selector used by Uvicorn's subprocesses cannot serve the PF-01 socket count.
        command.extend(["--loop", "asyncio:ProactorEventLoop"])
    if listening(port, wait=0):
        # Whatever holds the port would pass the health check for this round, and the tests would run against it.
        run.record("啟動 FastAPI", "BLOCKED", f"埠 {port} 已有其他程序在監聽，可能是上一輪留下的服務；本輪未啟動")
        yield None
        return
    with (run.logs / "fastapi.log").open("wb") as log:
        server = start_server(command, env, log)
        shared = False
        try:
            opener = build_opener(ProxyHandler({}))
            state, deadline = None, time.monotonic() + 30
            while state is None and server.poll() is None and time.monotonic() < deadline:
                state = health(opener, origin, token)
                if state is None:
                    time.sleep(0.25)
            others = strangers(server, port) if state == "ready" else set()
            shared = state == "other" or bool(others)
            if state == "ready" and not others:
                yield command
                return
            if state == "other":
                reason = f"埠 {port} 的健康檢查由其他服務回應，不是本輪啟動的 FastAPI"
            elif others:
                reason = f"埠 {port} 另有本輪以外的程序同時監聽（PID {', '.join(map(str, sorted(others)))}）"
            else:
                reason = "未在 30 秒內通過健康檢查或已提前結束，見 fastapi.log"
            run.record("啟動 FastAPI", "BLOCKED", reason)
            yield None
        finally:
            stop_server(server)
            # Another service on the port is already reported, and would keep it busy after this round's server.
            if not shared and listening(port):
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
    if args.diagnose:
        start.extend(["-e", "JOINPAL_ST56_DIAGNOSE=1"])
    start += [image, "uvicorn", "st56_pool:make_app", "--factory", "--host", "0.0.0.0",
              "--port", "8080", "--workers", "1", "--no-access-log", "--no-proxy-headers"]
    if args.diagnose_keep_alive is not None:
        start.extend(["--timeout-keep-alive", str(args.diagnose_keep_alive)])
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
        if args.diagnose:
            cmd.append("--diagnose")
        run.run("ST-05 負載與 ST-06 恢復探測", cmd, timeout=820,
                env={**env, "JOINPAL_B_APP_CONTAINER": container},
                block_on="ST56 fixture unavailable")
    finally:
        if args.diagnose and (run.logs / "environment.json").is_file():
            run.run("擷取 App 請求時間線", [*docker, "cp", f"{container}:/tmp/st56-app-http.jsonl",
                                     str(run.logs / "app-http.jsonl")], env=env)
            run.run("擷取 App 健康探測時間線", [*docker, "cp", f"{container}:/tmp/st56-app-health.jsonl",
                                       str(run.logs / "app-health.jsonl")], env=env)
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
        if args.case == "PF-01":
            env.update(JOINPAL_B_FACTORY="pf01_monitor:make_app", PYTHONPATH=str(ROOT / "tests/system"))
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
        with app_server(run, env, args.port, args.workers, windows_proactor=args.case == "PF-01") as command:
            if command is None:
                run.record(args.case, "BLOCKED", "FastAPI 未就緒，未執行測試")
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
                if args.case == "PF-01":
                    run.run(args.case, cmd, env={**env, "JOINPAL_B_APP_WORKERS": str(args.workers)},
                            timeout=540, error_status="BLOCKED", failure_exit_code=3)
                else:
                    run.run(args.case, cmd, env=env, timeout=180)
            run.extra.extend([f"- 本機 FastAPI `{' '.join(command[1:])}`，入口 `{origin}`。",
                              f"- [FastAPI 日誌](../test-runs/{run.run_id}/fastapi.log)"])


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=["SMOKE-LOCAL", "ST-01", "ST-04", "ST-05", "PF-01"])
    parser.add_argument("--port", type=int, default=15185)
    parser.add_argument("--pilot", action="store_true", help="短輪次預跑，不作正式判定")
    parser.add_argument("--diagnose", action="store_true", help="另存 ST-05 本機診斷時間線")
    parser.add_argument("--diagnose-keep-alive", type=int, metavar="SECONDS",
                        help="本機診斷時覆寫 Uvicorn keep-alive 閒置秒數")
    parser.add_argument("--users", choices=(100, 200, 300, 400, 500, 1000), type=int, default=100)
    parser.add_argument("--round", choices=(1, 2, 3), type=int, default=1)
    parser.add_argument("--workers", type=int, default=1, choices=range(1, 17), metavar="1-16",
                        help="Uvicorn 程序數；一個 Python 程序只用得到一顆 CPU")
    args = parser.parse_args()
    if args.case == "ST-05" and args.workers > 1:
        parser.error("ST-05 的 FastAPI 容器固定以 1 個程序執行，不使用 --workers")
    if args.diagnose and args.case != "ST-05":
        parser.error("--diagnose is available only for ST-05")
    if args.diagnose_keep_alive is not None and (not args.diagnose or args.diagnose_keep_alive < 1):
        parser.error("--diagnose-keep-alive requires --diagnose and a positive timeout")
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
            keep_alive = (f" --diagnose-keep-alive {args.diagnose_keep_alive}"
                          if args.diagnose_keep_alive is not None else "")
            report.write(f"- 測試計畫 v1.4（2026-12-09），本機工作區基線。\n"
                         f"- 入口 `python {entry.as_posix()} {args.case} --port {args.port}"
                         f"{f' --users {args.users} --round {args.round}' if args.case == 'ST-05' else ''}"
                         f"{' --pilot' if args.pilot else ''}{' --diagnose' if args.diagnose else ''}{keep_alive}"
                         f"{f' --workers {args.workers}' if args.workers > 1 else ''}`。\n")
            if args.pilot or args.case == "SMOKE-LOCAL":
                report.write("- 本報告記錄預跑。正式結果依計畫環境及門檻判定。\n")
            if args.diagnose:
                report.write("- 本報告另存診斷時間線，診斷輪用於定位瓶頸。\n")
            report.write("\n".join(run.extra + files) + "\n")
            result = run.logs / "result.json"
            if result.is_file():
                report.write("\n```json\n" + result.read_text(encoding="utf-8").strip() + "\n```\n")
    return int(status != "PASS")


if __name__ == "__main__":
    raise SystemExit(main())
