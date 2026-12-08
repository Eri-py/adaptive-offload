# Review — Cascade replay on the calibration scans

## Verdict

The implementation is clean, small and close to the spec. The rule mirror in `training/analysis/replay/replay.py:129-146` matches `app/services/cascadeRule.ts:21-32` line for line: confident is `>=`, no budget escalates, a null estimate keeps, and an equal fit escalates. The model prediction (`replay.py:269-279`) matches `predictRoundTrip` in `app/services/roundTripModel.ts:100-107`, including the ping floor. The held-out split uses the fit's `int(n * FIT_FRACTION)` arithmetic. All 44 replay tests pass, including the two Postgres integration tests. `ruff check`, `ruff format --check` and `mypy` are clean. On the real data the numbers look consistent. There are 305 used scans, and the held-out count is 61, which matches the shipped model's `fit_scans: 244 / test_scans: 61`. Always-server's found share (67%) equals the no-budget replay's within rounding, and offload is 0% at 300 ms, which fits a phone time near 123 ms.

There is one blocker. The "left out" count only covers rows that `read_calibration_scans` already returned, so a calibration scan with no measured server round trip is never counted as left out. That breaks an acceptance criterion (B1). The other findings are polish: the held-out split could drift from the fit's split, one caveat is shortened, and the figure lacks the always-server budget-met reference.

## Acceptance Criteria

1. **≥30 usable scans → both files are written and the counts are printed. MET.**
   - Writes: `run.py:222-231`. Prints: `run.py:235-243` and `run.py:257`.
   - Integration test: `tests/analysis/replay/test_run.py:180-194`.
2. **A scan with no RTT, a missing found count or zero ground truth is left out and counted. PARTIAL.**
   - `filter_usable` (`replay.py:113-121`) counts all four reasons, and the unit tests cover them (`test_replay.py:74-87`).
   - In the wired command, though, `read_calibration_scans` (`analysis/latency/records.py:19-24`) already drops calibration rows with a null `server_round_trip_ms` in SQL. They never reach `filter_usable` and are not counted. See B1.
   - The integration test (`test_run.py:160-170`) inserts no null-RTT calibration row, so this gap is not tested.
3. **Fewer than 30 usable scans → nothing written, and the message gives the count. MET.**
   - `compute_replay` raises before `mkdir` (`run.py:223` comes before `run.py:229`).
   - The message comes from `TooFewScansError` (`analysis/latency/fit.py:54`).
   - Tested at `test_run.py:197-205`.
4. **A confident scan stays on the phone under every budget, credited with the phone's count. MET.**
   - Code: `replay.py:137`, `replay.py:146` and `replay.py:185`.
   - Test: `test_replay.py:101-111`.
5. **An unsure scan with no budget goes to the server, waits phone + RTT, and gets the server's count. MET.**
   - Code: `replay.py:138-140` and `replay.py:184-185`.
   - Test: `test_replay.py:113-119`.
6. **An unsure scan with a budget escalates when predicted ≤ budget − phone, otherwise it stays and waits phone only. MET.**
   - Code: `replay.py:143-146`.
   - Tests: `test_replay.py:121-137` (equality boundary and null prediction).
7. **Each of the six budgets plus no budget has the five results, and the three shares have bootstrap CIs. MET.**
   - Code: `replay.py:175-213`.
   - Seeds are fixed (`replay.py:26-31`), and resampling is by scan row (`replay.py:187-189`).
8. **Always-phone and always-server are reported, with always-server's budget met per budget. MET.**
   - Code: `replay.py:216-250`, rendered at `report.py:62-79`.
9. **With a fitted model, the comparison covers only the latest 20%, shows both estimates per budget, and floors the model at the ping. MET, with S1.**
   - Code: `replay.py:282-298` and `replay.py:278`.
   - Tests: `test_replay.py:219-263`.
   - This matches the spec's wording ("latest 20% of the usable scans"). The tail matches the fit's test set only when no scan is left out (see S1).
10. **No fitted model → comparison left out, and the findings say why. MET.**
    - Code: `replay.py:291-292` and `report.py:84-85`.
    - Tests: `test_replay.py:245-250` and `test_report.py:91-94`.
11. **The findings state the three caveats. MET, with S2.**
    - Code: `report.py:126-128`.
    - The first caveat leaves out the spec's second sentence, "Under a budget, fewer real round trips would have fed the estimate".
12. **Two runs on the same data give identical files. MET.**
    - Seeded bootstraps, and PNG metadata stripped at `report.py:179`.
    - Tests: `test_report.py:103-113` and `test_run.py:193-194`.

## Scope

The diff matches the plan's Files Changed table exactly: four new source files and four new test files. No existing file was edited, and the app, the rule, the threshold, the fit command and the live-evaluation command are untouched. Nothing is out of scope. The untracked `findings/cascade-replay.md`, `findings/cascade-replay.png` and `findings/birds-36-cell-grid.png` are not on the branch. The first two are this feature's generated outputs and probably belong in the PR. `birds-36-cell-grid.png` has nothing to do with this feature.

## Blockers

#### B1 — Calibration scans with no measured round trip are never counted as left out

- **File:** `training/analysis/replay/run.py:222`, `training/analysis/replay/replay.py:121`
- **Issue:** `read_calibration_scans` filters out `server_round_trip_ms IS NULL` (and null `ping_ms`/`idle_ms`) in SQL (`analysis/latency/records.py:19-24`). So `left_out = len(scans) - len(usable)` never includes those calibration scans. The spec AC says they must be "left out and counted as left out", and the findings' "Left out: 0" may undercount. Rows with null ping/idle are also dropped silently, even though the spec's usable criteria do not mention them.
- **Fix:** Count every calibration scan, for example with a `COUNT(*)` over `photo_source = 'calibration'` or a sibling query that returns all calibration rows. Report `left_out = total_calibration - used`. Add an integration-test row with `server_round_trip_ms=None` and assert that it shows up in the left-out count.
- **Decision:** Accepted — addressed in "Address B1 and S1: count every left-out calibration scan; hold out the fit's own test scans"

## Suggestions

#### S1 — The held-out split can drift from the fit's test set when scans are left out

- **File:** `training/analysis/replay/replay.py:282-284`
- **Issue:** `held_out` splits the *replay-usable* frame at `int(n * 0.8)`. The fit split the *`read_calibration_scans`* frame, which has no found-count or ground-truth filter. If any row is left out for a found count or ground truth, the two `n`s differ, and the replay's "held-out" tail can include scans the model was fitted on. That would break the spec's guarantee that "the model is never scored on the scans it was fitted on". The real data has 0 left out, so today's numbers are unaffected.
- **Fix:** Split the raw `read_calibration_scans` frame at `int(len(raw) * FIT_FRACTION)` first (the fit's exact split), then apply the usable filter to the tail. Another option is to cross-check against the model file's `fit_scans`/`fitted_at`. Add a test where a left-out row sits in the fit portion.
- **Decision:** Accepted — addressed in "Address B1 and S1: count every left-out calibration scan; hold out the fit's own test scans"

#### S2 — The first caveat drops its explanatory sentence

- **File:** `training/analysis/replay/report.py:126`
- **Issue:** The spec's caveat is "The recorded estimate came from a run where every unsure scan was offloaded. Under a budget, fewer real round trips would have fed the estimate." Only the first half is written, so a reader of the A8 report does not learn why the offload-all run matters.
- **Fix:** Append "Under a budget, fewer real round trips would have fed the estimate." to that bullet, and extend `test_caveats_appear` to check for it.
- **Decision:** Accepted — addressed in "Address S2, S3 and N1–N4: replay report and model loading fixes"

#### S3 — The figure has no always-server budget-met reference

- **File:** `training/analysis/replay/report.py:138-174`
- **Issue:** The figure draws the cascade's budget-met curve but only the found-share baselines. The spec asks for the always-phone and always-server levels as reference. The most telling comparison is cascade budget-met against always-server budget-met: on the real data at 500 ms that is 80% against 63%. That comparison is only in the table.
- **Fix:** Plot `results.always_server.met` as a second dashed or dotted line in `MET_COLOUR` or `SERVER_COLOUR`, labelled "Always server: budget met". Always-phone's budget met can be noted in the legend or skipped.
- **Decision:** Accepted — addressed in "Address S2, S3 and N1–N4: replay report and model loading fixes"

## Nitpicks

#### N1 — The `build_report` docstring says the times come from the raw scans

- **File:** `training/analysis/replay/report.py:99`
- **Issue:** The docstring says "the scan times come from the raw scans", but `run.py:224` passes the first and last *usable* scan times.
- **Fix:** Change it to "the first and last usable scan times", or drop the clause.
- **Decision:** Accepted — addressed in "Address S2, S3 and N1–N4: replay report and model loading fixes"

#### N2 — The comparison table's label does not name the estimate the spec describes

- **File:** `training/analysis/replay/report.py:89`
- **Issue:** The spec calls the recorded estimate "ping + allowance". The heading "Recorded estimate" does not tell the A8 reader what that estimate was.
- **Fix:** Use "### Recorded estimate (ping + allowance)".
- **Decision:** Accepted — addressed in "Address S2, S3 and N1–N4: replay report and model loading fixes"

#### N3 — `load_model` is stricter than the app's parser

- **File:** `training/analysis/replay/replay.py:253-266`
- **Issue:** `parseRoundTripModel` (`roundTripModel.ts:67-97`) treats a missing `model` key, a wrong version or a non-finite field as "no model". The Python version raises `KeyError` or `ValueError` instead. This is harmless at the prototype bar, but it is not a mirror.
- **Fix:** Either return `None` with a reason in those cases, which would match the app and feed `skipped_reason`, or add a one-line comment saying the strictness is deliberate.
- **Decision:** Accepted — addressed in "Address S2, S3 and N1–N4: replay report and model loading fixes"

#### N4 — `_interval` is a pass-through wrapper

- **File:** `training/analysis/replay/replay.py:162-163`
- **Issue:** `_interval` only forwards to `bootstrap_ci` with the same arguments, which adds a layer and nothing else. `always_server` already calls `bootstrap_ci` directly (`replay.py:247`), so the two styles are mixed.
- **Fix:** Call `bootstrap_ci(rows, statistic, seed=..., resamples=...)` directly and delete `_interval`.
- **Decision:** Accepted — addressed in "Address S2, S3 and N1–N4: replay report and model loading fixes"

## Tests

- **Added:**
  - `test_replay.py`: 33 cases for the filter, the rule mirror including the equality boundary and null prediction, per-budget shares on a hand-computed frame, baselines, the held-out tail, the model formula and ping floor, `load_model`, and determinism.
  - `test_report.py`: 9 cases for sections, row order, caveats, skipped text, PNG save, and byte-identical reruns.
  - `test_run.py`: 2 Postgres integration tests, for the end-to-end run with a reproducible rerun, and the refusal under 30 scans with nothing written.
- **Results:** all 44 pass (`.venv/bin/python -m pytest tests/analysis/replay`). `ruff` and `mypy` are clean.
- **Gaps:**
  - No integration row with a null `server_round_trip_ms` (B1).
  - No test that the held-out tail lines up with the fit's split when rows are left out (S1).
  - The caveat test checks only the first caveat's first half (S2).
  - The rule tests run on hand-built frames. Nothing cross-checks against the TS rule directly, but the mirror is short and every branch is tested, which is enough at this bar.

## Recommended Decisions

- **B1** — Accept — An AC is not met in the wired command, and the reported left-out count may be wrong. The fix is a small count query plus one test row.
- **S1** — Accept — It makes the "never scored on fitted scans" guarantee hold by construction rather than by luck. The real data is unaffected today, and the change is a few lines.
- **S2** — Accept — It is a one-line text fix that brings the caveat in line with the spec wording the A8 report relies on.
- **S3** — Accept — The always-server budget-met line is the key visual comparison for the report, and adding it is one `ax.plot` call.
- **N1** — Accept — It is a trivial docstring correction.
- **N2** — Accept — It makes the comparison self-explanatory in the findings at no cost.
- **N3** — Decline — The shipped model file is well-formed, and failing loudly on a malformed file is acceptable for an offline analysis command.
- **N4** — Accept — Removing the wrapper is a trivial simplification and makes both call sites consistent.
