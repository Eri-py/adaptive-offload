# Review — Replay: fair always-server baseline and on-time objects found

## Verdict

The implementation meets the spec, and I found no blockers. Always-server's wait is now the round trip alone (`training/analysis/replay/replay.py:293`). The cascade's wait is unchanged: phone time plus the round trip when it escalates, and phone time otherwise (`replay.py:236`). On-time objects found is computed as `credited * (wait <= budget)` summed over the summed known objects. It is resampled by scan with fixed seeds 17, 18 and 19, and it is reported for the cascade, both baselines and both held-out estimates. The report and figure carry the new column, both sentences and both lines. On this branch, `pytest tests/analysis` gives 165 passed, ruff is clean in `training/`, and mypy is clean on `analysis/replay` and `tests/analysis/replay`.

The regenerated findings hold together:
- The always-server median wait dropped from 468 to 346 ms, about the cascade's 123 ms phone median.
- Always-server's budget met at 500 ms is now 87%, as the spec expects.
- At 300 ms the cascade never escalates, so its on-time found equals always-phone's (51%).
- The "better baseline" line in the PNG matches the per-budget maximum of the table values (51, 51, 57, 61, 64, 66).

The findings remain only suggestions about how readable the figure is and how strong the tests are.

One result for the A8 write-up rather than for the code: at every budget above 300 ms, the cascade's on-time found falls below the better fixed baseline. At 500 ms it is 46%, against 57% for always-server. This looks like a real finding, not a bug.

## Acceptance Criteria

1. **Always-server's wait is its round trip, with no phone time — MET.**
   - `training/analysis/replay/replay.py:292-293` sets `waits = server_round_trip_ms`.
   - The budget-met shares (`replay.py:303-313`) and the median and p90 (`replay.py:219-220`, through `_baseline`) all use that wait.
   - Tests: `training/tests/analysis/replay/test_replay.py` `test_always_server_wait_has_no_phone_time` (phone 900 ms, wait 120 ms) and the updated median and met assertions in `TestBaselines`.
2. **Cascade, always-phone and always-server each report on-time found with an interval, and a late scan contributes zero — MET.**
   - `replay.py:185-195` (`_on_time_found` multiplies by `waits <= budget_ms` and bootstraps the two-column row matrix, so resampling is by scan).
   - `replay.py:242-248` (cascade, `_SEED_ON_TIME`).
   - `replay.py:221-223` (baselines; seeds 18 and 19 at `replay.py:286-288` and `replay.py:315`).
   - Tests: `test_replay.py` `TestOnTimeFound` (`test_late_scan_contributes_zero`, `test_cascade_on_time_found_by_hand` at :259, `test_every_budget_has_an_entry_with_an_interval`).
3. **The held-out comparison reports on-time found for both estimates — MET.**
   - Both lists go through `replay_budgets` (`replay.py:405-406`), so every `BudgetResult` carries `on_time_found`.
   - The report renders it in both comparison tables (`training/analysis/replay/report.py:32`, `:107`, `:110`). In the findings it appears at `findings/cascade-replay.md` under both held-out tables.
   - Test: `test_replay.py:276`, and `test_report.py:132` counts three on-time columns.
4. **The findings file defines on-time found and says the always-server wait has no phone run — MET.**
   - `report.py:123-124` and `report.py:80`.
   - `findings/cascade-replay.md:7-8` and `findings/cascade-replay.md:37`.
   - Test: `test_report.py:147`.
5. **The figure shows the cascade's on-time found and the better baseline's on-time found per budget — MET.**
   - `report.py:162-167` (the per-budget `max`) and `report.py:183-196` (the two lines with legend labels).
   - Test: `test_report.py:153`, which checks the labels only (see S2).
   - Part of the cascade line sits under the legend in the regenerated PNG (see S1).
6. **Two runs on the same data give identical files — MET.**
   - All new intervals use fixed seeds.
   - The existing `test_report.py:104` (`test_two_renders_are_byte_identical`) now covers the new columns and lines, and `test_replay.py:415` (`test_same_input_gives_equal_results`) covers the results.

## Scope

The diff matches the plan's Files Changed table exactly: `replay.py`, `report.py`, the two test files and the regenerated `findings/cascade-replay.md` and `.png`. The spec says no other change to the replay, the app, the rule or the threshold, and the diff keeps to that. The cascade's wait expression is untouched. One small piece of churn is outside any task: the `report.py:17-20` import is reformatted to several lines with no new names (N1).

## Blockers

None.

## Suggestions

#### S1 — The legend hides the cascade's on-time line at high budgets

- **File:** `training/analysis/replay/report.py:219`
- **Issue:** In the regenerated `findings/cascade-replay.png`, the legend now has 7 entries and covers the on-time found and better-baseline lines from about 650 ms to 1000 ms. That is exactly where the reader compares them.
- **Fix:** Place the legend outside the axes, for example `ax.legend(loc="upper left", bbox_to_anchor=(1.02, 1), fontsize="small")` with a wider figure, or use `loc="lower right"` and `ncol=2`. Then regenerate the PNG.
- **Decision:** Accepted — addressed in "Address S1–S3 and N1–N3: replay figure legend, tests and cleanups"

#### S2 — The figure test checks labels but not the per-budget maximum

- **File:** `training/tests/analysis/replay/test_report.py:153`
- **Issue:** `test_figure_draws_the_on_time_lines` asserts only that the two labels exist. If the line used `min`, a single baseline, or the found share instead of the on-time share, the test would still pass. The spec defines that line as the better of the two baselines per budget.
- **Fix:** Get the "Better baseline: on-time found" line's y-data. Assert that it equals `[100 * max(p.share, s.share) for p, s in zip(phone.on_time, server.on_time)]` from `_results()`. Also assert that the "On-time found" y-data matches `100 * row.on_time_found` for the budgets that have a limit.
- **Decision:** Accepted — addressed in "Address S1–S3 and N1–N3: replay figure legend, tests and cleanups"

#### S3 — Figure docstring is out of date

- **File:** `training/analysis/replay/report.py:159`
- **Issue:** The `render_figure` docstring still reads "Objects found and budget met against budget, with the two baselines". The figure now also plots on-time found and the better-baseline line.
- **Fix:** Change it to something like "Objects found, budget met and on-time found against budget, with the baselines."
- **Decision:** Accepted — addressed in "Address S1–S3 and N1–N3: replay figure legend, tests and cleanups"

## Nitpicks

#### N1 — Import reformatted with no change

- **File:** `training/analysis/replay/report.py:17-20`
- **Issue:** The single-line `from analysis.replay.replay import BudgetResult, ReplayResults` was split over several lines without adding any names. This is churn outside the plan.
- **Fix:** Restore the single-line import.
- **Decision:** Accepted — addressed in "Address S1–S3 and N1–N3: replay figure legend, tests and cleanups"

#### N2 — Misleading comment and variable name in the cascade on-time test

- **File:** `training/tests/analysis/replay/test_replay.py:260-262`
- **Issue:** The comment describes the result at a 300 ms budget, which this block never asserts. The block then replays at 400 ms, where the escalated scan is on time, and names the result `late`.
- **Fix:** Drop or reword the 300 ms comment and rename `late` to `at_400`, or something similar.
- **Decision:** Accepted — addressed in "Address S1–S3 and N1–N3: replay figure legend, tests and cleanups"

#### N3 — Bare column indices in `_on_time_share`

- **File:** `training/analysis/replay/replay.py:179-182`
- **Issue:** The function indexes `rows[:, 0]` and `rows[:, 1]`, while the rest of the module names its columns (`_ESCALATED`, `_MET`, `_CREDITED`, `_KNOWN`).
- **Fix:** Add `_ON_TIME, _ON_TIME_KNOWN = range(2)`, or similar, and use it in `_on_time_share` and `_on_time_found`.
- **Decision:** Accepted — addressed in "Address S1–S3 and N1–N3: replay figure legend, tests and cleanups"

## Tests

Tests added or changed:

- `test_replay.py`: the always-server wait has no phone time, and the median, p90 and budget met are updated.
- `test_replay.py`: a new `TestOnTimeFound` class covers:
  - a late scan contributing zero
  - always-phone depending on the phone wait
  - one entry per budget with an interval
  - hand-computed cascade values, including a scan that escalated on its predicted fit and arrived late (`on_time_found == 0`)
  - no on-time value without a budget
  - on-time values on the held-out rows
- `test_report.py`: the column with "—", the baseline table header, both sentences, and the figure labels.

The existing byte-identity test now covers the new output. The hand-computed values check out against the `_scan` defaults: phone 100, predicted 200, round trip 250, found 1/3 of 4.

Gaps:
- The figure test does not check the data (S2).
- `test_held_out_rows_carry_on_time_found` checks only whether the value is `None`, not the value. This is acceptable, because the comparison reuses `replay_budget`, which is tested directly.

Nothing is fragile. All 165 tests pass.

## Recommended Decisions

- **S1** — Accept — The figure is an A8 deliverable, and the legend currently hides the exact comparison the spec added the lines for. It is a one-line change plus a regeneration.
- **S2** — Accept — The "better of the two" line is a spec requirement, and a label-only test would not catch a wrong aggregate. It adds only a few lines.
- **S3** — Accept — A trivial fix that keeps the docstring accurate.
- **N1** — Accept — Reverting the churn costs nothing and keeps the diff on-plan.
- **N2** — Accept — A misleading test comment costs later readers time, and the fix is a rename and a comment edit.
- **N3** — Accept — Named indices match the module's existing convention and cost almost nothing.
