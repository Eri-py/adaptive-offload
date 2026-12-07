# Handoff — adaptive-offload

Snapshot as of **2026-12-06, evening**. The standing rules live in `CLAUDE.md`
(infrastructure and git workflow) and `.claude/coding-guidelines.md`. If the
latest session transcript disagrees with this file, the transcript wins; update
this file when that happens.

## Deadline

**A8 (final report 60 pts + presentation 40 pts, slides and recorded video)
is due 2026-12-08 at 2:30 PM.** All three need a manual upload to Canvas.

## Why the project changed direction this week

The professor took 7 points off A7:

- −2: no evaluation on a real phone
- −2: network costs modelled, not measured
- −1: cost/accuracy operating point read off the test split
- −1: bird classification instead of the object detection the title promises
- −1: the four-panel boundary figure was mentioned but not included

The response is to turn the app back to **object detection (YOLO)** and make
it a real product-style app. Each scan's records then become the
real-phone, real-network evaluation.

The user wants the best full design, not a staged-down one. Build effort is
not a reason to cut scope; only the user's own hands-on time is.

## Where the work stands

| Spec | State |
|---|---|
| 01–03 final demo (birds app, router) | Merged (#21, #23) |
| 04 UI refinement (birds) | Branch `feature/final-demo-04-ui-refinement`, never PR'd. **Superseded by 06**; leave it or delete it with the user's OK. |
| **05 detection paths** | **Merged as #24** (`4cb5ede`) |
| **06 detection app** | Spec and mockup committed on `feature/final-demo-06-detection-app` (this branch). **Next: `/generateImplementationPlan`.** |
| 07 live evaluation | Not specced. Analysis scripts plus report figures. |

PR #22 ("Refresh the handoff notes") is still open and is stale; this file
replaces it. Close it with the user's OK.

## Spec 05 — what exists now

- **Server.** `POST /detect` runs YOLOv8x on the GPU. It applies a square 640
  letterbox and the same NMS as training, returns boxes in the photo's own
  pixels, and logs each request to `detect_requests`.
- **Phone model.** `app/assets/models/yolov8n.tflite`, float32, with parity
  checked against PyTorch: 50 images, 0 unmatched, drift 2.85e-06.
- **Shared config.** `app/assets/models/detection.json` holds the input size,
  thresholds, the 80 class names and the GFLOPs (8.855 for v8n, 258.537 for
  v8x). It also holds the **frozen cascade threshold, 0.8646** (rule: answer
  locally when the mean detection confidence is ≥ the threshold), chosen on
  validation only.
- **Samples.** `app/assets/coco-samples/` has 24 test-half COCO photos plus
  `samples.json` with their ground truth.
- **Results.** `findings/detection-cascade.md`. On 2,476 test images the
  cascade avoids **11.6%** of server calls (286 photos) and gives up **0.89
  points** of accuracy (95% CI 0.63–1.19) against always-server. The validation
  AUC is 0.6585, against 0.84–0.85 for birds. That small saving is the honest
  result; the user chose to keep the frozen threshold rather than re-tune after
  seeing the test numbers.
- **Database.** Migration 0007 is applied (`detection_predictions`,
  `detect_requests`).
- **Code.** `training/coco/cascade/` holds the split, pipeline, export,
  predictions, tune, evaluate and samples steps, each run as
  `python -m coco.cascade.<step>`.

## Spec 06 — the next thing to build

Read `features/final-demo/06-detection-app/spec.md` and the approved mockup
`ui-mocks/final-demo-detection-app.html`. In short:

- **Replace the app.** Every research screen goes. The app becomes a live
  camera viewfinder with a shutter; boxes are drawn on the frozen frame, with a
  chip showing where the answer came from (green: phone, blue: server, orange:
  phone because the server was over budget, had no estimate, or failed).
- **The cascade.** YOLOv8n runs on the phone first. If the score is ≥ the
  threshold, that answer is final. Otherwise the scan escalates only if the
  predicted round trip fits **the budget left after the phone ran**.
- **"How did it get this?"** A sheet with the decision sentence, the stages
  with their times, what was saved, and what it cost. Each figure is labelled
  live estimate, measured, sample, or test set. A session summary sits behind
  the capsule on the viewfinder.
- **Records.** Each scan is recorded to a **new table**, which needs migration
  0008 (the user applies it).
- **Native decode.** No `jpeg-js` on the phone path: it would dominate the
  local time at 640 px. Use a native decoder. With the camera, that adds new
  native modules, so **the user needs a new dev build plus a `preview`
  build**.
- **Shared image.** Both paths use the same image, scaled so its long side is
  640 px. Bundled samples are sent byte for byte.
- **Photo orientation.** The capture path must send upright pixels. This is
  review finding N4 from spec 05, deferred to here.
- **A small spec 05 change.** The explainer's test-set figure must be written
  into `detection.json` by spec 05's evaluate step, never typed into app code.
- **Tests.** The app has no JS test runner yet. The spec requires automated
  tests for the cascade rule and the on-device postprocessing, so the plan
  must add one.

## After spec 06: what the user does

1. Make the builds: `npx eas-cli build --platform ios --profile preview`, plus a
   dev build if testing in development.
2. Start Postgres and the server, and apply migration 0008.
3. Run one phone session across real network conditions: good Wi-Fi, far
   Wi-Fi, a cellular hotspot, and iOS Network Link Conditioner presets
   (Developer settings). Mostly scan samples, with the "also run the other
   path" switch on for part of the session.

Then spec 07 (analysis) produces the figures:

- measured vs. modelled network cost
- the cascade's savings and costs on real hardware
- the birds four-panel boundary figure plus a 36-scenario grid (the A7 −1)

The A8 report must also explain the switch from birds back to detection: the
decision rule is task-agnostic, detection was tried first, and the
birds-vs-detection AUC contrast shows *when* a cascade pays off.

## Conventions worth knowing

- **Infrastructure is the user's.** Never start or stop Postgres or the server,
  and never run migrations. The scoped exception is test fixtures creating
  disposable databases. Running analysis against an already-running DB is fine.
- **Git.** Feature branch plus PR, always. Merge only on the user's explicit
  say-so for that PR.
- **Workflow.** Non-trivial work goes through
  `generateFeatureSpec → generateImplementationPlan → executePlan → applyReview → submitForPullRequest`.
- **UI mocks** use the `apple-ui-mocks` skill, in full iOS system mode.
- **Venv.** The shared venv is at `.venv/`; ruff and mypy live in `.venv/bin`.
  `training/` has 9 pre-existing mypy errors, which are allowed.
- **Test counts at handoff:** database 3, server 64, training 359, all passing.
