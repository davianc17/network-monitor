---
name: security-dependency-audit
description: >-
  Audits Network Monitor for security, privacy, input validation, subprocess
  safety, CORS/loopback restrictions, locked dependencies, and CI workflow
  hardening. Use when reviewing untrusted inputs, PowerShell/subprocess calls,
  FastAPI endpoints, or dependency updates.
---

# Security and Dependency Auditing

## Checklist

1. Network binding & API:
   - Confirm `api.host` and `api.allowed_origins` remain restricted to loopback.
   - Note that the local API intentionally has no authentication.
2. Subprocess & shell safety:
   - Audit every `subprocess.run` call for argument lists vs. string interpolation.
   - Specifically inspect `src/enrichment.py:get_local_mac()` (PowerShell string
     interpolation with `local_ip`) and validate inputs as `IPv4Address`.
3. Privacy:
   - Ensure packet payloads, private telemetry, live DBs, and secrets are never
     logged, committed, or written to docs/benchmarks.
4. Dependencies & CI:
   - Verify `requirements-ci.txt` hashes and `frontend/package-lock.json`.
   - Verify GitHub Actions use SHA-pinned actions and read-only permissions.
5. Never disable security controls or weaken Windows policies to resolve errors.

## Verification

```powershell
.venv\ci-backend\Scripts\python.exe -m pip check
.venv\ci-backend\Scripts\python.exe -m pip_audit --require-hashes --disable-pip -r requirements-ci.txt
Push-Location frontend
npm.cmd audit --audit-level=high
Pop-Location
```

Record the query date and note that zero advisories only reflects known
database entries at check time.
