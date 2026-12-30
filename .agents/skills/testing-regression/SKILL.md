---
name: testing-regression
description: >-
  Guides writing and running offline unittest regression suites, synthetic
  fixtures, temporary SQLite tests, in-process FastAPI checks, and coverage
  reports for Network Monitor. Use when adding tests or verifying changes.
---

# Automated Testing and Regression Prevention

## Conventions

- Use Python standard-library `unittest` under `tests/`.
- Reuse `tests/db_support.py` for isolated temporary SQLite databases and
  `tests/packet_support.py` for synthetic Ethernet/IP/ICMP/TCP/UDP/ARP frames.
- Mock `subprocess.run`, `socket.gethostbyaddr`, Scapy `sniff`, and
  `WindowsEchoSender` so tests never generate live traffic or touch `data/`.
- Run FastAPI endpoint tests in process via `TestClient`.
- Measure both statement and branch coverage using `.coveragerc` (`branch = True`).
- Prioritize under-covered modules when adding regression tests:
  `discovery.py`, `enrichment.py`, `capture.py`, `main.py`, and `monitor.py`.

## Verification

```powershell
$env:PYTHONPATH = "src"
.venv\ci-backend\Scripts\python.exe -B -m coverage run -m unittest discover -s tests -v
.venv\ci-backend\Scripts\python.exe -B -m coverage report
```

Note: Inside restricted Windows sandboxes, `IcmpCreateFile` in
`test_native_handle_can_be_opened_without_sending` may fail with `WinError 5`.
Report sandbox-blocked tests honestly rather than claiming a full pass.
