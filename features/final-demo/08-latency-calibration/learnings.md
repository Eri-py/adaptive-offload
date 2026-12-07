# Learnings


## Task 1 — migration 0009
- Adding columns to `DetectionScan` breaks `test_detection_scan_migration.py` (it compares 0008 to the whole model, in order). Fixed by excluding the 0009 columns there (file outside the task's list, minimal edit). Future column-adding migrations need the same treatment, or that test should be made cumulative.
- The 0009 test mocks `op.add_column`/`op.drop_column` (no DB), same style as the 0008 test.

## Task 2 — scan-record contract
- `record_detection_scan` uses `record.model_dump()`, so new contract fields reach the model with no change to record.py; the field names must match the model columns exactly.

## Task 3 — calibration manifest
- `build_manifest` still opens each eligible file for width/height (via `build_entry`), so its tests write tiny PIL JPEGs into `tmp_path`; ground truth is synthetic, no COCO needed.
- Real run: 2014 eligible test images written to `training/data/coco/calibration-manifest.json` (gitignored).

## Task 4 — calibration endpoints
- Manifest cache is `functools.cache` on `load_manifest(path)`: exceptions are not cached, so creating the manifest after server start works without a restart. Cache is keyed by path, so env-var changes in tests pick up a different entry.
- The provider `get_calibration_manifest` reads `load_settings()` per request (env-driven); controller tests override it with a tmp-path manifest, and the "no manifest" test uses monkeypatched `CALIBRATION_MANIFEST` instead.

## Task 5
- `app/package.json` has no `lint` script; the app gate is `npx tsc --noEmit` plus `npx jest`.
- `useNetworkMonitor` loads the model asset via `require` at module load (parsed once); a null/invalid asset yields `modelStatus: fallback` with a reason, never a crash.
- `lastRequestAtMs()` is set inside `request()` right after `fetch` is dispatched, so health probes and scan posts both count as requests (idle is measured from either).
- Model path needs at least one probe (latest probe = ping); with a model but no probe the estimate falls back. A missing last-request time is treated as idle 0 in the model.
- `SettingsSheet.tsx` (not in the task's Files list) needed a one-line change, `getEstimate(null)`, to keep compiling.

## Task 6
- explain.ts and sessionSummary.ts key on `outcome.known`/`found`, not `photoSource`, so a calibration photo (non-null `sample`) already scores like a sample; no change was needed there.
- The app has no `lint` script and no prettier config; format with `npx prettier --single-quote --print-width 100`. Plain `prettier --write` reformats whole files.
- `ModelStatus` 'fitted' now carries `fitScans` so Settings can show "Fitted model · N scans".

## Task 7
- `app` has no `lint` script and no eslint config (ESLint 9 rejects .eslintrc); the app quality gate is `npx tsc --noEmit` + jest + prettier.
- `runCalibration` takes an optional `now` dep and a `wait` that resolves (never throws) on abort; the countdown slices the wait into 250 ms ticks so progress shows `waitLeftMs` and a stop request lands within a tick.
- `fetchCalibrationPhoto` saves bytes to `Paths.cache/calibration-<index>.jpg` via `File.create({overwrite:true})` + `write(bytes)`; not exercised by Jest (native import), needs a device check.

## Task 8 — Calibration UI and wiring

- `useDetectionScan.startScan` now resolves with a `ScanResult` (`{ok, outcome}` or `{ok:false, error}`) instead of void; DetectScreen ignores it, the calibration hook passes it straight to `runCalibration` as `scan`. A scan dismissed mid-flight resolves as a failure ("dismissed before it finished").
- Calibration scans share the manual scan's state, so closing the run screen calls `reset()` to avoid the last calibration frame reappearing as a result overlay.
- `ListRow` has no tinted label; the "Start calibration run" action uses `leading={<Text>}` with `isFirst`. Avoided editing ListRow (outside the task's file list).
- The run state has no image id, so the "Last scan" header has no id (mock shows one); add it to `CalibrationState` if wanted.

## Task 9 — Fit command
- `fitted_at` is the last *fit* row's `recorded_at` (not the newest overall row), so reruns on unchanged data are byte-identical; the asset also carries a `test` block (model/baseline error stats) that `parseRoundTripModel` ignores.
- `run()` computes and renders everything before creating any directory or file, so the < 30 refusal leaves the output location untouched.
- The shell has no `python` outside the venv: `source .venv/bin/activate` before ad-hoc scripts.

## Task 10 — live evaluation excludes calibration scans
- `split_calibration` (metrics.py) runs right after `read_scans` and before `label_scans`, so calibration rows are never labelled nor counted as excluded. `calibration_accuracy` is not per-condition (calibration scans are not windowed); `build_report` takes it as an optional `calibration=None` argument and always renders the "Calibration accuracy" section ("no data" when None).
- Best end-to-end check of exclusion: run `evaluate.run` before and after inserting calibration rows and assert the report is identical once the calibration section is removed.

## applyReview
- `startScan` resolves with `{ok, outcome, record}`; a dropped record POST counts as a failed calibration scan and does not reset the three-in-a-row streak.
- Calibration outcomes skip the in-app session (wrapped `onOutcome` in useDetectionScan) but are still posted.
- One reused `calibration.jpg` in the cache, deleted after each scan.
- The fit's test errors floor predictions at the ping, as `predictRoundTrip` does, so the findings match what the phone predicts.
