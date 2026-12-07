# Detection Paths: YOLO on Both Ends, With a Threshold Frozen on Validation

## Overview

The final app becomes a real-time object detector that routes each scan as a
budget-aware cascade: YOLOv8n runs on the phone first, and only an unconfident
result is escalated to YOLOv8x on the server. This feature builds everything
the app (spec 06) needs underneath it: a server detection endpoint, a
phone-ready YOLOv8n, the confidence threshold that decides escalation, and a
bundled set of sample photos with known answers.

It also answers two of the professor's A7 deductions directly. The threshold is
chosen on a validation split and frozen before the test split is ever scored
(the A7 cost/accuracy figures were read off the test split). And the project
returns to object detection, the task its title and research objective name.

This is spec 05 of the final demo. Spec 06 builds the new app on top of it;
spec 07 turns the phone session into report material.

## Requirements

### The two models

- The phone model is YOLOv8n and the server model is YOLOv8x, using the
  pretrained weights already in `training/models/` that attempt 1 measured.
- Both run at the same input resolution (640) with the same preprocessing
  (aspect-preserving letterbox), the same confidence floor and the same overlap
  suppression settings, so a difference between the two paths' answers is a
  difference between the models, not between their pipelines.
- Those shared settings are defined once and used by the export, the server,
  the threshold tuning and (in spec 06) the phone. They are configuration, not
  values repeated in each place.

### The image-level confidence score

- Each detection result carries one image-level confidence score: the mean
  confidence of the result's detections, and 0 when there are none. This is
  attempt 1's cascade score (`coco.router.latency_policies.raw_score`), kept so
  that attempt 1's results remain comparable.
- A result with no detections therefore always counts as unconfident.
- The score is computed identically on the phone side and the server side.

### Phone model export

- A runnable export step turns YOLOv8n into a file the app can run on-device
  and places it, committed, where the app bundles its assets (an untracked file
  would be silently missing from the cloud build, as spec 01 recorded).
- The export keeps full float32 weights. No quantization.
- The export also produces the class-name list the app displays, in the
  model's own class order, derived from the model rather than written by hand.
- Before an export is accepted it is verified against the PyTorch model on
  real COCO photos: the same objects found (same class, closely overlapping
  boxes) and bounded drift in reported confidence. The drift is reported as a
  figure, and a verification failure is a failure, never a silently written
  artifact.
- Re-running the export on unchanged weights produces a functionally identical
  artifact.

### Server detect endpoint

- The server exposes a detect endpoint accepting a single JPEG image of any
  size.
- The response reports each detection's class name, class index, confidence
  and box, with boxes in the submitted image's own pixel coordinates so a
  client can draw them without knowing the model's input size. It also reports
  the image-level confidence score, the model's name, the model's compute cost
  per image in GFLOPs at the shared input size, and the measured model compute
  time in milliseconds.
- The compute time measures the forward pass only, synchronized with the GPU,
  for the same reason spec 01 gives: the cost model treats server compute as a
  separate term from transfer and round trip.
- The model is loaded once at startup, never per request. The server keeps
  requiring a CUDA GPU and keeps refusing to start without one.
- A body that is not a decodable image is rejected with a clear client error.
- Each detect request is logged best-effort, like classify requests: payload
  size, image-level score, detection count, compute time and total server
  time, with a request id returned to the client so a scan record can be joined
  to the server's own view of the same request. Logging never breaks a
  response.
- The existing classify and health endpoints keep working unchanged.

### Splitting COCO

- COCO val2017 is split by image into a validation half and a test half. The
  split is deterministic (fixed seed, recorded) and no image appears in both.
- Images with no ground-truth objects are excluded from both halves. A scan of
  nothing is not the use case, and the accuracy metric scores such images as
  perfect regardless of what either model does.

### Scoring

- A result's accuracy on an image is attempt 1's metric
  (`coco.datagen.simulate.inference.score_accuracy`): the fraction of
  ground-truth objects matched by a same-class detection with IoU of at least
  0.5. It is kept so attempt 1's figures stay comparable. Its known blind spot,
  that it does not penalise false positives, is stated wherever its figures are
  reported.

### Per-image records

- Both models' results on every image of both halves are recorded per image:
  detections, image-level confidence score, accuracy and compute time.
- The phone model's records come from the exported artifact, not from the
  PyTorch model, because export can shift confidences and the threshold keys on
  confidence (`findings/birds.md`, cascade caveat 1).
- The records persist so that tuning and evaluation can be re-run without
  re-running inference.

### Tuning the threshold, on validation only

- The threshold is chosen using validation records alone. No test record can
  influence it.
- The objective is server cost: the chosen threshold is the one that escalates
  the fewest validation images while keeping the cascade's validation accuracy
  within 1.0 point (0.01 absolute) of always-server's validation accuracy.
  Ties go to the higher threshold.
- A threshold meeting the objective always exists, since escalating every
  image reproduces always-server exactly.
- The chosen threshold is frozen into the app's configuration as a committed
  value, together with the split seed and the date it was chosen. Changing it
  later means re-running this step, not editing the value.
- The tuning step also reports how well the score separates images where the
  phone was as accurate as the server from those where it was not (ROC AUC on
  validation), since attempt 1 measured this at about 0.71 and the cascade's
  savings depend on it.

### Scoring the frozen threshold on test

- A separate step applies the frozen threshold to the test records once and
  reports, for always-local, always-server and the cascade:
  - mean accuracy, with 95% bootstrap intervals over test images;
  - the share of images escalated, and the server calls avoided;
  - the cascade's accuracy given up relative to always-server, with its
    interval.
- This step reads the frozen value and has no way to choose a different one.
- It records one MLflow run and writes its results to a new findings file,
  `findings/detection-cascade.md`, that states the validation/test separation,
  the scoring metric's blind spot, and the AUC.
- Two runs over unchanged records produce identical reports.

### Bundled sample photos

- A set of 24 test-half photos is bundled into the app, with their
  ground-truth objects, so that a scan of a sample can be scored in the app.
- They are drawn from the test half only, never validation.
- The selection is deterministic and is stratified on the phone model's
  image-level score so that roughly half fall on each side of the frozen
  threshold. It never looks at either model's accuracy, so the demo set is
  not chosen to flatter the cascade.
- Each photo is bundled as the original COCO JPEG, unmodified.

## Out of Scope

- Any app screen, the cascade routing logic on the phone, the explainer, and
  the session summary (spec 06).
- Running YOLOv8n on the phone. This spec produces the artifact and verifies
  it on desktop; spec 06 runs it on the device.
- Analysing the phone session's scan records, and the remaining birds figures
  (spec 07).
- Quantizing either model, fine-tuning either model, or any model other than
  YOLOv8n and YOLOv8x.
- A learned confidence score. Attempt 1 found a learned score tied the raw one
  at most budgets, and the routing rule stays deterministic.
- Removing the classify endpoint or the birds assets. Spec 06 stops using
  them; deleting them is separate cleanup.
- Video or continuous detection. Detection stays one request per scan.

## Acceptance Criteria

- Given the YOLOv8n weights, when the export runs, then a float32 model file
  and a class-name list in model order are written to the app's assets and the
  verification report shows matching detections and a stated confidence drift
  on real COCO photos.
- Given a verification mismatch, when the export runs, then it fails with an
  error and does not leave a new artifact in place.
- Given the export is run twice on unchanged weights, then the two artifacts
  produce identical outputs on the same input.
- Given a JPEG of any size posted to the detect endpoint, then the response
  lists detections with class name, index, confidence and boxes in that
  image's pixel coordinates, plus the image-level score, model name, GFLOPs
  and forward-pass compute time.
- Given an image where YOLOv8x finds nothing, then the response has an empty
  detection list and an image-level score of 0.
- Given a non-image body, then the detect endpoint returns a client error and
  the server keeps running.
- Given the database is unreachable, then a detect request still succeeds and
  the logging failure is only a warning.
- Given a detect request is logged, then the response's request id identifies
  that log row.
- Given the classify and health endpoints, then their existing tests still
  pass unchanged.
- Given the split step, then validation and test share no image, contain no
  image without ground truth, and are identical across runs.
- Given the per-image records, then the phone model's records were produced by
  the exported artifact.
- Given the tuning step, then it reads only validation records (a test can show
  that changing every test record leaves the chosen threshold unchanged), and
  the chosen threshold is the fewest-escalation threshold within 0.01 of
  always-server's validation accuracy.
- Given the tuning step has run, then the threshold, split seed and date are in
  a committed app configuration value, and the validation AUC is reported.
- Given the test step, then it reports the three policies' accuracy with
  bootstrap intervals, the escalation share and server calls avoided, and the
  accuracy given up, using the frozen threshold, and records one MLflow run.
- Given the test step is run twice over unchanged records, then the reports
  are identical.
- Given `findings/detection-cascade.md`, then it states the validation/test
  separation, the metric's false-positive blind spot, and the AUC, and every
  figure in it came from the test step's output.
- Given the bundled samples, then there are 24, all from the test half, each
  with its ground-truth objects; roughly half score above the frozen threshold;
  and the selection uses no accuracy value.
