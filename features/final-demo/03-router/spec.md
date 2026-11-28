# Scan: The Router

## Overview

Spec 02 runs both inference paths on every scan and deliberately chooses
neither. This feature makes the choice: a background monitor keeps a rolling
estimate of what offloading currently costs, and each scan compares that
estimate against a latency budget to pick one path — on device or server —
*before* any inference runs. Each scan then records what it decided, what it
knew when it decided, and what actually happened.

This is the remaining research work. The project's positive result is that
routing on predicted network latency alone, under a hard latency budget, lands
within 0.1–1.6 points of the within-budget oracle and beats both static
baselines at every budget tested. That result was computed from simulated
conditions; this feature deploys the same rule on a real phone over a real
network and produces the paired decision-and-outcome records that a live
evaluation needs.

This is spec 03 of the final demo, and the last implementation spec before the
final report.

## Requirements

### The decision

- Every scan makes exactly one routing decision, and that decision is made
  before either model runs.
- The decision is deterministic: the same budget and the same estimate always
  produce the same choice. No learned model takes part in it.
- The rule is a single comparison: if the predicted offload latency fits within
  the budget, the scan is offloaded; otherwise it runs on device.
- The predicted offload latency is derived from the monitor's cached estimate
  together with an allowance for the server's own compute and for sending the
  payload. Deciding never measures the current request, and never adds a round
  trip ahead of the scan.
- When the user selects no budget, every offload fits by definition and the
  scan is offloaded.
- When the offload does not fit, the scan runs on device even if the on-device
  path will also miss the budget. Nothing fitting is not a reason to refuse to
  answer; the record shows the budget was missed.
- Exactly one path produces the answer the user is shown.
- The user can see what was decided and the numbers behind it: the predicted
  offload latency, the budget it was compared against, and how old the estimate
  was at the moment of the decision.

### Choosing the budget

- The user can choose the latency budget per scan from a small set of preset
  values, including an option for no budget at all.
- The chosen budget persists until the user changes it.
- The budget in force is part of every scan's record, so a record is
  interpretable without knowing what was on screen.

### The background monitor

- A background monitor keeps a rolling estimate of offload cost. Deciding reads
  the cached estimate and nothing else.
- The estimate is fed from two sources: the measured round trips of offloads
  that have actually completed, and a periodic lightweight probe that keeps it
  fresh across a run of on-device scans.
- The monitor takes one reading when the app opens, so a scan triggered
  immediately afterwards usually has an estimate to decide on.
- An estimate older than one probe interval is refreshed by the monitor, not at
  scan time. Deciding never waits for a refresh.
- The probe does not classify anything. The server's compute cost depends on
  how recently it last ran the model, so a probe that ran inference would change
  the very thing the estimate is meant to describe.
- The monitor probes only while the app is in the foreground.
- If a scan is triggered when no estimate exists at all, the offload cannot be
  shown to fit, so the scan runs on device and the record states that no
  estimate was available.
- The user can see the current estimate and its age before scanning, so the
  inputs to the next decision are inspectable rather than inferred from the
  outcome.

### Running the chosen path

- The photo is prepared exactly as spec 02 prepares it, and the chosen path runs
  on those bytes.
- Where the correct species is known, the result is marked correct or wrong
  against it, as in spec 02.
- A slow or unreachable server cannot leave a scan waiting indefinitely.
- If the scan was routed to the server and the offload fails, the scan falls
  back to the on-device model so the user still gets an answer.
- A fallback reports three things separately: that the decision was to offload,
  why the offload failed, and the total time the user actually waited — the
  failed attempt plus the on-device run. The on-device run's own cost is not
  presented as the cost of the scan.
- A failed on-device path is reported as failed. It does not escalate to the
  server: running one model and then the other is the cascade, which this
  project has already characterised as a negative result and which is out of
  scope here.

### Recording the rejected path

- The user can turn on recording of the path the router rejected. It is off by
  default.
- When it is on, the rejected path runs only after the chosen path's result is
  on screen, and its cost is excluded from the scan's reported cost.
- When it is on, the scan reports which path actually won: on latency always,
  and on accuracy where the correct species is known. This is the live
  equivalent of the "which path won" label the simulation computed.
- The rejected path's result is presented as evidence rather than as the scan's
  answer, so it cannot be mistaken for what the router produced.
- Nothing about the rejected path's result can change the decision, the answer
  shown, or the reported cost of the scan.

### The record

- Every scan produces one record pairing the decision with its outcome. It
  holds: the budget in force, the predicted offload latency, the age of the
  estimate at decision time (or that there was none), the payload size, which
  path was chosen, which path or paths actually ran, the realized latencies, the
  predictions and their confidence measures, correctness where the correct
  species is known, any failure and fallback, and the total time the user
  waited.
- Records are kept durably on the server side, in the project's database, so
  they outlive the app's installation and can be queried alongside the server's
  existing per-request log.
- A record is sent only after the user's answer is on screen. Recording never
  lengthens a scan.
- A record that cannot be sent is dropped, and the app says that it was dropped
  rather than implying it was kept.
- The server's classification response reports the identifier of the request it
  logged, and a scan's record keeps that identifier, so a routed offload can be
  joined to the server's own timing for the same request.
- Storing records requires a schema change, which the user applies. Until it is
  applied, the server refuses the records with an error and the app shows them
  as not sent; no scan fails because of it.

### Configuration

- The probe interval and the allowances used to predict offload latency are
  configuration, changeable without rebuilding the app, as the server address
  already is.

## UI Mockup

`ui-mocks/final-demo-router.html` — six states: idle, decided and running,
offloaded within budget, routed on device at a tighter budget, an offload that
failed and fell back, and a scan with the rejected path recorded. The same
settled state is also shown in forced light and dark.

## Out of Scope

- **Any cascade or escalation**, and any confidence threshold governing one.
  Escalation costs the local path plus the offload path, so it can never be the
  only option that fits a deadline; the project has characterised this and is
  not revisiting it.
- **Any learned component in the decision.** The routing rule stays thresholds
  and formulas.
- Frame-content features of any kind, including scene complexity, whose
  correlation with the local-versus-offload margin was 0.002.
- Device load, thermal state, battery and energy. Latency is the only
  constraint, and the on-device path's cost is dominated by JPEG decoding rather
  than by CPU contention.
- Predicting the on-device path's cost, and any rule that weighs two predictions
  against each other. The decision is budget-only on the predicted offload
  latency, which is the policy the simulation actually evaluated.
- Queueing or retrying records that could not be sent.
- Any on-device history, list of past scans, export or sharing.
- **Analysing the collected records.** Comparing the router against
  always-local and always-offload on live scans, and writing that up, is a later
  step.
- Measurements from a release build. This feature is developed and demonstrated
  on a development build, whose timings are not reportable figures.
- Changes to the models, the export, the image preparation or the bundled sample
  set.
- Fixing the relayed network path between the phone and the server. Round-trip
  times include that relay and are reported as measured.
- Continuous or per-frame operation. One scan is one request.

## Acceptance Criteria

### Deciding

- Given a budget and a cached estimate whose predicted offload latency is within
  it, when the user scans, then the scan is offloaded and no on-device inference
  runs for the answer.
- Given a budget and a cached estimate whose predicted offload latency exceeds
  it, when the user scans, then the scan runs on device and nothing is sent to
  the server for the answer.
- Given the same budget and the same cached estimate, when two scans are run,
  then both make the same decision.
- Given the user selects no budget, when the user scans, then the scan is
  offloaded.
- Given a budget smaller than the on-device path's own cost and an offload that
  does not fit, when the user scans, then the scan runs on device, returns an
  answer, and its record shows the budget was missed.
- Given a scan is decided, when the decision is shown, then it names the
  predicted offload latency, the budget, and the age of the estimate used.
- Given a scan is running, when the user looks at the screen, then only the
  chosen path is shown as running.

### The monitor

- Given the app has just opened, when the monitor has taken its first reading,
  then an estimate and its age are shown before any scan is attempted.
- Given a completed offload, when its round trip is known, then the estimate
  reflects it on the next decision.
- Given a run of scans that all stayed on device, when a probe interval has
  passed, then the estimate has been refreshed without any scan having waited
  for it.
- Given an estimate older than one probe interval, when a scan is triggered,
  then the scan decides immediately on what is cached rather than waiting for a
  refresh.
- Given the monitor probes the server, then no probe causes the server to run
  its model.
- Given no estimate exists at all, when the user scans, then the scan runs on
  device and its record states that no estimate was available.

### Running and failing

- Given a scan routed to the server, when the server does not respond, then the
  scan ends by itself, falls back to the on-device model, and shows an answer.
- Given a fallback, when its result is shown, then the on-device run's own time
  and the total time waited are both shown and are distinguishable.
- Given a fallback, when its record is inspected, then the record shows the
  decision was to offload, why the offload failed, and the total time waited.
- Given a scan routed to the server, when the on-device path is not needed, then
  the on-device model is not run for the answer.
- Given a scan routed on device, when the on-device model fails, then the scan
  is reported as failed and nothing is sent to the server to rescue it.

### The rejected path

- Given recording the rejected path is off, when a scan completes, then only the
  chosen path ran and the record holds only its result.
- Given recording the rejected path is on, when a scan completes, then the
  chosen path's result appeared first and the rejected path ran afterwards.
- Given recording the rejected path is on, when the scan's cost is reported,
  then the rejected path's time is excluded from it.
- Given recording the rejected path is on and the correct species is known, when
  both results exist, then the scan names which path won on latency and which on
  accuracy.
- Given recording the rejected path is on, when the rejected path turns out to
  be better, then the answer shown to the user is still the chosen path's.

### The record

- Given a completed scan, when its record is inspected, then it holds the budget
  in force, the predicted offload latency, the estimate's age or its absence,
  the payload size, the chosen path, the paths that ran, the realized latencies,
  the predictions with their confidence measures, and the total time waited.
- Given a scan of a photo whose correct species is known, when its record is
  inspected, then it states whether each result that ran was correct.
- Given a completed scan, when the record is sent, then it is sent after the
  result was shown and the scan's reported cost does not include sending it.
- Given the server is unreachable, when a scan completes, then the scan shows
  its answer and reports that the record was not sent.
- Given a scan routed to the server, when its record is inspected, then it
  carries the identifier of the server's own log entry for that request, and the
  two can be joined.
- Given the schema change has not been applied, when a scan completes, then the
  scan still shows its answer and reports that the record was not sent.
- Given the configured probe interval is changed, when the app runs again, then
  the new interval is used without rebuilding the app.

## Open Questions

None.

## Related specs

- **01 — real inference paths** (merged): the exported on-device model, the
  species list, and the server's classify and health endpoints.
- **02 — scan both paths** (merged): photo sources, the shared preparation that
  both paths consume, the per-path result and cost reporting, and the server
  reachability check this feature's monitor builds on.
- **The simulated result this deploys**: `findings/birds.md`, the hard-budget
  section — budget-only routing against the within-budget oracle and both static
  baselines.
