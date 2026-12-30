import subprocess
import os
import sys
import time
import signal
import threading
from pathlib import Path
from src.config import CONFIG

ROOT = Path(__file__).resolve().parent
API_HOST = f"[{CONFIG.api.host}]" if ":" in CONFIG.api.host else CONFIG.api.host
API_URL = f"http://{API_HOST}:{CONFIG.api.port}"

SERVICES = [
    (
        "Monitor",
        [
            sys.executable,
            "-u",
            "src/main.py",
            "--service"
        ],
        ROOT
    ),
    (
        "API",
        [
            sys.executable,
            "-m",
            "uvicorn",
            "api:app",
            "--app-dir", "src",
            "--host", CONFIG.api.host,
            "--port", str(CONFIG.api.port),
            "--reload"
        ],
        ROOT
    ),
    (
        "Frontend",
        [
            "cmd.exe", "/c",
            "npm.cmd", "run", "dev",
            "--",
            "--host", "127.0.0.1",
            "--strictPort"
        ],
        ROOT / "frontend"
    )
]


def main():
    processes = []
    exit_code = 0
    stopping = False
    break_signal = getattr(signal, "SIGBREAK", None)
    previous_handler = None

    def request_stop(_signum, _frame):
        nonlocal stopping
        stopping = True

    if break_signal is not None and threading.current_thread() is threading.main_thread():
        previous_handler = signal.signal(break_signal, request_stop)

    try:
        print("=" * 60)
        print("NETWORK MONITOR - DEVELOPMENT ENVIRONMENT")
        print("=" * 60)

        for name, command, directory in SERVICES:
            print(f"Starting {name}...", flush=True)
            environment = os.environ.copy()
            if config_path := environment.get("NETWORK_MONITOR_CONFIG"):
                environment["NETWORK_MONITOR_CONFIG"] = str(Path(config_path).resolve())
            if database_path := environment.get("NETWORK_MONITOR_DB"):
                environment["NETWORK_MONITOR_DB"] = str(Path(database_path).resolve())
            if name == "Frontend" and API_URL != "http://127.0.0.1:8000":
                environment.setdefault("VITE_API_URL", f"{API_URL}/api")

            process = subprocess.Popen(
                command,
                cwd=directory,
                env=environment,
                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP
            )

            processes.append((name, process))

        print("\nDashboard: http://127.0.0.1:5173")
        print(f"API:       {API_URL}")
        print(f"API Docs:  {API_URL}/docs")
        print("\nPress Ctrl+C to stop all services.\n")

        while not stopping:
            for name, process in processes:
                if process.poll() is not None:
                    raise RuntimeError(
                        f"{name} exited with code "
                        f"{process.returncode}"
                    )

            time.sleep(1)
        print("\nShutdown requested.")

    except KeyboardInterrupt:
        print("\nShutdown requested.")

    except Exception as error:
        print(f"\nError: {error}")
        exit_code = 1

    finally:
        try:
            if not stop_children(processes):
                exit_code = 1
        finally:
            if previous_handler is not None:
                signal.signal(break_signal, previous_handler)

    return exit_code


def stop_children(processes):
    clean = True
    print("Stopping all services...")

    for _, process in processes:
        if process.poll() is None:
            try:
                process.send_signal(signal.CTRL_BREAK_EVENT)
            except OSError:
                pass

    deadline = time.monotonic() + CONFIG.service.shutdown_timeout_seconds + 5
    for name, process in processes:
        try:
            process.wait(timeout=max(0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            clean = False
            print(f"{name} exceeded the shutdown deadline. Requesting forced stop.")
            try:
                subprocess.run(
                    ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                    capture_output=True,
                    timeout=5,
                )
                process.wait(timeout=2)
            except (OSError, subprocess.TimeoutExpired):
                print(f"Could not confirm that {name} exited.")
                continue

        print(f"{name} stopped.")

    print("Network Monitor shutdown finished.")
    return clean


if __name__ == "__main__":
    raise SystemExit(main())
