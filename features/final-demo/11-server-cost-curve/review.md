# Review — Server cost curve

## Verdict

The implementation meets the spec. It reuses `choose_threshold`, `evaluate`, `read_records`, `filter_usable`, `bootstrap_ci` and `detection_config.read` without changing them, and it computes everything before writing. The generated findings match `findings/detection-cascade.md` on the shipped point: the 0.01 row has threshold 0.8646, 11.6% of calls avoided and 0.89% accuracy lost (CI 0.63 to 1.19%). That equals 0.0089 [0.0063, 0.0119], and `detection.json` stores 0.8646348714828491. I checked the arithmetic by hand. Random keep is 0.1155 × (0.7804 − 0.6331) = 1.70%. Server GFLOPs avoided are 0.11551 × 1000 × 258.537 = 29,863. `app/assets/models/detection.json` has no diff against `main`. Tests pass: 18 in `tests/analysis/cost`, 425 in `tests/analysis` plus `tests/coco`. Ruff and mypy are clean.

There are no blockers. The main issue is that the findings say "0 left out" for the calibration scans, while `findings/cascade-replay.md` says "Left out: 3" for the same 305 scans. No number in the curve changes, but A8 would cite two files that disagree about the same data, so it should be fixed (S1).

## Acceptance Criteria

1. **Thresholds equal the tuning rule's choice on validation; the 0.01 threshold is 0.8646.** MET. `training/analysis/cost/curve.py:78` calls `choose_threshold(validation, tolerance)` for each entry of `TOLERANCES` (`curve.py:21`). `tests/analysis/cost/test_curve.py:51-54` asserts equality. `findings/server-cost-curve.md:21` shows 0.8646, which matches `detection.json` `cascade.threshold` 0.8646348714828491. The check against the shipped value is a manual one (see S2).
2. **Test calls avoided and accuracy lost with interval match the existing test evaluation.** MET. `curve.py:79` reuses `evaluate(test, threshold)`, and `test_curve.py:57-62` asserts equality. On real data, `findings/server-cost-curve.md:21` (11.6%, 0.89%, 0.63 to 1.19%) matches `findings/detection-cascade.md` (286 of 2476 avoided, 0.0089 [0.0063, 0.0119]).
3. **Random baseline = avoided share × (server − phone) on test.** MET. `curve.py:88`, `test_curve.py:65-69`. Checked by hand on the 0.01 row.
4. **Server GFLOPs avoided per 1,000 scans = share × 1,000 × server GFLOPs from `detection.json`.** MET. `curve.py:89` reads its GFLOPs from `detection_config.read(config_path).gflops` (`run.py:51`). Tested in `test_curve.py:72-78`. 29,863 is correct for 258.537 GFLOPs.
5. **Calibration escalated share and objects-found share with interval are reported.** MET. `curve.py:80-92`, `report.py:47-48`, `test_curve.py:81-91`, `findings/server-cost-curve.md:21-25`.
6. **Both files are written and `detection.json` is unchanged.** MET. `run.py:55-57` writes them, and the command never opens the config for writing. `git diff main...feature -- app/` is empty. No test asserts that the config file's bytes are unchanged after `run` (see S3).
7. **Missing validation, test or calibration data writes nothing and names what is missing.** MET. `run.py:44-50` raises `MissingDataError("validation" | "test")`, or `TooFewScansError` ("N usable calibration scans; need at least 30") from `filter_usable` before anything is written. Tested for missing test records (`test_run.py:100-109`) and too few scans (`test_run.py:112-120`). Missing validation is not tested, and when several sources are missing only the first one is named (N1).
8. **Two runs give identical files.** MET. `test_run.py:83-97` compares bytes across two runs in Postgres. `test_report.py:64-73` checks renders. The PNG is saved with `metadata={"Software": None}` (`report.py:138`).

## Scope

The diff matches the plan's Files Changed table exactly: `training/analysis/cost/{__init__,curve,report,run}.py`, the three test modules plus `__init__.py`, and the two generated findings files. No existing file was edited. Nothing is out of scope.

## Blockers

None.

## Suggestions

#### S1 — "0 left out" disagrees with the replay's count for the same scans

- **File:** `training/analysis/cost/run.py:50`, `training/analysis/cost/curve.py:121`, `findings/server-cost-curve.md:14`
- **Issue:** `left_out` comes only from `filter_usable`. It ignores the calibration scans that `read_calibration_scans` already dropped (those with no round trip, ping or idle gap). So the findings say "305 used, 0 left out", while `findings/cascade-replay.md:12-13` says "Used: 305 / Left out: 3" for the same data. The numbers are unaffected, but the report contradicts the replay findings that A8 also cites, and "0 left out" is false.
- **Fix:** Count every calibration scan the way the replay does: `count_calibration_scans(engine)` in `analysis/replay/run.py:40`. Moving it to `analysis.latency.records` beside `read_calibration_scans` would avoid importing one CLI module from another. Pass the total into `compute_curve` (or build the `UsableScans` with `left_out = total - len(usable)`) and regenerate the findings. Add an unmeasured calibration scan to `test_run.py` and assert `calibration_left_out == 1`.
- **Decision:** Accepted — addressed in "Address S1–S3 and N1–N3: cost curve left-out count, shipped check and cleanups"

#### S2 — The "shipped threshold is the 0.01 row" sentence is hard-coded, not checked

- **File:** `training/analysis/cost/report.py:70`
- **Issue:** The setup line always says the shipped threshold is the 0.01 row and is unchanged. Nothing compares `rows[0].threshold` with `detection.json`'s `cascade.threshold`. If the validation records ever changed, the findings would still say this while showing a different threshold. AC1's "equals 0.8646" is currently confirmed only by reading the 4-decimal table.
- **Fix:** `run.py` already reads the config, so pass `cascade.threshold` into the curve or report. Print the shipped value at full precision in Setup, and either assert that it equals the 0.01 row's threshold or state the mismatch in the findings. Add a unit test for both cases.
- **Decision:** Accepted — addressed in "Address S1–S3 and N1–N3: cost curve left-out count, shipped check and cleanups"

#### S3 — No test that `detection.json` is byte-identical after a run

- **File:** `training/tests/analysis/cost/test_run.py:83-97`
- **Issue:** The spec says `detection.json` must not change. The integration test writes a config to `tmp_path` but never checks that its bytes are the same after `run`. This currently rests on the implementer's manual check.
- **Fix:** In `test_run_writes_findings_and_is_reproducible`, read `settings.read_bytes()` before and after the two runs and assert they are equal.
- **Decision:** Accepted — addressed in "Address S1–S3 and N1–N3: cost curve left-out count, shipped check and cleanups"

## Nitpicks

#### N1 — Missing data reports only the first missing source; missing validation is untested

- **File:** `training/analysis/cost/run.py:44-50`
- **Issue:** If validation and test are both empty, only "validation" is named, and calibration is never checked. The spec says the command "says which". There is no test for missing validation records.
- **Fix:** Read all three sources, collect every missing name, and raise once with all of them. Add a missing-validation case to `test_run.py`.
- **Decision:** Accepted — addressed in "Address S1–S3 and N1–N3: cost curve left-out count, shipped check and cleanups"

#### N2 — The two interval styles in one table row differ

- **File:** `training/analysis/cost/report.py:36,45`
- **Issue:** Accuracy lost is shown as "0.89% (0.63 to 1.19%)" and objects found as "67.0% (63.7-70.5%)" in the same row (`findings/server-cost-curve.md:21`).
- **Fix:** Use one format for both. The replay's "a-b%" style would match `cascade-replay.md`.
- **Decision:** Accepted — addressed in "Address S1–S3 and N1–N3: cost curve left-out count, shipped check and cleanups"

#### N3 — `evaluate` is called again just to read the baselines

- **File:** `training/analysis/cost/curve.py:111`
- **Issue:** `compute_curve` re-runs `evaluate(test, rows[0].threshold)`, with its bootstrap, only to read `n_images`, `local.mean` and `server.mean`, which do not depend on the threshold. This is a redundant bootstrap on the real 2,476-image test split.
- **Fix:** Return those three values from the first `_row` evaluation, or compute them directly from the test frame.
- **Decision:** Accepted — addressed in "Address S1–S3 and N1–N3: cost curve left-out count, shipped check and cleanups"

## Tests

- Added `test_curve.py` (8 tests), `test_report.py` (7) and `test_run.py` (3, using a disposable Postgres database through `postgres_engine`). All 18 pass, and `tests/analysis` plus `tests/coco` gives 425 passed. Ruff and mypy are clean on `analysis/cost` and `tests/analysis/cost`.
- The unit tests compare the curve with `choose_threshold` and `evaluate` directly, which covers AC1 and AC2 well. The calibration fixture uses scores 0.0 and 1.5, so the escalated split does not depend on which thresholds are tuned. That makes the test stable, but it never checks that different thresholds produce different escalated shares on calibration data. Optional: add one scan with a score between two tuned thresholds.
- Gaps: every inserted calibration scan is usable, so the left-out count is never tested (S1). The config's bytes are not checked after a run (S3). Missing validation is not tested (N1).
- The implementation report says `test_curve.py` has 7 tests; it has 8. This only affects the process record.

## Recommended Decisions

- **S1** — Accept — The fix is small and makes the cost-curve and replay findings agree on the same 305/308 scans before A8 cites both.
- **S2** — Accept — It turns the hard-coded "unchanged" claim into a check, using the config the command already reads.
- **S3** — Accept — It is a two-line assertion that locks in a spec requirement that is currently verified only by hand.
- **N1** — Accept — Naming every missing source is cheap, matches the spec's "says which", and closes the missing-validation test gap.
- **N2** — Accept — Consistent interval formatting in a table the report will quote is a trivial change.
- **N3** — Decline — The extra bootstrap costs seconds on one offline command, and the current code is clear.
