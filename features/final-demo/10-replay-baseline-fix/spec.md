# Replay: fair always-server baseline and on-time objects found

## Overview

The cascade replay (spec 09) charged the always-server baseline for a phone run it never makes. Its wait was the phone time plus the round trip, when a policy that always offloads waits only for the round trip. That understated always-server's budget-met share: 63% instead of 87% at 500 ms. The replay also lacks the hard-deadline measure A7 used, where an answer that misses the budget counts as finding nothing. This fix makes the baseline fair and adds that measure, so the A8 numbers can be regenerated from the repo.

## Requirements

- Always-server's wait is the scan's measured server round trip alone. Its median and p90 wait and its budget-met share per budget use that wait.
- The cascade's wait is unchanged: phone time, plus the round trip when it escalates.
- Each budget with a limit reports **on-time objects found** for the cascade, always-phone and always-server. This is the found count of every answer within the budget, divided by the total ground-truth objects, and a late answer contributes nothing. It carries a 95% bootstrap interval, resampled by scan with a fixed seed.
- The held-out estimator comparison reports on-time objects found for both estimates as well.
- The findings file explains the on-time measure in one sentence, and says the always-server wait has no phone run in it.
- The figure adds the cascade's on-time objects found, plus the better of always-phone and always-server on-time at each budget, for reference.

## Out of Scope

- Any other change to the replay, the app, the rule or the threshold.
- A baseline that picks always-phone or always-server per scan. The "better of the two" is chosen per budget.

## Acceptance Criteria

- Given a scan, then always-server's wait is its round trip, with no phone time added.
- Given a budget, then the cascade, always-phone and always-server each report on-time objects found, with an interval. A scan whose wait exceeds the budget contributes zero found objects.
- Given the held-out comparison, then both estimates report on-time objects found per budget.
- Given the findings file, then it defines on-time objects found and states that the always-server wait has no phone run in it.
- Given the figure, then it shows the cascade's on-time objects found and the better baseline's on-time objects found per budget.
- Given two runs on the same data, then the files are identical.
