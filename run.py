import subprocess
import sys
import time
import signal
from pathlib import Path

ROOT = Path(__file__).resolve().parent

SERVICES = [
    (
        "Monitor",
        [
            sys.executable,
            "-u",
            "src/main.py",
            "--service",
            "--interval", "60",
            "--duration", "30"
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
            "--host", "127.0.0.1",
            "--port", "8000",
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

            process = subprocess.Popen(
                command,
                cwd=directory,
                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP
            )

            processes.append((name, process))

        print("\nDashboard: http://127.0.0.1:5173")
        print("API:       http://127.0.0.1:8000")
        print("API Docs:  http://127.0.0.1:8000/docs")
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