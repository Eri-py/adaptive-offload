# Live Evaluation and Report Figures

## Overview

Turn the scans recorded by the detection app (spec 06) during a real phone
session into the figures and numbers the A8 report needs. This answers A7's
"no real-phone evaluation" and "network modelled, not measured" deductions. It
also brings back the birds four-panel boundary figure, adds the 36-cell grid
the A7 report mentioned but did not include, and gives the bird code its
own home in an analysis folder.

## Requirements

### Network condition labels

- The user records the session's network conditions in a small, committed
  time-windows file: one entry per condition with a label (for example "good
  Wi-Fi", "far Wi-Fi", "hotspot", or a Network Link Conditioner preset name), a
  start time and an end time.
- Each recorded scan gets the label of the window its record time falls in.
- Scans outside every window are excluded from the analysis. The findings say
  how many were left out.
- Overlapping windows, or a window that ends before it starts, are rejected
  with an error that names the offending entries.

### Live evaluation analysis

- The analysis reads the detection-scan records from the already-running
  database. It never starts, stops or migrates anything.
- **Path split and why:** per condition and overall, the share of scans
  answered on the phone, escalated to the server, and kept on the phone. Kept
  scans are broken down by reason: over budget, no estimate, server failed.
- **Latency against the budget:**
  - per condition and path, the distribution of total wait against the budget
  - the share of scans that met their budget
  - the phone's time split into prepare, decode, model and postprocess
- **Accuracy cost:** on bundled samples scanned with "also run the other path"
  on, objects found by the phone vs. by the server, out of the known objects.
  This is the accuracy the cascade gave up on real hardware.
- **Compute saved:** server GPU time and uploads avoided over the session,
  compared with sending every scan to the server. Server GPU time per avoided
  call is the median server compute measured in the same session.
- **Measured vs. modelled network cost:** for every scan that reached the
  server, the round trip the phone predicted against the round trip it
  measured, overall and per condition. The prediction error is summarised.
- Headline numbers carry bootstrap 95% confidence intervals. These are:
  - the share of server calls avoided
  - the accuracy given up
  - the budget-met rate
  - the median prediction error
- Every number shows the count of scans it is computed from.
- A condition or measure with no qualifying scans is reported as "no data",
  not as zero, and its figure panel says so instead of being left blank.

### Birds figures

- The birds four-panel boundary figure (one panel per budget) is regenerated
  from the bird predictions still in the database, with the same meaning as
  the figure already in `findings/birds.md`.
- A new 36-cell grid figure shows the cascade's verdict against the best
  deployable policy in each of the 36 reported cells (4 budgets × 3 networks ×
  3 local costs).
- The code that produces both is restored from git history into a new
  analysis area, not into a revived `training/birds/`. Only what these two
  figures need is restored.
- The numbers already written in `findings/birds.md` are not rewritten.

### Outputs

- All figures are saved as PNG files next to a new
  `findings/live-evaluation.md`. That file holds the live-session numbers, the
  excluded-scan count, the time windows used, and links to the figures.
- The regenerated bird figures replace or sit beside the existing bird figure
  in `findings/`, and `findings/birds.md` links to the 36-cell grid.
- Each output is produced by one command per analysis (live evaluation;
  birds figures). Re-running a command with the same data gives the same
  numbers.
- Each command can run before the phone session exists: with no labelled
  scans it reports "no data" and exits without error.

## Out of Scope

- Any change to the app, the server, or the database schema. There is no
  migration 0009, and the network label is never stored on the record.
- Running the phone session, starting Postgres or the server, or applying
  migration 0008. Those are the user's.
- Writing the A8 report, slides or video.
- Re-tuning the cascade threshold. It stays frozen.
- Comparing against A7's simulated network cost formula. "Modelled" here means
  only the phone's own live estimate.
- Refreshing the bird results tables in `findings/birds.md`.
- Restoring any other bird code (training, export, the app or `/classify`).

## Acceptance Criteria

- Given a time-windows file and scans inside and outside its windows, when the
  live analysis runs, then each in-window scan carries its window's label, the
  out-of-window scans are excluded, and the excluded count appears in
  `findings/live-evaluation.md`.
- Given overlapping or reversed windows, then the analysis stops with an error
  naming the bad entries and writes nothing.
- Given recorded scans, then the path-split figure and numbers agree with
  counting the records by path and reason, per condition and overall.
- Given recorded scans with budgets, then the budget-met share equals the share
  of records marked as meeting their budget. The phone time breakdown sums
  to the recorded phone time for each scan.
- Given samples scanned with the other path on, then the accuracy-cost numbers
  equal the phone and server found-of-known counts summed from those records.
- Given phone-answered scans and at least one measured server compute time,
  then compute saved equals the count of avoided calls times the session's
  median server compute. Uploads saved equals the summed payload of those
  scans.
- Given scans that reached the server, then every one appears once in the
  measured-vs-predicted figure, and the summarised error matches those scans.
- Given a headline number, then it is shown with its bootstrap 95% interval and
  its scan count, and re-running the analysis gives the same interval.
- Given a condition with no scans for a measure, then that measure reads "no
  data" in the findings and the figure panel says so.
- Given no labelled scans at all, then the live analysis reports "no data" and
  exits without error.
- Given the bird predictions in the database, then the four-panel boundary
  figure is produced with one panel per budget. Its cell verdicts agree with
  the existing figure.
- Given the bird predictions, then the 36-cell grid figure shows one verdict
  per cell for 4 budgets × 3 networks × 3 local costs. Each verdict matches
  the cell's verdict in the existing `findings/birds.md` tables.
- Given the restored code, then nothing under `training/birds/` exists again,
  and the training test suite covers the restored pieces.
- Given the analysis runs, then no database, server or migration is started,
  stopped or changed.
