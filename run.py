import subprocess
import os
import sys
import time
import signal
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

    try:
        print("=" * 60)
        print("NETWORK MONITOR - DEVELOPMENT ENVIRONMENT")
        print("=" * 60)

        for name, command, directory in SERVICES:
            print(f"Starting {name}...", flush=True)
            environment = os.environ.copy()
            if config_path := environment.get("NETWORK_MONITOR_CONFIG"):
                environment["NETWORK_MONITOR_CONFIG"] = str(Path(config_path).resolve())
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

        while True:
            for name, process in processes:
                if process.poll() is not None:
                    raise RuntimeError(
                        f"{name} exited with code "
                        f"{process.returncode}"
                    )

            time.sleep(1)

    except KeyboardInterrupt:
        print("\nShutdown requested.")

    except Exception as error:
        print(f"\nError: {error}")

    finally:
        print("Stopping all services...")

        for name, process in processes:
            if process.poll() is None:
                try:
                    process.send_signal(
                        signal.CTRL_BREAK_EVENT
                    )
                except OSError:
                    pass

        for name, process in processes:
            try:
                process.wait(timeout=40)
            except subprocess.TimeoutExpired:
                subprocess.run(
                    [
                        "taskkill",
                        "/PID", str(process.pid),
                        "/T", "/F"
                    ],
                    capture_output=True
                )

            print(f"{name} stopped.")

        print("Network Monitor stopped.")


if __name__ == "__main__":
    main()
