---
name: python-backend
description: >-
  Guides changes to Network Monitor's Python 3.12 backend under src/, CLI in
  src/main.py, FastAPI routes in src/api.py, and TOML configuration in
  src/config.py. Use when editing or reviewing backend Python modules.
---

# Python Backend Development

## Conventions

- Target Python 3.12 on Windows; run modules with `PYTHONPATH=src`.
- Keep configuration immutable and validated in `src/config.py`; accept optional
  explicit overrides at function boundaries rather than mutating global `CONFIG`.
- Preserve existing FastAPI response fields and HTTP status codes (`/api/health`,
  `/api/live`, `/api/ready`, `/api/status`, and resource endpoints).
- Use `logging.getLogger(__name__)` for library modules; keep `print()` strictly
  for CLI display helpers in `src/main.py`.
- Avoid bare `except Exception` that swallows programming errors; follow the
  recoverable vs. fatal classification in `src/service.py`.
- Use explicit timeouts on all `subprocess.run` and SQLite calls.

## Verification

```powershell
.venv\ci-backend\Scripts\python.exe -m compileall -q src
.venv\ci-backend\Scripts\python.exe -m ruff check --select E9,F63,F7,F82 src tests scripts benchmarks run.py
.venv\ci-backend\Scripts\python.exe src/main.py --help
```

Follow up with the `testing-regression` skill for `unittest` and coverage checks.
