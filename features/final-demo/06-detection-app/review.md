# Review — The Detection App (spec 06)

## Verdict

The implementation does what the spec asks wherever that can be checked off-device. The cascade rule, the postprocess port (it matches all 24 reference fixtures), the scan orchestration, the explainer wording, the session summary, the record builder, the `/detection-scans` endpoint and migration 0008 are all in place and tested. On this branch, app Jest (139 tests) and `tsc`, server ruff, mypy and pytest (39), database ruff, mypy and pytest (4), and training ruff plus `pytest tests/coco/cascade` (73) all pass. The bird removal in 52c0cb4 is clean: no tracked code still imports `classification`, `scans`, `birds` or `cub200`; `test_app.py:42` asserts `/classify` and `/scans` are gone; and the ORM models and migrations 0004–0006 are untouched as intended.

There is one blocker. A scan the user dismisses with Done or ✕ while it shows "Finishing…" (other path on) is never recorded and never added to the session. That breaks "every completed scan is recorded" and quietly removes rows from the evaluation data. The on-device criteria (live viewfinder, dark mode, `preview` build scans on each path) cannot be judged until the app runs on the phone.

## Acceptance Criteria

1. **The app opens with a live viewfinder, the shutter captures one frame, and no research screens or bird code remain:** MET in code; the live viewfinder is unverified on a device. `CameraView` is at `app/screens/DetectScreen.tsx:124`. The shutter calls `takePictureAsync` once (`app/hooks/usePhotoCapture.ts:50`). The bird screens, components and assets are deleted, and a grep over `app/` for `jpeg-js|cub200|birds|classifyImage|species|trueSpecies` finds nothing.
2. **Camera permission is denied: the notice offers Settings, and samples and the library still scan:** MET. `app/components/CameraPermissionNotice.tsx` switches to "Open Settings" once `canAskAgain` is false. The library tile stays enabled while denied (`DetectScreen.tsx:162-167`).
3. **A bundled sample's escalated bytes equal the bundled file:** MET. `app/services/preparePhoto.ts:26-35` returns the file bytes untouched, and `offloadClient.ts:104-109` copies them unchanged into the request body.
4. **Camera and library photos reach both paths at a 640 long side:** MET. `preparePhoto.ts:37-49` resizes, then throws if the long side isn't 640. `letterbox.ts:32` rejects anything else.
5. **Postprocess matches the reference on the fixtures:** MET. `app/tests/services/postprocess.test.ts` (24 fixtures), plus the pad check in `letterbox.test.ts:9` and found/known in `sampleAccuracy.test.ts`.
6. **No pure-JS JPEG decoder on the phone path:** MET. Decoding is Skia (`app/services/decodeImage.ts:12-24`), and `jpeg-js` is gone from `package.json`.
7. **A score at or above the threshold: no server call, green chip:** MET. `cascadeRule.ts:26`, `cascadeScan.test.ts:121`, `explain.ts:84-86`.
8. **Below the threshold and the estimate fits what is left: escalates, blue chip:** MET. `cascadeRule.ts:30`, `cascadeScan.ts:143-150`.
9. **Over budget or no estimate: the phone answer is kept, orange chip with the reason:** MET. `cascadeRule.ts:28,31`, `explain.ts:90-95`.
10. **No budget: escalates:** MET. `cascadeRule.ts:27`; tested with and without an estimate (`cascadeRule.test.ts` `it.each`).
11. **A failed escalation: phone answer, orange "server failed" chip, and the record says it failed:** MET. `cascadeScan.ts:151-155`, `detectionScanRecord.ts:137-139`, `cascadeScan.test.ts:180`.
12. **The rule's tests cover every case and both boundaries:** MET. `app/tests/services/cascadeRule.test.ts` covers confident, fits, over budget, no estimate, no budget, score equal to the threshold, estimate equal to the remainder, and a negative remainder.
13. **The explainer shows the sentence, stages, saved and cost sections, and a source label on every figure:** MET against the approved mockup (`app/services/explain.ts`). Rows the mockup leaves untagged are untagged here too: GFLOPs, "Photo uploaded", stage times and "Phone ran first, then discarded". See N6.
14. **A sample with the other path on: the explainer shows both models' found-of-known counts:** MET. `explain.ts:279-285`, `explain.test.ts:186`.
15. **A camera photo: the accuracy row reads "No known answer":** MET. `explain.ts:274-277`.
16. **No server answer yet this session: server compute saved reads "not yet measured":** MET in the explainer (`explain.ts:302-307`). The summary sheet shows "—" for the same figure (`SessionSummarySheet.tsx:66`); see N5.
17. **The test-set figure equals what spec 05's evaluate step wrote and is not hard-coded:** MET. `training/coco/cascade/evaluate.py:160` writes it, `detectionConfig.ts:24-28` reads it, and `detectionConfig.test.ts:15` checks it against the JSON.
18. **The summary agrees with the individual scans, and Reset clears it:** PARTIAL. `sessionSummary.ts` is correct and tested, and Reset clears the outcomes (`useSession.ts:16`). But a scan dismissed during "Finishing…" never reaches the session (B1), so the summary can miss a scan the user saw.
19. **Every completed scan sends exactly one complete record, and an unreachable server doesn't stop the result or the next scan:** PARTIAL. The record carries every listed field (`detectionScanRecord.ts:116-158`, `test_integration_detection_scans.py`), and a failed post only shows a footnote (`ResultPanel.tsx:93-95`). The dismissed-while-finishing case sends no record at all (B1).
20. **Dark mode: sheets are dark, and the camera screen is dark in both modes:** MET in code, unverified on a device. `app.json` sets `userInterfaceStyle: "automatic"`, sheets use `useTheme`, and the camera chrome uses the static `cameraPalette`.
21. **A `preview` build completes a scan on each path:** NOT MET (not yet verified). The native paths have never run on a device; the check is listed in `app/README.md` under "On-device acceptance checks".

## Scope

The diff matches the plan's Files Changed table and the 14 tasks. Additions beyond the plan, all small, supporting, and recorded in `progress.md`:

- Task 13's supporting files: `SheetFrame`, `FrozenFrame`, `StageGlyph`, `resultSummary.ts`, `usePhotoCapture`, `useServerSettings`, `useSampleUris`, the `react-native-safe-area-context` dependency, and restyles of `ListRow`, `GroupedSection` and `SegmentedControl`.
- `app/tsconfig.json` (`types: ["jest"]`), needed for `tsc`.
- The bird removal in 52c0cb4, done on the user's instruction (not scope drift). It is clean:
  - `server/api/contracts/health.py` was split out of the deleted classification contract.
  - `ImageDecodeError` and `require_cuda` moved into the detection service.
  - `torchvision` was dropped from the server dependencies.
  - `training/pyproject.toml` no longer packages `birds*`.
  - `findings/birds.md` gained a removal note, and its figure moved to `findings/`.
  - `.claude/coding-guidelines.md` was updated.
  - The only remnant is a stale mypy override (N2).
  - Ignored `__pycache__` directories remain on disk under `training/birds/`, `training/tests/birds/`, `server/api/services/classification/` and `server/api/services/scans/`. They aren't tracked, but deleting them locally would avoid confusion.
- `.claude/agents/implementer.md` and `HANDOFF.md` changed in c80a660, which comes before the plan. That is workflow housekeeping, not feature code.

## Blockers

#### B1 — A scan dismissed while it is "Finishing…" is never recorded or counted

- **File:** `app/hooks/useDetectionScan.ts:143`
- **Issue:** With "Also run the other path" on, the answer shows while the other-path call is still in flight, and Done/✕ stay enabled (`ResultPanel.tsx:84-90`, `DetectScreen.tsx:183-190`). Pressing either calls `reset()`, which bumps `scanId`. The `if (scanId.current !== id) return;` after `runCascadeScan` then skips `onOutcome` and `postDetectionScan`. The scan the user saw is missing from the session summary, and no record reaches the server, silently. The longest calls are timeouts and failures (up to `REQUEST_TIMEOUT_MS` = 5 s), so this drops exactly the rows the other-path evaluation needs. The old `useScan` always posted its record.
- **Fix:** Keep the stale-scan guard only on UI state; `patch` already ignores stale ids. Always call `onOutcome(result.outcome)` and `postDetectionScan(...)` once `result.ok`, whether or not the scan is still current. Optionally disable Done until `outcome` exists, as "How did it get this?" already is.
- **Decision:** Accepted — addressed in "Address B1 and S2: record every completed scan, with a hook test"

## Suggestions

#### S1 — Derive the head shape instead of hard-coding 84 and 8400

- **File:** `app/services/localDetector.ts:8-9`
- **Issue:** `HEAD_ROWS = 84` and `HEAD_ANCHORS = 8400` repeat values that follow from `detection.json` (`4 + class_names.length`, and the stride grid at `input_size`). The spec asks for values from `detection.json` "not repeated in app code".
- **Fix:** Use `BOX_VALUES + classNames.length` for the row count and check `raw.length % rows === 0`. Alternatively, compute the anchors from `inputSize` with strides 8, 16 and 32.
- **Decision:** Accepted — addressed in "Address S1: derive the head shape from detection.json"

#### S2 — Add a hook-level test that a completed scan is always posted and added to the session

- **File:** `app/hooks/useDetectionScan.ts:102-165`
- **Issue:** The post-after-answer and stale-scan behaviour (B1) has no test. `runCascadeScan` is well covered, but the hook that decides whether a record is sent is not, and a record that silently isn't sent corrupts the evaluation.
- **Fix:** Move the "after the outcome" step (session add, then post) into a small pure async function with injected `post`/`onOutcome`. Test that both run once even when the scan has been superseded.
- **Decision:** Accepted — addressed in "Address B1 and S2: record every completed scan, with a hook test"

## Nitpicks

#### N1 — Stale comment about a centre crop

- **File:** `app/services/pickPhoto.ts:41`
- **Issue:** "the preparation step does its own centre crop" is wrong now. `preparePhoto` resizes to a 640 long side and never crops.
- **Fix:** Reword it, e.g. "One image, no editing: preparePhoto resizes it to a 640 long side."
- **Decision:** Accepted — addressed in "Address N1–N8: review nitpicks"

#### N2 — Leftover `torchvision.*` mypy override in the server config

- **File:** `server/pyproject.toml:53`
- **Issue:** `torchvision` was removed from the server's dependencies, but `module = ["torchvision.*", "ultralytics.*"]` still lists it.
- **Fix:** Drop `"torchvision.*"` from that override.
- **Decision:** Accepted — addressed in "Address N1–N8: review nitpicks"

#### N3 — `formatMs` is duplicated in three files

- **File:** `app/services/explain.ts:51`, `app/components/SessionSummarySheet.tsx:20`, `app/components/SettingsSheet.tsx:36`
- **Issue:** The same formatter is written three times, so the copy can drift.
- **Fix:** Export it from `explain.ts` (or a small `format.ts`) and import it in the two sheets.
- **Decision:** Accepted — addressed in "Address N1–N8: review nitpicks"

#### N4 — `PhotoSource` is declared twice

- **File:** `app/services/detectionScanRecord.ts:5` and `app/services/pickPhoto.ts:4`
- **Issue:** The two unions are identical but independent. If one changes, the record and the picker disagree with no type error.
- **Fix:** Keep one definition (in `pickPhoto.ts`) and import it in `detectionScanRecord.ts`.
- **Decision:** Accepted — addressed in "Address N1–N8: review nitpicks"

#### N5 — The summary's "server GPU saved" shows "—" instead of "Not yet measured"

- **File:** `app/components/SessionSummarySheet.tsx:66`
- **Issue:** The explainer says "Not yet measured" for the same null median, but the summary shows a bare dash.
- **Fix:** Show "Not yet measured" (or "—" with a footnote) so the two sheets match.
- **Decision:** Accepted — addressed in "Address N1–N8: review nitpicks"

#### N6 — Measured costs carry no source tag

- **File:** `app/services/explain.ts:334,350`
- **Issue:** "Phone ran first, then discarded" and "Waited on the failed call" are measured figures with `source: null`. The mockup leaves them untagged too, but the spec says every figure names its source.
- **Fix:** Pass `'measured'` as the source for those two rows.
- **Decision:** Accepted — addressed in "Address N1–N8: review nitpicks"

#### N7 — Awkward over-budget sentence when nothing is left

- **File:** `app/services/explain.ts:200`
- **Issue:** When the phone has used the whole budget, the sentence reads "could not fit: the phone used up the 0 ms left of your 200 ms budget."
- **Fix:** For `left <= 0`, word it as "…could not fit: the phone used all of your 200 ms budget."
- **Decision:** Accepted — addressed in "Address N1–N8: review nitpicks"

#### N8 — The orange split is labelled "Kept, too slow" but also counts failures and missing estimates

- **File:** `app/components/SessionSummarySheet.tsx:45`
- **Issue:** `split.kept` includes `no_estimate` and `server_failed` scans, not only over-budget ones.
- **Fix:** Label it "Kept on phone", or keep the mockup's copy and add a footnote saying what it includes.
- **Decision:** Accepted — addressed in "Address N1–N8: review nitpicks"

## Tests

- **Added:**
  - Jest, with 10 suites and 139 tests:
    - the cascade rule (every case and both boundaries)
    - postprocess, letterbox and sample-accuracy parity on all 24 Python-generated fixtures
    - `cascadeScan` orchestration with fake dependencies, including `onAnswer` firing before the other-path call
    - the session summary, including medians and "not yet measured"
    - the record builder for each path
    - the explainer wording
    - the config loader
  - Server: controller validation, the writer against an ephemeral database, and a three-payload integration test.
  - Database: the 0008 migration guard and a model round trip.
  - Training: the `cascade.test` round trip, sample eligibility, and fixture sparsify and entry building.
- **Gaps:**
  - The hook layer (`useDetectionScan`) is untested, and that is where B1 lives (S2).
  - `preparePhoto`, `decodeImage` and `localDetector` are native and untested by design. Skia vs PIL decode drift is not covered by any test; the fixtures start from raw head outputs. `findings/detection-cascade.md` already says so.
- **Fragility:** the parity fixture is about 1.9 MB and tied to the current samples, so it must be regenerated whenever `samples` re-draws. `cocoSamples.ts` fails loudly at load if `samples.json` and the require table drift apart, which is good.
- **Pending (device):** a live viewfinder, dark mode, and a `preview` build scanning on each path. Migration 0008 must be applied before `/detection-scans` can store anything against the real database.

## Recommended Decisions

- **B1** — Accept — It silently drops evaluation records and session counts, and the fix is a few lines in the hook.
- **S1** — Accept — Cheap, and it brings the code in line with the spec's "values from detection.json" rule.
- **S2** — Accept — Record delivery is research-critical, and a small extracted function makes it testable alongside the B1 fix.
- **N1** — Accept — A one-line comment fix.
- **N2** — Accept — A one-line cleanup that finishes the bird removal.
- **N3** — Accept — A trivial change that keeps the copy consistent across sheets.
- **N4** — Accept — A trivial change that prevents silent type drift between the record and the picker.
- **N5** — Accept — Matches the explainer's wording at no cost.
- **N6** — Accept — Brings two rows in line with the spec's "every figure labelled" rule.
- **N7** — Decline — Rare edge-case copy; not worth touching before the device run.
- **N8** — Decline — The label follows the approved mockup; revisit only if it confuses during the demo.
