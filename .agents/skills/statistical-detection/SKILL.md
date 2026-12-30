---
name: statistical-detection
description: >-
  Guides review and evaluation of Network Monitor's active anomaly rules
  (src/detection.py) and passive median/MAD statistical detection
  (src/traffic_detection.py). Use when modifying thresholds, baselines,
  confirmation/recovery hysteresis, or replay safety.
---

# Statistical Detection and Evaluation

## Core Invariants

- Never include the current measurement in its own historical baseline
  (`WHERE c.id < ?`).
- Passive thresholds use:
  `max(min_threshold, median * spike_multiplier, median + mad_multiplier * 1.4826 * MAD)`.
- Passive baselines require comparable capture durations
  (`min_duration_ratio` to `max_duration_ratio`).
- Adjusted baselines must also match `adapter_id` and `method`.
- Raw metrics drive live passive alerts; adjusted metrics are comparison-only
  via `compare_traffic_attribution()` unless explicitly approved for cutover.
- Reevaluating the same scan or capture must not increment `occurrences` or
  duplicate resolved device-change events.
- Active and passive alerts require consecutive confirmation and recovery
  observations before opening or resolving.

## Verification

```powershell
$env:PYTHONPATH = "src"
.venv\ci-backend\Scripts\python.exe -B -m unittest tests.test_detection tests.test_traffic_attribution -v
```
