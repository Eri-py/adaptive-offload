# Cascade replay on the calibration scans — Implementation Plan

## Summary

A new offline command, `python -m analysis.replay.run` (run from `training/`), reads the calibration scans and replays the app's deterministic routing rule on each scan. It does this under budgets of 300, 400, 500, 600, 800 and 1000 ms, plus no budget. It reports per-budget offload, budget-met and objects-found results with bootstrap intervals, alongside always-phone and always-server baselines. On the held-out 20% only, it also compares the recorded fallback estimate with the fitted model's prediction. It writes `findings/cascade-replay.md` and `findings/cascade-replay.png`.

## Approach & Key Decisions

- **New package `training/analysis/replay/`**, next to `analysis/latency/` and `analysis/live/`, which it reuses and does not change:
  - `read_calibration_scans`, the existing query, so the scans come in the same order as the fit
  - `FIT_FRACTION`, `MIN_SCANS`, `DEFAULT_MODEL_PATH` and `ENV_PATH` from `analysis/latency/fit.py`
  - `bootstrap_ci`, `Interval` and `DEFAULT_RESAMPLES` from `analysis/live/metrics.py`

  The live-evaluation command is untouched (spec: out of scope).
- **The rule is a Python mirror of `app/services/cascadeRule.ts`.** A mismatch would be caught by the tests. Any other mirror would make the replay disagree with the app:
  - It uses each scan's recorded `threshold` and `phone_ms`, so the frozen threshold is never re-tuned ([[project-routing-rule-stays-deterministic]] memory).
  - Confident means `image_score >= threshold`.
  - With no budget, an unsure scan escalates.
  - With a budget, an unsure scan escalates when `predicted <= budget - phone_ms`.

  `predicted_round_trip_ms` is never null on calibration scans. The rule still handles null the app's way, which is to keep the phone's answer.
- **The held-out split is the fit's split:** after filtering, `int(n * FIT_FRACTION)` of the oldest-first usable scans form the fit part, and the rest are held out. The fitted model is read from `app/assets/models/round-trip-model.json`, the file the app ships. Its prediction is `intercept + ping·ping_ms + upload_kb·payload_bytes/1000 + idle_s·idle_ms/1000`, floored at the ping, which mirrors `roundTripModel.ts`. If `"model": null`, the comparison is skipped and the reason is stated.
- **Everything is computed before anything is written**, as in `analysis.latency.fit` and `analysis.live.evaluate`.
  - Bootstraps use a fixed seed per statistic, so two runs give identical files.
  - The PNG is saved without a matplotlib version, the same way `analysis/latency/report.py` saves.
- **The database is read-only.** There are no migrations and no starting or stopping of anything (CLAUDE.md, Infrastructure). Only the integration test touches Postgres, through the existing disposable `postgres_engine` fixture.

## Out of Scope

- Any change to the app, the routing rule or the frozen threshold.
- Collecting new scans, or a second network.
- Re-fitting the round-trip model.
- Replaying how the fallback estimate's history would have changed under a budget. This is stated as a caveat instead.
- Changes to the live-evaluation or fit commands.

## Dependencies and Configuration

None. Everything the command needs is already in the training environment: numpy, pandas, matplotlib and SQLAlchemy.

## Files Changed

| Path | Action | Purpose | Why |
|------|--------|---------|-----|
| `training/analysis/replay/__init__.py` | add | Package marker | New analysis package |
| `training/analysis/replay/replay.py` | add | Usable-scan filter, rule mirror, per-budget replay, baselines, held-out comparison | Core computation, pure functions over a DataFrame |
| `training/analysis/replay/report.py` | add | Findings markdown and figure | Same split as `analysis/latency/report.py` |
| `training/analysis/replay/run.py` | add | CLI: read, compute, render, write; print counts | The command the user runs |
| `training/tests/analysis/replay/__init__.py` | add | Test package marker | Mirrors the other analysis test packages |
| `training/tests/analysis/replay/test_replay.py` | add | Unit tests for filter, rule, replay, baselines, split, model prediction | Spec ACs on the replay logic |
| `training/tests/analysis/replay/test_report.py` | add | Unit tests for the report text and figure | Spec ACs on the output |
| `training/tests/analysis/replay/test_run.py` | add | Integration test against Postgres; deterministic rerun; refusal under 30 scans | The wired command end to end |

## Tasks

### Task 1 — Replay computation

- **Objective:** Pure functions that turn a DataFrame of calibration scans into the per-budget replay results, the baselines and the held-out estimator comparison.
- **Files:** `training/analysis/replay/__init__.py`, `training/analysis/replay/replay.py`, `training/tests/analysis/replay/__init__.py`, `training/tests/analysis/replay/test_replay.py`
- **Details:**
  - **Input.** A DataFrame shaped like the output of `analysis.latency.records.read_calibration_scans`. It is already oldest first. Its columns include `server_round_trip_ms`, `phone_found`, `server_found`, `known_objects`, `image_score`, `threshold`, `phone_ms`, `predicted_round_trip_ms`, `ping_ms`, `payload_bytes`, `idle_ms` and `recorded_at`.
  - **Usable filter.** A scan is usable if it has a non-null `server_round_trip_ms`, `phone_found` and `server_found`, and `known_objects > 0`. Return the usable frame and the count left out. Fewer than `MIN_SCANS` usable scans raises an error carrying the count. Reuse `MIN_SCANS` and `FIT_FRACTION` from `analysis.latency.fit`.
  - **`BUDGETS_MS = (300, 400, 500, 600, 800, 1000)`**, plus `None` for no budget.
  - **Rule mirror of `app/services/cascadeRule.ts`, vectorised:**
    - `image_score >= threshold` stays on the phone.
    - Otherwise, a `None` budget escalates.
    - Otherwise, a null prediction keeps the phone's answer.
    - Otherwise, escalate when `predicted <= budget - phone_ms`.
  - **Per-scan outcomes.**
    - An escalated scan waits `phone_ms + server_round_trip_ms` and is credited with `server_found`.
    - Any other scan waits `phone_ms` and is credited with `phone_found`.
  - **Per-budget summary:**
    - offload share
    - budget-met share (`wait <= budget`), only when the budget is not `None`
    - objects-found share (sum credited / sum `known_objects`)
    - median and p90 wait
    - server calls saved relative to always-server, as a count and a share
  - **Intervals.** The three shares carry 95% intervals from `analysis.live.metrics.bootstrap_ci`, resampling rows of `[escalated, met, credited, known]`. The found share is computed from summed columns over the resampled rows. Use a fixed distinct seed per statistic, and pass `resamples` through so tests can use a small number.
  - **Baselines.**
    - Always-phone and always-server: objects-found share with an interval, and median and p90 wait.
    - Always-server also gets its budget-met share for each budget.
  - **Held-out comparison.**
    - Split the usable frame at `int(n * FIT_FRACTION)` and keep the tail.
    - Parse the model JSON: version 1, with `model` null or holding `intercept_ms`, `ping_ms`, `upload_kb` and `idle_s`.
    - Prediction is `max(ping_ms, intercept + ping·ping_ms + upload_kb·payload_bytes/1000 + idle_s·idle_ms/1000)`.
    - Replay the tail under every budget with the recorded `predicted_round_trip_ms` and with the model prediction.
    - With a null model, return a "skipped" result with the reason "the app ships no fitted model".
  - Return the whole thing as frozen dataclasses.
- **Success criteria:** `test_replay.py` passes and covers:
  - the filter: each left-out reason, and the count
  - the refusal under 30
  - a confident scan stays on the phone under every budget
  - an unsure scan with no budget goes to the server, with the right wait and credit
  - the fits and does-not-fit boundary, including exact equality
  - a null prediction keeps the phone's answer
  - the per-budget shares, waits and calls saved on a small hand-computed frame
  - the baselines, including always-server's budget-met share
  - the held-out split size and that it is the tail
  - the model prediction, including the ping floor
  - a null model gives the skipped result
  - same input and seed give equal results

### Task 2 — Findings report and figure

- **Objective:** Render the replay results as `cascade-replay.md` text and a matplotlib figure, both in memory.
- **Files:** `training/analysis/replay/report.py`, `training/tests/analysis/replay/test_report.py`
- **Details:** Follow `training/analysis/latency/report.py`: `matplotlib.use("Agg")`, the `REPORT_FILE` and `FIGURE_FILE` constants (`cascade-replay.md`, `cascade-replay.png`), and a save helper that strips the matplotlib version from the PNG metadata and closes the figure.

  The markdown has these sections:
  1. **Scans:** used and left out, and the time range.
  2. **Replay by budget:** one table, with a row per budget (300 … 1000 ms, then "No budget"). Columns: offload share, budget met, objects found (each with its interval), median and p90 wait, and server calls saved. Budget met shows "—" for no budget.
  3. **Baselines:** always-phone and always-server, plus always-server's budget met per budget.
  4. **Estimator comparison on held-out scans:** the held-out count, and the same per-budget columns for "Recorded estimate" and "Fitted model". If skipped, a line giving the reason.
  5. **Caveats:**
     - The recorded estimate came from a run where every unsure scan offloaded.
     - All scans come from one network.
     - The fitted model was fitted on the other 80% of these scans.
  6. **Regenerate:** the command line.

  The figure plots objects-found share and budget-met share against budget (x axis: 300–1000 ms). It draws horizontal reference lines at the always-phone and always-server found shares, and labels the axes and legend. Use plain percentages and ms values with no excess precision.
- **Success criteria:** `test_report.py` passes and covers:
  - every section heading is present
  - one table row per budget, with "No budget" last
  - the caveats appear
  - the skipped comparison shows its reason
  - the figure renders and saves a PNG to a temporary directory
  - two renders of the same results give byte-identical markdown and PNG

### Task 3 — Command and integration test

- **Objective:** Wire reading, computing, rendering and writing into `python -m analysis.replay.run`, and test it against Postgres.
- **Files:** `training/analysis/replay/run.py`, `training/tests/analysis/replay/test_run.py`
- **Details:**
  - **Arguments:** `argparse` with `--model` (default `DEFAULT_MODEL_PATH` from `analysis.latency.fit`) and `--findings-dir` (default the repo `findings/`).
  - **Loading:** `load_dotenv(ENV_PATH)`, then `common.db.get_engine()`.
  - **`run(engine, model_path, findings_dir, resamples=DEFAULT_RESAMPLES)`:**
    1. Read via `read_calibration_scans`.
    2. Compute.
    3. Render both outputs.
    4. Only then write both files.
    5. Return the results.
  - **On success,** print the used and left-out counts and the two written paths.
  - **On too few scans,** print the message (with the count), write nothing and exit 1.
  - **Integration test** with the existing `postgres_engine` fixture (see `tests/analysis/latency/test_records.py`, which builds rows with `tests.analysis.live.test_records._scan`):
    - Insert at least 30 usable calibration scans, plus a few unusable ones and a camera scan.
    - Write a model JSON to `tmp_path`.
    - Assert both files exist and the left-out count is right.
    - Assert a second run gives byte-identical files.
    - Assert fewer than 30 usable scans writes nothing.
    - Use a small `resamples` value.
- **Success criteria:**
  - `test_run.py` passes.
  - `ruff check` and `ruff format --check` are clean on `analysis/replay` and `tests/analysis/replay`.

### Task 4 — Regression test run

- **Objective:** Run every test that exercises code added or modified in this plan, and confirm all pass.
- **Files:** none changed
- **Success criteria:**
  - `pytest tests/analysis` passes from `training/`, covering replay, latency and live.
  - `ruff check .` is clean in `training/`.
