# Learnings — 06 detection app

## Task 1
- `write_cascade_test` mutates only `cascade["test"]` on the raw dict; `write_cascade` rebuilds the block so a stale `test` drops on re-tune with no extra code.
- `evaluate.cascade_test(report)` is a small pure converter so the Report-to-CascadeTest mapping is testable without the DB `main()` path.

## Task 2: samples eligibility
- `eligible` is pure; the PIL header read (size + `getexif().get(274)`) lives in `_is_eligible_file`, called per test id in `main()` before `select_samples`. Selection still sees only ids and phone scores. `main()` not run (needs Postgres; task 4).

## Task 3 — Parity fixture generator
- LetterBox pads: with `center=True, auto=False`, `top/left = round(d/2 - 0.1)` and `bottom/right = round(d/2 + 0.1)` where `d = 640 - round(size*gain)`. `fixtures.letterbox_pads` mirrors this; a test checks it against the real letterboxed pixels (pad 114 vs content 7).
- `matched` is counted by calling `score_accuracy(pred, [gt]) == 1.0` per ground-truth box, so it cannot drift from the scorer. `build_entry` raises if `found/known != score_accuracy`, and if postprocess of the densified sparse columns differs from the full postprocess.
- `densify` takes a `torch.Size` (mypy rejects `tuple[int, ...]` for a 3-tuple).
- Fixture generator not run yet: task 4 runs `python -m coco.cascade.fixtures` after samples are regenerated.

## Task 4 — Data steps
- Ran evaluate, samples, fixtures in order against live Postgres. `detection.json` diff is only the added `cascade.test` block (threshold untouched); `accuracy_given_up` 0.008937 matches the findings 0.0089. 2,014 of 2,476 test images are eligible; 24 samples (12/12 around the threshold, confirmed from fixture `image_score`s), min short side 293, no short-side warnings.
- Fixtures file is about 1.9 MB (24 entries, one has zero phone detections). The fixtures step prints noisy TF/torch warnings; the useful line is the last "wrote 24 entries".
- Samples step deletes the previous 21+ jpgs it replaces, so git shows old sample files as deleted; expected.

## Task 5 — detection_scans model and migration 0008
- A regex over the model's `mapped_column(...)` lines to generate the migration misses multi-line columns (`recorded_at`); the guard test (column-name list comparison) is what catches that, so keep it comparing names, types, nullability and PK.
- Guard test for a single model needs no `parametrize`; copy of 0007's guard simplified accordingly. `test_models.py` round-trip also extended with a `DetectionScan` row.

## Task 6 — POST /detection-scans
- Straight mirror of `/scans`; test_wiring.py does not enumerate routes, so no change there. The shared `app` fixture stubs `get_detection_scan_recorder` to return "stub-detection-scan-id".
- Heredoc `python -` edits fail silently-ish if the venv is not active in the same command (`python: command not found`); activate `.venv` in the same Bash call.

## Task 7 — Server integration test
- Mirrors `test_integration_scans.py`: override `get_detection_scan_recorder` with `partial(record_detection_scan, engine=engine)`, then compare every payload field to the stored row. A shared `_SERVER_FIELDS` dict keeps the escalated and other-path payloads' `server_*` values identical.

## Task 8 — App test runner, config and cascade rule
- `npx expo install jest-expo jest @types/jest -- --save-dev` still put all three in `dependencies`; moved them to `devDependencies` by hand and re-synced the lockfile with `npm install --package-lock-only`. Installed: jest ~29.7.0, jest-expo ~57.0.6, @types/jest 29.5.14.
- TypeScript 6 defaults `types` to empty, so `@types/jest` globals (`it`, `expect`, `jest`) are not found until `"types": ["jest"]` is added to `app/tsconfig.json` (a file outside the task list, needed for `tsc --noEmit` to pass).
- Testing the load-time validation: `jest.resetModules()` + `jest.doMock` of the JSON, then `require` the module inside `expect(() => ...).toThrow`.

## Task 9: letterbox / postprocess
- ultralytics NMS compares only same-class pairs equivalently to the class*7680 box offset, so postprocess skips the offset. Math.round(-0.1) is -0, which fails toEqual against 0; normalise with + 0.
- App has no lint script; gate is npm test + tsc. Running prettier over tests/services/*.test.ts reformats other tasks' files; format only your own files (--single-quote --print-width 100).

## Task 10 — Session summary and scan record
- `ScanOutcome` carries `path`/`reason` already final (incl. `server_failed`); `phone_ms` is derived by `phoneMsOf(phone)` (decode+model+postprocess) rather than stored, so the record and the summary cannot disagree.
- "Server call avoided" = path is not `server` and reason is not `server_failed` (a failed escalation did ask the server). Compute saved, GFLOPs avoided, photos not uploaded and round-trips skipped all use that set; the compute median pools every measured server run (escalation and other-path).
- `other_path_recorded` is true only when a server run with role `other_path` exists; a failed other-path run sets `other_path_failure` with `server: null`.
- `missed` reports `{objects, known, samples}`; the footnote's total scan count is `scanCount`.

## Task 11 — Native phone path and sources
- Installed expo-camera ~57.0.6 and @shopify/react-native-skia 2.6.2 (`expo install` is slow, ~3 min). expo-camera's plugin supports `recordAudioAndroid: false`.
- Skia `image.readPixels(0, 0, {width, height, colorType: RGBA_8888, alphaType: Unpremul})` typechecks and returns `Uint8Array | Float32Array | null`; `decodeImage` rejects anything but Uint8Array.
- `cocoSamples` asserts at module load that every samples.json entry has a require'd module; it throws listing the missing files.
- Bridge for task 13: `ChosenPhoto` keeps `trueSpecies` (and `TrueSpecies`) next to the new `sample`; `samples.ts` and `pickFromLibrary` pass `sample: null`. Delete `trueSpecies` with the bird code. `pickFromCamera`, `classifyImage` and the expo-image-picker `cameraPermission` string also remain until task 13.
- App has no `lint` script; the gate is `npx tsc --noEmit` and `npm test`.
- Native modules (Skia, tflite, ImageManipulator) are untested here; the device run is the check.

## Task 12 — Scan orchestration

- `detectImage` drops the server's `image_score`, so `ServerRun.score` is recomputed with `imageScore(detections)` (mean confidence, same definition as the phone). If the server's score ever diverges, expose it from `DetectOutcome` instead.
- `runCascadeScan` returns `{ ok: true, outcome } | { ok: false, error }`. A phone run that throws has no answer and no phone fields for the record, so it is a scan failure and no record is posted.
- `threshold` is passed in `CascadeOptions` (the hook supplies it from `detectionConfig`) so the orchestrator imports no JSON/native modules and tests pick their own threshold.
- Budget timing uses `deps.now()` for the wall clock (phone start to answer); the decision itself uses the model-reported decode+model+postprocess. Fake clocks in tests must advance per call: only two `now()` reads happen per scan.
- The app has no `lint` script in package.json; the gate here was `npx tsc --noEmit` and `npm test`.

## Task 13 — The detection app UI, and removing the bird app

- `StyleSheet.absoluteFillObject` no longer exists in RN 0.86's types; spell out `position/top/left/right/bottom` (or use `StyleSheet.absoluteFill` as a style, not spread).
- Theme pattern: `useTheme()` returns a `Palette`; each themed component builds `createStyles(theme)` under `useMemo([theme])`. The camera chrome imports the static `cameraPalette` and never calls the hook, so it stays dark.
- Safe-area insets need `react-native-safe-area-context` (installed with `expo install`, native, so it needs a rebuild) plus a `SafeAreaProvider` in `App.tsx`; RN's own `SafeAreaView` is deprecated and warns.
- `phase` becomes `answered` at the answer but `outcome` (and so the route chip and the explainer) only exists once the whole scan, including any other-path run, completes. The result card shows "Finishing…" in the chip slot and disables "How did it get this?" until then. If the other-path wait ever feels long, expose `{path, reason, totalWaitMs}` from `onAnswer` in `useDetectionScan` and chip from that.
- The estimate is judged against the budget left after the phone ran, so the skipped-server row reads "148 > 69 ms" (estimate over remaining), not the mock's "148 > 100 ms" (estimate over the whole budget).
- Sample thumbnails come from `resolveSampleUri` for all 24 (`useSampleUris`), because `cocoSamples` keeps its `require` table private.
- `npx expo export --platform ios` bundles cleanly (2.2 MB Hermes bytecode); it proves the JS graph resolves but says nothing about native modules, which need the device run.
- Removing the bird app left `cascadeScan.test.ts` carrying `trueSpecies: null` in its photo fixture; it was dropped with the field.

## applyReview
- Hook logic that must be tested under jest-expo belongs in a pure `services/*.ts` file with injected deps (as `recordCompletedScan.ts` is), because the hook files import native modules (`localDetector`, `preparePhoto`).
- The app has no `lint` script, and eslint 9 can't read the repo's `.eslintrc`, so the implementer's `npm run lint` gate doesn't currently run for the app. The gate is `npx tsc --noEmit` plus `npm test`.
- `SessionSummarySheet` and `SettingsSheet` take `formatMs` from `explain.ts`; move it to a small `format.ts` if `explain.ts` ever gains heavy imports.
