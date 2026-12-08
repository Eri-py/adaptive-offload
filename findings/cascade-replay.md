# Cascade replay

The app's routing rule replayed over the calibration scans. Each scan holds a real
phone run, a real server round trip and the ground truth, so every budget is
replayed on the same scans.

On-time found is the share of all ground-truth objects found by answers that
arrive within the budget; an answer that misses the budget finds nothing.

## Scans

- Used: 305
- Left out: 3
- Time range: 2026-12-07T15:19:43.915000+00:00 to 2026-12-07T16:51:43.719067+00:00

## Replay by budget

| Budget | Offload share | Budget met | Objects found | On-time found | Median wait (ms) | p90 wait (ms) | Server calls saved |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 300 ms | 0% (0-0%) | 100% (100-100%) | 51% (48-55%) | 51% (48-55%) | 123 | 128 | 305 (100%) |
| 400 ms | 14% (10-18%) | 90% (87-94%) | 55% (51-58%) | 48% (43-52%) | 124 | 391 | 263 (86%) |
| 500 ms | 58% (52-64%) | 80% (75-84%) | 62% (58-65%) | 46% (41-51%) | 314 | 579 | 128 (42%) |
| 600 ms | 77% (72-82%) | 89% (86-92%) | 65% (62-69%) | 57% (52-62%) | 407 | 610 | 69 (23%) |
| 800 ms | 88% (84-91%) | 96% (94-98%) | 66% (63-70%) | 63% (59-67%) | 438 | 632 | 38 (12%) |
| 1000 ms | 89% (85-92%) | 98% (96-99%) | 67% (64-70%) | 65% (61-69%) | 443 | 634 | 35 (11%) |
| No budget | 90% (86-93%) | — | 67% (64-71%) | — | 447 | 636 | 32 (10%) |

![Replay by budget](cascade-replay.png)

## Baselines

| Policy | Objects found | Median wait (ms) | p90 wait (ms) |
| --- | --- | --- | --- |
| Always phone | 51% (48-55%) | 123 | 128 |
| Always server | 67% (64-71%) | 346 | 516 |

The always-server wait is its round trip alone, with no phone run in it.

Per budget, always offloading and always running the phone:

| Budget | Server budget met | Server on-time found | Phone on-time found |
| --- | --- | --- | --- |
| 300 ms | 37% (32-43%) | 24% (19-29%) | 51% (48-55%) |
| 400 ms | 69% (63-74%) | 44% (39-50%) | 51% (48-55%) |
| 500 ms | 87% (83-90%) | 57% (52-62%) | 51% (48-55%) |
| 600 ms | 93% (90-96%) | 61% (57-66%) | 51% (48-55%) |
| 800 ms | 97% (95-99%) | 64% (60-68%) | 51% (48-55%) |
| 1000 ms | 98% (97-100%) | 66% (62-70%) | 51% (48-55%) |

## Estimator comparison on held-out scans

The latest 61 scans, which the model was not fitted on.

### Recorded estimate (ping + allowance)

| Budget | Offload share | Budget met | Objects found | On-time found | Median wait (ms) | p90 wait (ms) | Server calls saved |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 300 ms | 0% (0-0%) | 100% (100-100%) | 49% (42-57%) | 49% (42-57%) | 123 | 128 | 61 (100%) |
| 400 ms | 31% (20-43%) | 80% (70-90%) | 55% (46-64%) | 39% (30-49%) | 126 | 438 | 42 (69%) |
| 500 ms | 72% (61-84%) | 89% (80-95%) | 62% (54-70%) | 58% (49-66%) | 388 | 514 | 17 (28%) |
| 600 ms | 79% (67-89%) | 93% (87-98%) | 63% (55-71%) | 60% (52-69%) | 405 | 514 | 13 (21%) |
| 800 ms | 89% (80-95%) | 95% (89-100%) | 64% (56-72%) | 61% (53-70%) | 417 | 583 | 7 (11%) |
| 1000 ms | 89% (80-95%) | 98% (95-100%) | 64% (56-72%) | 63% (55-71%) | 417 | 583 | 7 (11%) |
| No budget | 89% (80-95%) | — | 64% (56-72%) | — | 417 | 583 | 7 (11%) |

### Fitted model

| Budget | Offload share | Budget met | Objects found | On-time found | Median wait (ms) | p90 wait (ms) | Server calls saved |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 300 ms | 0% (0-0%) | 100% (100-100%) | 49% (42-57%) | 49% (42-57%) | 123 | 128 | 61 (100%) |
| 400 ms | 8% (2-16%) | 100% (100-100%) | 49% (42-57%) | 49% (42-57%) | 124 | 133 | 56 (92%) |
| 500 ms | 48% (36-61%) | 95% (89-100%) | 56% (49-63%) | 54% (46-62%) | 133 | 486 | 32 (52%) |
| 600 ms | 74% (62-85%) | 97% (92-100%) | 61% (54-69%) | 60% (53-68%) | 388 | 497 | 16 (26%) |
| 800 ms | 85% (75-93%) | 97% (92-100%) | 64% (56-72%) | 62% (54-70%) | 416 | 568 | 9 (15%) |
| 1000 ms | 89% (80-95%) | 98% (95-100%) | 64% (56-72%) | 63% (55-71%) | 417 | 583 | 7 (11%) |
| No budget | 89% (80-95%) | — | 64% (56-72%) | — | 417 | 583 | 7 (11%) |

## Caveats

- The recorded estimate came from a run where every unsure scan was offloaded.
  Under a budget, fewer real round trips would have fed the estimate.
- All scans come from one network.
- The fitted model was fitted on the other 80% of these scans.

## Regenerate

    python -m analysis.replay.run
