# The Detection App: A Real Detector That Explains Its Own Routing

## Overview

The app stops being a research instrument and becomes a working object
detector: a live camera, a shutter, boxes drawn on the photo, and a chip saying
where the answer came from. Each scan runs as a budget-aware cascade. YOLOv8n
answers on the phone first, and only an unconfident result is sent to YOLOv8x
on the server, if the round trip fits what is left of the latency budget. One
button per result explains that decision: why it ran where it did, what it
saved, and what it cost. A session summary adds the scans up.

Every scan is also recorded on the server. That makes ordinary use of the app,
on a real phone and over real networks, the evaluation the professor asked for
in two of the A7 deductions. Spec 07 analyses those records.

This is spec 06 of the final demo. It builds on spec 05: the `/detect`
endpoint, the exported YOLOv8n, `detection.json` with its frozen threshold, and
the 24 bundled COCO samples.

## Requirements

### Replacing the research app

- Every current screen and component is replaced. Nothing from the bird
  scan screen, decision card, estimate card, verdict card or source picker
  remains in the app.
- The app's bird model, bird samples and bird-specific code are removed from
  the app. The server's classify endpoint is untouched.
- What carries over, and keeps working as it does now: the background network
  monitor and its rolling offload estimate, the server address setting and its
  health probe, the probe settings, and the "also run the other path" option.

### Taking a photo

- The main screen is a live camera viewfinder with a shutter. Tapping it
  captures one frame and starts one scan. Detection is one request per tap, not
  continuous.
- A library tile opens a picker with two sources: the 24 bundled samples
  (shown first) and the phone's photo library.
- Camera permission is requested when it's first needed. If it's denied, the
  screen says so, offers a route to Settings, and the samples and library
  still work.
- Before either model sees it, every photo is prepared once into the image both
  paths will use: scaled so its long side is 640 pixels, aspect ratio kept.
  A bundled sample that is already that size is used byte for byte, unchanged,
  as spec 02 established for prepared input.

### Running the phone model

- The phone runs the YOLOv8n file committed by spec 05, using the Core ML
  delegate.
- The phone's preprocessing and postprocessing reproduce spec 05's pipeline
  exactly, using the values in `detection.json`, not values repeated in app
  code:
  - square letterbox to `input_size` with `pad_value`
  - RGB, NCHW, values in [0, 1]
  - confidence floor, overlap suppression at `iou_threshold`, at most
    `max_detections`
  - boxes mapped back to the photo's own pixels
  - image score = the mean detection confidence, 0 when nothing is found
- Decoding and resizing the photo on the phone do not run in a pure-JavaScript
  decoder. `findings/birds.md` measured `jpeg-js` taking 75–89 ms of an 82–104 ms
  local path at 224 px. At 640 px it would dominate the local path, and the
  live evaluation would end up measuring a decoder rather than on-device
  inference.
- The phone-side postprocessing has automated tests checking that it
  reproduces the reference pipeline's detections on fixed raw model outputs.

### The cascade

- Each scan runs the phone model first and makes exactly one routing decision
  from its result. The decision is deterministic, with no learned component.
- If the image score is at least the frozen threshold from `detection.json`,
  the phone's answer is final and the server is not contacted.
- Otherwise, the scan escalates to the server only if the network monitor's
  predicted round trip fits within what remains of the budget after the phone
  model's time. If it does not fit, or no estimate exists, the phone's answer is
  kept.
- With no budget selected, every unconfident scan escalates.
- If an escalation fails (network error, timeout, server error), the phone's
  answer is shown and the scan records the failure.
- The rule is covered by automated tests: confident, escalated, over budget,
  no estimate, no budget, and the exact-threshold and exact-fit boundaries.

### The result

- The frozen frame stays on screen with each detection drawn as a box labelled
  with its class and confidence.
- A chip states where the answer came from, in one of three states:
  - **On phone**, green, with the phone's time
  - **Server**, blue, with the total time
  - **On phone, server not used**, orange, with the reason: over budget, no
    estimate, or the server failed
- The result lists what was found by class and count, with "How did it get
  this?" and Done. If nothing was found, it says so.

### "How did it get this?"

- A sheet that explains this one scan. Its layout follows the mockup.
- **The decision, in one sentence**, with the numbers behind it: the image
  score and the threshold. Where it applies, it also gives the round-trip
  estimate and the budget that was left after the phone ran.
- **What ran**: each stage with its measured time. A stage that did not run is
  shown as skipped, with why.
- **What it saved** (phone answers only):
  - the round trip, from the estimate at the moment of the decision
  - the server's model compute time, the median of this session's measured
    server compute times, shown as not yet measured until one exists
  - the server model's compute in GFLOPs and the phone's, from
    `detection.json`
  - the photo bytes not uploaded
- **What it cost**:
  - for escalated scans, the phone time spent and then discarded
  - for a bundled sample, how many of its known objects the shown answer found,
    scored with spec 05's metric (same-class match at IoU ≥ 0.5). Where both
    models ran on that scan, it shows both counts side by side.
  - the test-set accuracy given up at this threshold, taken from spec 05's
    test report
- Every figure is labelled with its source: live estimate, measured, sample, or
  test set. A camera or library photo says it has no known answer rather than
  leaving the row out.
- The test-set figure reaches the app as a committed value written by spec 05's
  evaluation step. It is never typed into app code by hand.

### Session summary

- A capsule on the viewfinder shows the scan count and the share answered on
  the phone. Tapping it opens the summary.
- The summary shows:
  - scans, server calls avoided, and server compute time saved
  - how scans split between phone, server and the orange cases
  - the round trips skipped, the server GFLOPs avoided, and photos not
    uploaded
  - the phone time discarded on escalated scans
  - on bundled samples only, the objects the shown answers missed that the
    server's answers found, where both ran
- The summary covers the current session and can be reset. It does not need to
  persist across app restarts.

### Settings

- One sheet holds the latency budget (100, 200, 400 ms, or none; 200 by
  default; persists), the current network estimate and its age, the server
  address and probe settings, and the "also run the other path" switch.

### Recording each scan

- Every completed scan is sent to the server and stored, without delaying the
  result shown to the user. A recording failure never changes what the user
  sees. It is noted on the device and does not block the next scan.
- A record carries enough to evaluate the scan without the screen:
  - **The photo:** its source (sample, camera, library) and, for samples, the
    sample's image id; the prepared image size and payload bytes.
  - **The decision inputs:** image score, threshold, budget, remaining budget,
    predicted round trip, estimate age and sample counts.
  - **The outcome:** the path taken and why, and whether an escalation failed
    and how.
  - **Phone timings:** prepare, decode, model and postprocess.
  - **Server timings:** round trip and the server's reported compute time, plus
    the server's request id for joining to its own log.
  - **Totals:** the total wait, and whether it met the budget.
  - **Per run:** each run's detection count and image score; for samples, each
    run's accuracy.
  - **Other path:** the same fields for the path not chosen, when the other-path
    option was on.
- These records are separate from the bird scan records. Spec 03's table is
  left unchanged.

### Appearance and build

- The camera screen is always dark. Sheets follow the device's light or dark
  appearance.
- The app runs from a development build and from a `preview` (Release) build.
  Latency figures for the report come only from the `preview` build, per
  `app/README.md`.

## UI Mockup

`ui-mocks/final-demo-detection-app.html` (approved). Figures in it are
illustrative. In particular, the 0.62 threshold stands in for the value in
`detection.json`. Where the mockup's copy says the estimate "fit your budget",
the build says it fit the budget remaining after the phone ran, per the cascade
rule above.

## Out of Scope

- Continuous or video detection, and tracking objects between frames.
- Any change to the server's `/detect` or `/classify` endpoints, to the models,
  or to the frozen threshold.
- Persisting the session summary across restarts.
- Analysing the recorded scans and producing report figures (spec 07).
- Android. The app is iOS-first, as before.
- Quantising the phone model.

## Acceptance Criteria

- Given the app opens, then the viewfinder is live, the shutter captures one
  frame, and none of the previous research screens or bird code remain in the
  app.
- Given camera permission is denied, then the viewfinder explains it and offers
  Settings, and samples and library photos still scan.
- Given a bundled sample is scanned, then the bytes the server receives on
  escalation equal the bundled file.
- Given a camera or library photo, then both paths use a version whose long
  side is 640 pixels.
- Given the fixed raw-output fixtures, when the phone postprocessing runs, then
  its detections match the reference pipeline's.
- Given the on-device path runs on the phone, then no pure-JavaScript JPEG
  decoder is on its path.
- Given an image score at or above the threshold, then the server is not
  contacted and the chip is green.
- Given a score below the threshold, a budget, and a predicted round trip that
  fits the budget left after the phone ran, then the scan escalates and the
  chip is blue.
- Given a score below the threshold and a predicted round trip that does not fit
  what is left, or no estimate, then the phone answer is kept and the chip is
  orange and names the reason.
- Given no budget and a score below the threshold, then the scan escalates.
- Given an escalation that fails, then the phone answer is shown with an orange
  chip naming the failure, and the record says it failed.
- Given the routing rule's tests, then confident, escalated, over-budget,
  no-estimate, no-budget and both boundary cases pass.
- Given any result, then "How did it get this?" shows the decision sentence
  with its numbers, the stages with times, the saved and cost sections that
  apply to its path, and a source label on every figure.
- Given a sample scanned with the other path on, then the explainer shows both
  models' found-of-known counts.
- Given a camera photo, then the explainer's accuracy row reads that there is no
  known answer.
- Given no server answer yet this session, then server compute saved reads
  as not yet measured.
- Given the test-set figure in the explainer, then it equals the value spec 05's
  evaluation step wrote, and that value is not hard-coded in app code.
- Given several scans, then the summary's counts, splits and totals agree with
  the individual scans, and Reset clears them.
- Given a scan completes, then exactly one record reaches the server with every
  field listed above. If the server is unreachable, the result still shows and
  the next scan still works.
- Given the device is in dark mode, then sheets render dark and the camera
  screen is dark in both modes.
- Given a `preview` build installed on the iPhone, then a scan completes on
  each path.
