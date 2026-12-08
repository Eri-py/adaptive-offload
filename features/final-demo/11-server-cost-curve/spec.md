# Server cost curve

## Overview

The shipped cascade threshold keeps server calls within 0.01 accuracy of always-server, and avoids only 11.6% of them. A8 needs the full trade-off: how much server traffic and server compute the cascade can remove, and what each step costs in accuracy. The curve uses thresholds chosen on validation only, scored on test and on the real-phone calibration scans. This is a new analysis command. The app's frozen threshold does not change.

## Requirements

### Thresholds

- **Five operating points.** One for each accuracy tolerance: 0.01, 0.02, 0.03, 0.05 and 0.08.
- **Chosen on validation only,** by the same rule as the shipped threshold: the fewest escalations whose validation accuracy stays within the tolerance of always-server.

### Per operating point

**On the test split (COCO records):**
- the share of server calls avoided
- the accuracy lost against always-server, with its 95% interval

**A random baseline:** the accuracy a policy would lose if it kept the same share of images on the phone chosen at random. That is the share avoided times (server accuracy − phone accuracy) on test.

**Server compute avoided:** per 1,000 scans, computed as calls avoided × the server model's GFLOPs from `detection.json`. The phone model's GFLOPs are listed for reference.

**On the calibration scans (real phone):**
- the share escalated by the same threshold
- the objects-found share (found over known), with a 95% bootstrap interval

### Output

- **Findings file:** `findings/server-cost-curve.md`. It contains:
  - the table
  - the always-phone and always-server accuracy on test
  - the always-server objects-found share on the calibration scans
  - a sentence saying the app's shipped threshold is the 0.01 row and is unchanged
- **Figure:** `findings/server-cost-curve.png`. It plots accuracy lost against server calls avoided on test for the cascade and the random baseline, with the shipped point marked.
- **Ordering:** everything is computed before anything is written.
- **Reproducibility:** two runs on the same data give identical files.
- **Missing data:** if the validation or test records, or the calibration scans, are missing, the command writes nothing and says which.

## Out of Scope

- Changing the app's threshold or `detection.json`.
- Latency or budgets, which belong to the replay.
- Tolerances other than the five listed.

## Acceptance Criteria

- Given the five tolerances, then each threshold equals the shipped tuning rule's choice on validation for that tolerance. The 0.01 threshold equals the shipped 0.8646.
- Given each threshold, then the findings report the test calls-avoided share and the accuracy lost with its interval. Those match the existing test evaluation for that threshold.
- Given each threshold, then the random baseline's accuracy lost equals the avoided share times the test gap between server and phone.
- Given each threshold, then the server GFLOPs avoided per 1,000 scans equal the avoided share × 1,000 × the server GFLOPs in `detection.json`.
- Given each threshold, then the calibration scans' escalated share and objects-found share (with interval) are reported.
- Given a run, then `findings/server-cost-curve.md` and `findings/server-cost-curve.png` are written, and `detection.json` is unchanged.
- Given missing validation, test or calibration data, then nothing is written and the message names what is missing.
- Given two runs on the same data, then the files are identical.
