# Cascade replay on the calibration scans

## Overview

The phone evaluation session is replaced by an offline replay. The 305 calibration scans already hold everything needed to replay the routing rule: real phone runs and real network round trips, both paths run on every scan, and ground truth for each image. Because the rule is deterministic, the replay can show what the cascade would have done under each time budget. It reports how often the scan stays on the phone or offloads, how often the budget is met, what accuracy is kept, and how many server calls are saved. Results are compared against always-phone and always-server, with both the old fixed allowance estimate and the fitted round-trip model. The output feeds the A8 report.

## Requirements

### Which scans are used

- The replay uses only calibration scans. Every scan it uses has the following; any other calibration scan is left out:
  - a measured server round trip
  - a phone objects-found count
  - a server objects-found count
  - a ground-truth object count above zero
- The findings say how many calibration scans were used and how many were left out.
- If fewer than 30 scans are usable, the command writes nothing and says how many it found.

### The replay

- Each scan is replayed under these budgets: 300, 400, 500, 600, 800 and 1000 ms, and no budget.
- The rule is the app's rule, unchanged. It uses the threshold and phone time recorded on each scan:
  - A confident scan stays on the phone.
  - With no budget, an unsure scan goes to the server.
  - With a budget, an unsure scan goes to the server only if the predicted round trip fits in the budget left after the phone's time. Otherwise it keeps the phone's answer.
- A scan answered on the phone waits only for the phone's time. A scan sent to the server waits for the phone's time plus its measured round trip.
- A scan sent to the server is credited with the server's objects-found count. Any other scan is credited with the phone's count.
- The main results use the predicted round trip recorded on each scan.

### Results per budget

For each budget, the findings report:
- the share of scans sent to the server
- the share of scans whose wait was within the budget (only for budgets that have a limit)
- the share of ground-truth objects found, as total found over total known
- the median and 90th-percentile wait
- the server calls saved, relative to always-server

The offload share, budget-met share and objects-found share each carry a 95% bootstrap confidence interval. Intervals are resampled by scan, with a fixed seed.

### Baselines

- **Always-phone:** objects-found share and median and 90th-percentile wait.
- **Always-server:** the same figures, plus its budget-met share at each budget.

### Estimator comparison

- A second table compares two estimates on the held-out scans only:
  - the recorded "ping + allowance" estimate
  - the fitted model's prediction, computed from the scan's ping, upload size and idle time with the model the app ships, floored at the ping as the app does
- The held-out scans are the fit command's own test scans: the calibration scans are ordered and split at 80% exactly as the fit does, and the usable scans in the latest 20% are held out.
- The table reports the same per-budget results for both estimates, so the model is never scored on the scans it was fitted on.
- If the app's model file has no fitted model, the comparison is left out and the findings say why.

### Output

- **Findings file:** `findings/cascade-replay.md`. Besides the results above, it lists these caveats:
  - The recorded estimate came from a run where every unsure scan was offloaded. Under a budget, fewer real round trips would have fed the estimate.
  - All scans come from one network.
  - The fitted model was fitted on the other 80% of these scans.
- **Figure:** `findings/cascade-replay.png`. It shows the objects-found share and the budget-met share against the budget, with the always-phone and always-server levels for reference.
- Everything is computed before anything is written. Two runs on the same data produce identical files.

## Out of Scope

- Any change to the app, the routing rule or the frozen threshold.
- Collecting new scans, or a second network.
- Re-fitting the round-trip model.
- Replaying the app's estimate history, that is, how the fallback estimate would have changed under a budget.
- Changes to the live-evaluation command.

## Acceptance Criteria

- Given at least 30 usable calibration scans, when the replay command runs, then `findings/cascade-replay.md` and `findings/cascade-replay.png` are written. It also prints the used and left-out scan counts.
- Given a calibration scan with no measured server round trip, a missing found count or zero ground-truth objects, then it is left out and counted as left out.
- Given fewer than 30 usable scans, then nothing is written and the message gives the count.
- Given a confident scan, then under every budget it stays on the phone and is credited with the phone's count.
- Given an unsure scan and no budget, then it goes to the server, waits for the phone time plus its round trip, and is credited with the server's count.
- Given an unsure scan and a budget, when its predicted round trip is at most the budget minus its phone time, then it goes to the server. Otherwise it stays on the phone and waits only for the phone time.
- Given the replay results, then each of the six budgets and "no budget" has its offload share, budget-met share (budgets with a limit only), objects-found share, median and p90 wait, and server calls saved. The three shares carry 95% bootstrap intervals.
- Given the replay results, then always-phone and always-server are reported, and always-server includes its budget-met share for each budget.
- Given the app ships a fitted model, then the estimator comparison covers only the fit's test scans (the latest 20% of the calibration scans, usable ones only). It reports both estimates' per-budget results, and the model's prediction is floored at the ping.
- Given the app's model file has no fitted model, then the comparison is left out and the findings say so.
- Given the findings file, then it states the three caveats: estimate history, single network, and the model fitted on the other 80%.
- Given two runs on the same data, then the files are identical.
