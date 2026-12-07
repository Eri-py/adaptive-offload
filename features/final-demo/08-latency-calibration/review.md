# Review — Latency Calibration

## Verdict

The implementation covers almost all of the spec. The server hands out test-split images with clear 404 and 503 errors. The app runs the download → wait → scan loop, records the estimate inputs and the estimator on every scan, predicts with the fitted model or the reworked fallback, and keeps the screen awake. The fit command does the 80/20 time split and writes the asset, the findings file and the figure. The live evaluation leaves calibration rows out of every result and reports them in their own section. One acceptance criterion is only partly met: on success, the fit command prints nothing. The spec says it must print the error numbers and scan counts. That is the only blocker, and the fix is a few lines. The suggestions cover counting accuracy and keeping calibration scans out of the research output: a scan whose record POST was dropped is still counted as "recorded", calibration outcomes go into the in-app session summary, the fit's reported test error skips the clamp the app applies, and a rejected run promise leaves the run screen stuck. Targeted Jest (36), `tsc`, the training tests (29) and the server calibration tests (10) pass locally. I did not re-run the DB-backed integration tests (they need the user's Postgres).

## Acceptance Criteria

1. **Test image N with id and ground truth, test split only:** MET. `training/coco/cascade/calibration_manifest.py:31-41` builds the manifest from `split_images(...)` test ids only. `server/api/controller/calibration.py:28-33` serves the entry plus `index`/`count`. The test-only property is covered by `training/tests/coco/cascade/test_calibration_manifest.py`.
2. **Same index returns the same image:** MET. The fixed manifest order comes from `calibration_manifest.py:31`. Covered by `server/tests/controller/test_calibration.py:44-50`.
3. **Past the end or no COCO images gives a clear error, and the server keeps running:** MET. 404 with the count at `controller/calibration.py:19-25`. 503 naming the path and the command at `services/calibration/manifest.py:20-37` and `dependencies/providers.py:71-76`. Tested at `test_calibration.py:53-76`.
4. **Pick 300 and start: the run screen replaces the camera with progress, a countdown and last predicted vs measured:** MET. Settings segmented control and start row at `app/components/SettingsSheet.tsx:208-227`. Early return at `app/screens/DetectScreen.tsx:140-148`. Hero, step row with countdown and Last scan group at `app/components/CalibrationScreen.tsx:122-180`.
5. **Download before the 0–20 s wait, scan after it:** MET. `app/services/calibrationRun.ts:97-115`. Tested at `app/tests/services/calibrationRun.test.ts:48-79`.
6. **Calibration record is marked, carries the id and ground-truth count, has no budget, and has a measured round trip unless the server failed:** MET. `source: 'calibration'` and the sample come from `app/services/calibrationClient.ts:39-46`. `budgetMs: null, recordOtherPath: true` is set at `app/hooks/useCalibrationRun.ts:12`. The other path always runs the server (`app/services/cascadeScan.ts:164-168`).
7. **Stop mid-run ends it as stopped by user, with finished scans recorded:** MET. `calibrationRun.ts:96,107-108,148-158` and `CalibrationScreen.tsx:183-195`. (Caveat in S1: "recorded" counts scans whose POST was dropped.)
8. **Three failures in a row stop the run and show the reason:** MET. `calibrationRun.ts:101-104,117-133`. The reason is shown at `CalibrationScreen.tsx:188-193`.
9. **The screen does not sleep:** MET (needs a device check). `useCalibrationRun.ts:68,84`.
10. **Settings unchanged after a run:** MET. The loop only passes explicit options (`useCalibrationRun.ts:12,73`). It never calls the setters.
11. **Every record has the ping, the idle time and the estimator:** MET. `app/services/cascadeScan.ts:184-190`, `app/services/detectionScanRecord.ts:141-147`, `server/api/contracts/detection_scans.py:35-38`, `database/common/models.py:340-346`, migration `0009`.
12. **≥ 30 scans: fit on the earliest 80%, test on the latest 20%, and print the model and baseline error stats with counts:** PARTIAL. The split and the stats are right (`training/analysis/latency/fit.py:88-114`), but `main()` (`fit.py:146-158`) prints nothing on success. The numbers only reach `findings/latency-model.md`. See B1.
13. **The model file and findings with a figure exist, and a rerun writes the same coefficients:** MET. `fit.py:131-141`. `fitted_at` comes from the last fit row (`fit.py:107`). Covered by the rerun test in `training/tests/analysis/latency/test_fit.py`.
14. **< 30 scans writes nothing and says how many:** MET. `fit.py:86-87,134,152-154`.
15. **A valid model file means the prediction equals the model output and Settings says "fitted model":** MET. `app/services/networkEstimate.ts:110-118`, `app/services/roundTripModel.ts:58-65`, `SettingsSheet.tsx:43-50`.
16. **A missing or invalid model means "ping + 127 ms" and Settings says fallback:** MET. `roundTripModel.ts:25-55` and `app/hooks/useNetworkMonitor.ts:24-31`. Settings shows "Fallback · ping + 127 ms" but not the reason (N8).
17. **Probes do not push a recent real round trip out:** MET. Separate histories plus `OFFLOAD_FRESH_MS` at `networkEstimate.ts:57-79`. Tested in `app/tests/services/networkEstimate.test.ts`.
18. **Live evaluation excludes calibration scans and reports them separately:** MET. `training/analysis/live/evaluate.py:42-53`, `metrics.py:91-94,404-452`, `report.py:291-324`.

## Scope

The diff matches the plan's Files Changed table, with these small, justified deviations:

- `database/tests/common/test_detection_scan_migration.py` was edited to exclude the 0009 columns. It is outside the plan but needed (see learnings).
- `app/tests/services/explain.test.ts` and `sessionSummary.test.ts` fixture updates were made for the new outcome fields.
- `server/api/services/detection_scans/record.py` and `app/services/explain.ts`/`sessionSummary.ts` are listed in the plan but needed no change. That is fine.
- `ui-mocks/final-demo-calibration.html` is the spec's referenced mock.

There are no out-of-scope features. The routing rule (`decideCascade`) and the threshold are untouched.

## Blockers

#### B1 — The fit command prints nothing on success

- **File:** `training/analysis/latency/fit.py:146-158`
- **Issue:** The spec acceptance criterion says the fit command "prints the model's and the baseline's median and 90th-percentile absolute error and mean signed error, with scan counts". `main()` prints only the < 30 refusal. A successful run is silent, and the numbers only appear in `findings/latency-model.md`.
- **Fix:** After `run(...)`, print the fit/test scan counts and the model and baseline `median_abs_ms`/`p90_abs_ms`/`mean_signed_ms`, plus the written paths. Reusing the error-table rows from `report.py` is simplest. Add a test that captures stdout.
- **Decision:** Accepted — addressed in "Address B1 and S3: print fit results; clamp test predictions at the ping"

## Suggestions

#### S1 — A dropped scan record still counts as "recorded"

- **File:** `app/hooks/useDetectionScan.ts:149-155`, `app/services/calibrationRun.ts:117-124`
- **Issue:** `startScan` returns `{ok: true, outcome}` whatever `recordCompletedScan` returned. If the `/detection-scans` POST is dropped (`status: 'dropped'`), the run still increments `recorded` and resets the failure streak. The screen then overstates how many calibration rows reach the DB, and a broken record endpoint never trips the three-failure stop.
- **Fix:** Include the `RecordStatus` in `ScanResult`, for example `{ok: true, outcome, record}`. In `runCalibration`, count a dropped record as failed, with the drop reason.
- **Decision:** Accepted — addressed in "Address S1, S2, S4 and N1–N8: calibration run review fixes"

#### S2 — Calibration outcomes go into the in-app session summary

- **File:** `app/hooks/useCalibrationRun.ts:73`, `app/screens/DetectScreen.tsx:58`
- **Issue:** Calibration scans go through `startScan` → `recordCompletedScan` → `onOutcome` → `session.add`. A 300-image run adds 300 scans (all with the other path, no budget) to the session summary shown during the evaluation and demo. That conflicts with the spec's "never mistaken for an evaluation scan".
- **Fix:** Skip `onOutcome` when `outcome.photoSource === 'calibration'`, either in `useDetectionScan` or by wrapping `session.add` in `DetectScreen`.
- **Decision:** Accepted — addressed in "Address S1, S2, S4 and N1–N8: calibration run review fixes"

#### S3 — The fit's test error ignores the clamp the app applies

- **File:** `training/analysis/latency/fit.py:93`, compared with `app/services/roundTripModel.ts:64`
- **Issue:** The app clamps the model's prediction to at least `ping_ms`. The fit scores the unclamped `test.features @ coefficients`. The median, p90 and signed errors written to the asset and the findings can therefore differ from what the phone actually predicts, which is the number the A8 report cites.
- **Fix:** Score `np.maximum(test.features @ coefficients, test.ping)` so the reported error describes the shipped estimator. Say so in one line of the findings text.
- **Decision:** Accepted — addressed in "Address B1 and S3: print fit results; clamp test predictions at the ping"

#### S4 — A rejected run promise leaves the run screen stuck, and the keep-awake failure is silent

- **File:** `app/hooks/useCalibrationRun.ts:68-85`
- **Issue:** `runCalibration(...).then(...).finally(...)` has no `.catch`. If a dependency throws, for example `startScan` throwing before its own try/catch, the screen stays in the running state with only a Stop button that does nothing, and the rejection is unhandled. `activateKeepAwakeAsync(...).catch(() => undefined)` also swallows the error silently. The coding guidelines require async failures to be surfaced to the UI.
- **Fix:** Add a `.catch((error) => setRun({ state: lastState, end: 'stopped_failures', lastFailure: String(error) }))`. Keep the latest state in a ref from `onProgress`. Log or surface the keep-awake failure instead of discarding it.
- **Decision:** Accepted — addressed in "Address S1, S2, S4 and N1–N8: calibration run review fixes"

## Nitpicks

#### N1 — Duplicated model condition in `estimateOffloadLatency`

- **File:** `app/services/networkEstimate.ts:110-118,136`
- **Issue:** `usesModel` is computed, then `inputs.model !== null && pingMs !== null` is repeated in the ternary. `usesModel && inputs.model !== null` is also used again for `estimatorModelId`.
- **Fix:** Compute `const model = pingMs !== null ? inputs.model : null` once, then branch on `model !== null`.
- **Decision:** Accepted — addressed in "Address S1, S2, S4 and N1–N8: calibration run review fixes"

#### N2 — Redundant optional chaining and a trivial wrapper in the run loop

- **File:** `app/services/calibrationRun.ts:51-53,125,130`
- **Issue:** `outcome.server?.roundTripMs ?? null` and `outcome.server?.found` come after a branch that already established `server != null`. `describe(failure)` only returns `failure.message`.
- **Fix:** Bind `const server = scanned.outcome.server` after the null check and use it directly. Inline `failure.message`.
- **Decision:** Accepted — addressed in "Address S1, S2, S4 and N1–N8: calibration run review fixes"

#### N3 — The abort signal in the countdown is never fired

- **File:** `app/services/calibrationRun.ts:145-155`, `app/hooks/useCalibrationRun.ts:38-46`
- **Issue:** `countdown` creates an `AbortController` but never calls `abort()`. Stop relies on the 250 ms tick, so the `signal` parameter and the abort listener in `waitOrAbort` are dead code, and the listener is never removed.
- **Fix:** Either drop the signal from the `wait` dependency, or abort it when `isStopped()` flips. Pass `{ once: true }` to the listener.
- **Decision:** Accepted — addressed in "Address S1, S2, S4 and N1–N8: calibration run review fixes"

#### N4 — Upload KB uses 1024 on screen but 1000 in the model

- **File:** `app/components/CalibrationScreen.tsx:29-31`
- **Issue:** `formatKb` divides by 1024, while the model, the fit and Settings' "200 KB" (`REFERENCE_UPLOAD_BYTES = 200_000`) use 1000.
- **Fix:** Divide by 1000 so the screen's KB is the model's KB.
- **Decision:** Accepted — addressed in "Address S1, S2, S4 and N1–N8: calibration run review fixes"

#### N5 — The "Last scan" header has no image id, unlike the mock

- **File:** `app/components/CalibrationScreen.tsx:157`
- **Issue:** The mock shows "Last scan · image 000000184791". `CalibrationState` does not carry the image id (noted in learnings).
- **Fix:** Add `imageId: number | null` to `CalibrationState`, set from `outcome.sampleImageId`, and render it in the header.
- **Decision:** Accepted — addressed in "Address S1, S2, S4 and N1–N8: calibration run review fixes"

#### N6 — A misleading comment in the run-loop test

- **File:** `app/tests/services/calibrationRun.test.ts:88`
- **Issue:** The comment describes "fail, no-server, fail, fail, fail", but the run stops after the first three. The test name says "does not stop on non-consecutive failures", while the first half asserts that it does stop.
- **Fix:** Reword the comment and split the two halves into separate `it` blocks with accurate names.
- **Decision:** Accepted — addressed in "Address S1, S2, S4 and N1–N8: calibration run review fixes"

#### N7 — Cached calibration JPEGs accumulate

- **File:** `app/services/calibrationClient.ts:36`
- **Issue:** Each index writes `calibration-<index>.jpg` to the cache and nothing deletes them. A 500-image run leaves about 500 files.
- **Fix:** Images are scanned one at a time, so reuse a single `calibration.jpg` (overwrite is already on), or delete the file after the scan.
- **Decision:** Accepted — addressed in "Address S1, S2, S4 and N1–N8: calibration run review fixes"

#### N8 — Settings does not say why it is using the fallback

- **File:** `app/components/SettingsSheet.tsx:43-50`
- **Issue:** `modelStatus.reason` ("No model fitted yet", or an invalid field) is computed but never shown. An invalid asset looks the same as "not fitted yet".
- **Fix:** When `modelStatus.status === 'fallback'`, append the reason to the Network footer.
- **Decision:** Accepted — addressed in "Address S1, S2, S4 and N1–N8: calibration run review fixes"

## Tests

- **Added and changed:**
  - migration 0009 unit tests
  - contract tests for the calibration source and the estimate inputs, plus a Postgres round-trip test
  - manifest-builder tests: test-only, order, eligibility, determinism
  - server route and service tests: JSON, bytes, 404, 503, failures not cached
  - fit tests: coefficient recovery, split boundary, refusal, rerun identity, asset schema
  - report tests
  - live-evaluation tests that calibration rows leave the report unchanged and appear only in the new section
  - Jest for `roundTripModel`, `networkEstimate` (probe/offload separation, freshness, estimator fields), `calibrationRun` (order, wait bounds, failure streak, stop mid-wait), and the record and cascade field plumbing
- **Gaps:**
  - The fit command's stdout (B1) is untested.
  - No test checks that a dropped record counts as failed (S1).
  - `useCalibrationRun`, `CalibrationScreen` and `calibrationClient` are untested. They wrap the native file system and keep-awake modules and need the on-device check the plan already calls for. The `now` prop on `CalibrationScreen` is "injected so … testable", but no test uses it.
- **Fragile spots:**
  - `calibrationRun.test.ts` builds `ScanOutcome` with `as unknown as ScanOutcome`, so new required outcome fields will not break it.
  - `test_detection_scan_migration.py` now carries a hand-maintained `_ADDED_LATER` set, which every future column migration must extend.

## Recommended Decisions

- **B1** — Accept — It is an explicit acceptance criterion, and printing the already-computed stats is a few lines.
- **S1** — Accept — The "recorded" count is a research number shown on screen. A silently dropped POST should not inflate it or hide a broken record endpoint.
- **S2** — Accept — 300 calibration scans in the session summary would distort the demo and evaluation view, against the spec's intent. It is a one-line guard.
- **S3** — Accept — The A8 report should quote the error of the estimator the phone actually runs. Clamping in scoring is a one-line change.
- **S4** — Accept — A stuck run screen with no way out is a real usability failure, and the guidelines require surfacing async errors.
- **N1** — Accept — A trivial readability cleanup in a core estimator.
- **N2** — Accept — A trivial cleanup.
- **N3** — Accept — It removes dead code that suggests a cancellation that does not happen.
- **N4** — Accept — Keeps one KB unit across the model, Settings and the run screen.
- **N5** — Accept — Matches the approved mock and is useful for spotting an odd image during a run.
- **N6** — Accept — The test name currently contradicts what the first half asserts.
- **N7** — Decline — Cache files are OS-managed and a few hundred small JPEGs are harmless for a prototype.
- **N8** — Accept — Telling "not fitted yet" apart from "asset invalid" is cheap and helps when checking the fitted build on the device.
