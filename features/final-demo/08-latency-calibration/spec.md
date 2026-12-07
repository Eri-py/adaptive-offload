# Latency Calibration

## Overview

The phone's round-trip estimate is far too low. It is "recent ping + a fixed
127 ms", measured for the old birds model, and on YOLOv8x it predicted
200–290 ms for round trips that took 1.2–3.7 s. This feature makes the phone
measure hundreds of real round trips on its own, fits a small linear model of
the round trip from those measurements, and ships that frozen model in the
app as the estimate. The routing rule itself is unchanged: an unsure scan is
still sent only if the predicted round trip fits the remaining budget, and
the confidence threshold stays frozen.

## Requirements

### Test images from the server

- The server hands out COCO images from the held-out **test** split only.
  It never hands out a validation-split image, because the threshold was
  tuned on the validation split.
- The images come in a fixed, repeatable order, so two runs of the same
  length scan the same images.
- Each image comes with its COCO image id and its ground-truth objects, in
  the same form the bundled samples use, so phone and server answers can be
  scored.
- Asking for an image past the end of the test split, or when the COCO
  images are not on the server's machine, gets a clear error, not a crash.

### Calibration run in the app

- Settings gets a Calibration section where the user picks a run length of
  100, 300 or 500 images (default 300) and starts a run.
- A running run replaces the camera screen until it ends, and shows:
  - progress: images done out of the run length, and roughly how long is
    left
  - what it is doing now: downloading, waiting (with a countdown) or
    scanning
  - the last scan's predicted and measured round trip, its ping, upload
    size, idle time, and objects found by the phone and the server out of
    the known objects
  - how many scans were recorded and how many failed
- For each image, in this order:
  1. Download the next test image. The download is not timed as part of
     the scan.
  2. Wait a random time between 0 and 20 seconds.
  3. Scan it exactly as a normal scan is scanned, with no budget, and with
     the other path always run, so every image gets a measured server round
     trip.
  4. Record the scan.
- Waiting after the download, not before it, matters: the scan must start
  after a real idle gap, so the network's wake-up cost is measured.
- Every calibration record is marked as calibration, so it is never
  mistaken for an evaluation scan. It carries the test image's id and its
  ground-truth count, so its accuracy can be scored.
- The screen stays on while a run is going.
- The user can stop the run at any time with one tap. Every finished scan is
  already recorded.
- An image that fails to download, or a scan whose server call fails,
  counts as failed and the run moves on. Three failures in a row stop the
  run, with the reason shown.
- When a run ends (complete, stopped by the user, or stopped by failures),
  it shows the outcome, the counts, and its start and end times. Done
  returns to the camera.
- No scan of a calibration run changes the app's settings (budget, other
  path, server address).

### What every scan records

- Every scan record, calibration or not, also records the inputs the
  round-trip model uses, as they were when the decision was made:
  - the latest ping round trip
  - the upload size (already recorded)
  - the time since the phone's last request to the server
- Every scan record says which estimator produced its prediction: the
  fitted model (with an identifier of the frozen model) or the fallback.

### Fitting the round-trip model

- One command fits the model from the calibration scans already in the
  database. It only reads: it never starts, stops or migrates anything.
- The model predicts the measured server round trip from the latest ping
  round trip, the upload size and the time since the last request. It is
  linear in its coefficients and fitted by least squares.
- The scans are split by time: the earliest 80% fit the model and the
  latest 20% test it.
- On the test part, it reports the model's error next to the error of the
  current "ping + 127 ms" estimate on the same scans: the median and 90th
  percentile of the absolute error, and the mean signed error (whether it
  under- or over-predicts). The report states how many scans each number is
  computed from.
- It writes the frozen coefficients into the app as a file the next build
  ships. The file includes when the model was fitted, how many scans it was
  fitted on, and its test errors.
- It writes the same numbers into a findings file for the A8 report, with a
  predicted-vs-measured figure for the test part (model and baseline).
- With fewer than 30 usable calibration scans, it refuses to fit and says
  how many it found.
- Running it twice on the same data gives the same coefficients.

### The app's estimate

- When the app ships a valid fitted model, the predicted round trip for a
  scan is the model's prediction for that scan's upload size, the latest
  ping and the current time since the last request.
- When the file is missing or invalid, the app uses the current
  "ping + 127 ms" estimate and says so in Settings.
- Settings' Network section shows the estimate for the current conditions
  and says which estimator it is based on.
- Background pings no longer push real round trips out of the fallback
  estimate's recent history. Real round trips count only while they are
  recent.

### Evaluation analysis

- The live evaluation analysis (spec 07) excludes calibration scans from
  the path split, latency, budget, compute-saved and measured-vs-predicted
  results.
- Its accuracy-cost result also reports the calibration scans, separately
  from the bundled samples, as phone vs. server objects found on COCO test
  images on the real phone.

## UI Mockup

[`ui-mocks/final-demo-calibration.html`](../../../ui-mocks/final-demo-calibration.html):
Settings with the Calibration section, the running run, complete, stopped by
failures, and forced dark.

## Out of Scope

- Re-tuning the confidence threshold, or changing the routing rule. Only the
  round-trip prediction changes.
- Any model beyond linear least squares (no boosting, no neural network).
- Fitting the model on the phone, or updating it while the app runs. The
  model is fitted on the computer and frozen into a build.
- Running a calibration in the background, or with the app closed.
- Choosing the image order, the wait range, or the run length outside the
  three presets.
- Using validation-split images, camera photos or library photos for
  calibration.
- Changing the evaluation session's procedure (spec 07).

## Acceptance Criteria

- Given the server is running with the COCO images present, when the app
  asks for test image N, then it gets that image, its COCO id and its
  ground truth, and the id is in the test split and never in the validation
  split.
- Given two requests for the same index, then they return the same image.
- Given an index past the end of the test split, or no COCO images on the
  server, then the request fails with a clear error and the server keeps
  running.
- Given the user picks 300 and starts a calibration run, then the run screen
  replaces the camera and shows progress out of 300, the current step with a
  countdown while waiting, and the last scan's predicted vs measured round
  trip.
- Given a calibration run, then each image is downloaded before its random
  0–20 s wait, and the scan starts after the wait.
- Given a calibration scan, then its record is marked as calibration,
  carries the test image id and ground-truth count, has no budget, and has a
  measured server round trip unless the server call failed.
- Given the user taps Stop mid-run, then the run ends, every finished scan
  is already recorded, and the end screen says it was stopped by the user.
- Given three failed scans in a row, then the run stops and the end screen
  shows the reason.
- Given a run is going, then the screen does not sleep.
- Given a run ends, then the app's budget, other-path and server settings
  are as they were before it started.
- Given any scan, then its record includes the latest ping round trip, the
  time since the last request, and which estimator produced the prediction.
- Given at least 30 calibration scans in the database, when the fit command
  runs, then it fits on the earliest 80%, tests on the latest 20%, and
  prints the model's and the baseline's median and 90th-percentile absolute
  error and mean signed error, with scan counts.
- Given the fit command finishes, then the app's model file and a findings
  file with the same numbers and a predicted-vs-measured figure exist, and a
  second run on the same data writes the same coefficients.
- Given fewer than 30 calibration scans, then the fit command writes
  nothing and says how many it found.
- Given the app ships a valid model file, then a scan's predicted round
  trip equals the model's output for that scan's inputs, and Settings says
  the estimate is from the fitted model.
- Given the model file is missing or invalid, then the app predicts with
  "ping + 127 ms", and Settings says it is using the fallback.
- Given a real round trip was just recorded, then later background pings do
  not push it out of the fallback estimate's history while it is still
  recent.
- Given calibration scans in the database, when the live evaluation runs,
  then they are left out of the path, latency, budget, compute-saved and
  prediction results, and the accuracy-cost result reports them separately
  from the samples.
