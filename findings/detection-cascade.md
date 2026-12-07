# Detection cascade: threshold and test report

The phone runs YOLOv8n and the server runs YOLOv8x. The cascade answers on the
phone when the phone's `image_score` (mean detection confidence, as in attempt
1) is at or above a threshold, and escalates to the server otherwise. Every
figure below is copied from the output of the four commands under
**Regenerating this section**, except the GFLOPs figures and the export parity
figures, which come from the export step (`python -m coco.cascade.export`).

## Setup

- Data: COCO val2017, split by image id into a validation half (2,476 images)
  and a test half (2,476 images), seed 42. The two halves share no images.
- Separation: the threshold is chosen on validation alone (`tune`), written to
  `app/assets/models/detection.json`, and only then scored on test
  (`evaluate`), which reads the frozen value and has no way to take another.
- Chosen threshold: 0.8646348714828491, `chosen_on` 2026-12-06, split seed 42,
  tolerance 0.01. The rule is the fewest escalations whose validation accuracy
  stays within 0.01 of always-server.
- Preprocessing: both paths use a square 640 letterbox. Attempt 1 used
  ultralytics' rectangular predict letterbox, so per-image figures here are not
  byte-comparable with attempt 1.
- Cost: YOLOv8n 8.855 GFLOPs, YOLOv8x 258.537 GFLOPs (from `detection.json`,
  written by `python -m coco.cascade.export`).

## Validation (threshold chosen here)

| quantity | value |
|---|---|
| images | 2476 |
| escalation share | 0.8914 |
| accuracy always-local | 0.6274 |
| accuracy always-server | 0.7860 |
| accuracy cascade | 0.7761 |
| ROC AUC (score vs phone >= server) | 0.6585 |

An AUC of 0.6585 means the phone's confidence is only a weak signal for when
the phone is as good as the server. For comparison, attempt 1's standalone
quick check (`findings/coco-router.md`) put its confidence-feature AUC at
about 0.71, and the birds cascade's confidence AUC was 0.844 to 0.854
(`findings/birds.md`). This run's lower figure could come from the pipeline
differences from attempt 1 (square letterbox, TFLite phone records, images
with no ground truth excluded) or from the task itself; this report does not
test which. A weak score and the 0.16 gap between always-local and
always-server both push the cascade toward escalating most images to stay
within tolerance.

## Test (frozen threshold, one run)

| policy | accuracy | 95% CI | server calls |
|---|---|---|---|
| always-local | 0.6331 | [0.6210, 0.6450] | 0 (0.0%) |
| always-server | 0.7804 | [0.7709, 0.7900] | 2476 (100.0%) |
| cascade | 0.7715 | [0.7615, 0.7811] | 2190 (88.4%) |

- Server calls avoided: 286 of 2476 (11.6%).
- Accuracy given up vs. always-server: 0.0089 (95% CI [0.0063, 0.0119]).
- The test loss of 0.0089 is inside the 0.01 tolerance the threshold was tuned
  for, so the validation choice held up. The interval's upper end (0.0119) is
  above 0.01, so the test result is within tolerance on its point estimate
  only, not with confidence.
- The saving is modest: about one image in nine stays on the phone. The gain
  is real but small. It is limited by the phone/server accuracy gap (0.16 on
  validation, against a 0.01 tolerance) and the score's ranking quality (AUC
  0.6585) together; this report does not separate the two.

## Caveats

- **Scoring blind spot.** Accuracy is the fraction of ground-truth boxes
  matched by a same-class prediction at IoU >= 0.5, and 1.0 for an image with
  no ground truth. It is recall-only: extra false-positive boxes are never
  penalized, so a model that over-detects is not charged for it. Both models
  are scored the same way, but the absolute accuracies overstate precision-aware
  quality.
- **Phone records are desktop float32.** The phone model's records come from
  the exported float32 TFLite run on desktop (CPU), not from a phone. On-device
  decoding drift (see `findings/birds.md`) is therefore not yet included.
- **Export parity.** The TFLite export was checked against the PyTorch model on
  50 images: 400 detections at confidence >= 0.3, 0 unmatched at IoU >= 0.9,
  worst `image_score` drift 2.85e-06. (Reported by the export step, not by the
  four commands below.)
- Latency is not part of this report; only accuracy and server-call share.

## App figures and samples

- **Where the app's test figure comes from.** `evaluate` writes the test
  block (`accuracy_given_up`, its 95% CI, `calls_avoided_share`, `n_images`)
  into `cascade.test` in `app/assets/models/detection.json`, and the app
  shows that stored figure. It is not recomputed on the phone. The threshold
  in that file is unchanged by `evaluate`.
- **Bundled samples.** `samples` picks 24 test photos, 12 scoring at or above
  the threshold and 12 below, using only image ids and the phone's
  `image_score`. A photo is eligible only if its long side is 640 px and it
  has no EXIF rotation, so the phone's 640 letterbox only pads and never
  rescales or rotates. 2,014 of the 2,476 test images qualify.

## Regenerating this section

Requires migration `0007` applied (the user runs migrations). From
`training/`:

```
python -m coco.cascade.predictions   # record per-image predictions for both models
python -m coco.cascade.tune          # choose the threshold on validation, write detection.json
python -m coco.cascade.evaluate      # score the frozen threshold on test
python -m coco.cascade.samples       # bundle 24 test photos (12 at/above, 12 below threshold)
```

Two consecutive `evaluate` runs produced byte-identical output.
