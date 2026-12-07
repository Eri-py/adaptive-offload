# Review — Live Evaluation and Report Figures

## Verdict

The implementation meets the spec, and there are no blockers. Both commands
exist. The live command loads and validates the windows before it touches the
database. It computes and renders everything in memory and writes only at the
end (`evaluate.py:465-471`, `main` at `evaluate.py:480`). Every headline number
carries its `n` and a seeded bootstrap interval. Empty groups read "no data",
never 0. The bird code is a faithful copy of `52c0cb4~1`. Diffing every
restored module against the original shows only three kinds of change: import
paths, the docstring note, and the removed MLflow block (`tracked_metrics`,
`_metric_key`, `tracking.run`). `records.py` holds the store/summary/config
helpers verbatim. The restored tests differ only in imports and in seeding rows
through `BirdPrediction` directly. `pytest tests/analysis` passes (74 tests, and
the Postgres fixture tests ran rather than skipped). `ruff` is clean and `mypy
analysis` is clean.

Four issues are worth fixing before the phone session:

- The accuracy-cost sample can silently tilt toward server-path scans (S1).
- The bootstrap intervals and condition order depend on the unordered row order
  the database returns (S2).
- A window with no scans disappears from the result tables (S3).
- The compute-saved definition is narrower than the spec's "compared with
  sending every scan to the server" wording, and nothing says so (S4).

## Acceptance Criteria

1. **Labels, exclusion, excluded count — MET.** `windows.py:405-418` labels
   scans in `[start, end)` and returns the excluded count. `report.py:58` prints
   it. The test at `test_evaluate.py:136` pins the exclusive end.
2. **Overlapping or reversed windows raise an error naming the entries and
   write nothing — MET.** `windows.py:379-401` collects every bad row by number
   and label into one `ValueError`. `evaluate.py:465` (and `main` at line 480)
   run this before any read or write. Tested at `test_evaluate.py:182` and
   `test_report.py:120`.
3. **Path split agrees with counting records — MET.** `metrics.py:96-112`; the
   figure at `figures.py:58-103` uses the same `PathSplit`. Tested at
   `test_metrics.py:127` and `test_evaluate.py:136`.
4. **Budget-met share and the phone stages summing to phone time — MET.**
   - The budget-met share is the mean of `budget_met` over scans with a
     non-null `budget_ms` (`metrics.py:137-152`).
   - `phone_ms` is checked against decode + model + postprocess within 0.01 ms
     for each scan, and the failures are counted (`metrics.py:139-144`). This
     matches `phoneMsOf` in `app/services/detectionScanRecord.ts:70`.
5. **Accuracy-cost numbers equal the summed found-of-known counts — MET.**
   `metrics.py:195-225`. See S1 on which scans qualify.
6. **Compute saved = avoided calls × session median, uploads = summed payload
   — MET for the overall row.** `metrics.py:244-266`. Per-condition rows use
   that condition's own median, not the session median (S4).
7. **Every server-reaching scan appears once in the measured-vs-predicted
   figure and the summary matches — MET.** `metrics.py:285-307` and
   `figures.py:210-233`. Server-reaching scans with no prediction can't be
   plotted. They are counted in their own column instead (`report.py:246`).
8. **Headline numbers have a bootstrap 95% interval and `n`, and a re-run gives
   the same interval — MET, with a caveat.** All four headline numbers have an
   interval and `n` (`report.py:101-102, 166-167, 205-206, 243`), and the seed
   is fixed. However, the input row order isn't fixed (S2).
9. **A condition with no scans for a measure reads "no data" in the findings
   and its figure panel — MET.** See `report.py:29-42`, the `None` handling in
   each section, and `figures.py:44-51`. A window with zero scans at all is not
   listed (S3), and the round-trip figure leaves out an empty condition without
   a note (N2).
10. **No labelled scans: reports "no data" and exits cleanly — MET.**
    `report.py:291-292`; tested at `test_evaluate.py:197` and
    `test_report.py:87`.
11. **Four-panel boundary figure with one panel per budget, verdicts agreeing
    with the existing figure — MET on code.** `boundary_plot.py` and the
    experiment logic are byte-identical to the source apart from imports and
    the docstring note. The command hasn't been run against the real
    predictions.
12. **36-cell grid with one verdict per cell matching `findings/birds.md` —
    MET on code.** `budget_experiment.py:452-469` and `grid_plot.py:41-48`.
    Tested at `test_budget_experiment.py` (`test_verdict_grid_has_one_entry_per_cell_matching_its_interval`).
    The grid's "cascade worse" class corresponds to the birds.md wording "not
    useful (cascade is worse)". See N1 on the label.
13. **Nothing under `training/birds/`, and the restored pieces are tested —
    MET.** The directory is absent. Tests are in `training/tests/analysis/birds/`.
14. **No database, server or migration is started, stopped or changed — MET.**
    The only database access is `read_scans` (a SELECT) and `read_predictions`.
    The tests use only the ephemeral `postgres_engine`.

## Scope

The diff matches the plan's Files Changed table. Nothing falls outside it.
`findings/birds.md` only gains:

- the restored-code note
- the new regenerate command
- the grid link

No result numbers changed.

## Blockers

None.

## Suggestions

#### S1 — Accuracy-cost sample is not limited to "other path on" scans

- **File:** `training/analysis/live/metrics.py:200-206`
- **Issue:** The filter is "sample with non-null `phone_found`, `server_found`
  and `known_objects`". The phone always runs, so a server-path sample always
  passes, whether "also run the other path" was on or off
  (`detectionScanRecord.ts:146-154`). Phone and phone_kept samples pass only
  when the toggle was on. If any sample scans are taken with the toggle off,
  the set leans toward server-path scans. Those add known objects but give up
  nothing, so accuracy given up is biased low, silently.
- **Fix:** Count phone and phone_kept sample scans that are missing
  `server_found` for a reason other than `server_failed`. Report that count in
  the accuracy section, as "samples without the other path". Also state in the
  section text that samples must be scanned with the toggle on. A non-zero
  count then flags the bias. Add a metrics test with one toggle-off phone
  sample.
- **Decision:** Accepted — addressed in "Address S1–S4 and N2–N5: live evaluation review fixes"

#### S2 — Row order from the database is unspecified, so intervals and condition order may drift

- **File:** `training/analysis/live/records.py:8`
- **Issue:** `select(DetectionScan)` has no `ORDER BY`. Two things depend on
  row order:
  - `bootstrap_ci` resamples by index, so the same scans in a different order
    give different intervals (`metrics.py:53-55`).
  - Condition order follows first appearance (`metrics.py:70, 330`).

  Postgres doesn't guarantee heap order. That undermines "re-running gives the
  same numbers".
- **Fix:** Add `.order_by(DetectionScan.recorded_at, DetectionScan.id)` in
  `read_scans`. Add a metrics test that shuffles the frame and gets the same
  interval after sorting.
- **Decision:** Accepted — addressed in "Address S1–S4 and N2–N5: live evaluation review fixes"

#### S3 — A window with no scans disappears from the result tables and figures

- **File:** `training/analysis/live/metrics.py:68-72`, `metrics.py:330`
- **Issue:** Conditions come from the labels present in the frame. A window
  that caught no scans (for example, the hotspot leg failed) is listed in the
  windows table but has no row in any result table or figure. The spec says "a
  condition ... with no qualifying scans is reported as 'no data'".
- **Fix:** Pass the window labels, in file order, to `compute_metrics` and use
  them for `conditions` and `_groups`. Empty groups then flow through the
  existing `None` / "no data" paths. This also gives a stable condition order
  (see S2).
- **Decision:** Accepted — addressed in "Address S1–S4 and N2–N5: live evaluation review fixes"

#### S4 — Compute-saved definition is narrower than the spec wording, and undocumented

- **File:** `training/analysis/live/metrics.py:244-266`, `training/analysis/live/report.py:212-227`
- **Issue:** Two parts of this metric don't match the spec:
  - **Avoided calls.** Only `path == 'phone'` counts. Phone_kept scans with
    reason `over_budget` or `no_estimate` also never called the server. Under
    the spec's baseline ("compared with sending every scan to the server") they
    are saved GPU time and uploads too.
  - **Per-condition median.** Per-condition rows multiply by that condition's
    median server compute, while the spec says the median is "measured in the
    same session". A condition with no server compute then reads "no data" even
    though the session has a median.
- **Fix:** Use the overall (session) median for every row. Either count
  non-`server_failed` phone_kept scans as avoided, or keep the plan's
  definition. If you keep it, add one sentence under "Server work saved" saying
  that avoided calls are confident phone answers only.
- **Decision:** Accepted — addressed in "Address S1–S4 and N2–N5: live evaluation review fixes"

#### S5 — `RECORD_COMMAND` error text points at a removed command

- **File:** `training/analysis/birds/budget_experiment.py:61`, `training/analysis/birds/records.py:21`
- **Issue:** Both constants still say `python -m birds.evaluation.predictions`,
  which no longer exists. A user who hits the "no stored predictions" or
  "different photos" error is sent to a dead command.
- **Fix:** Change both strings to something true, for example "the predictions
  are recorded by the removed bird code (git `52c0cb4~1`), see
  findings/birds.md". The test at `test_budget_experiment.py:288` asserts the
  constant by name, so it follows automatically.
- **Decision:** Accepted — addressed in "Address S5 and N1: bird error text and grid legend"

## Nitpicks

#### N1 — Grid legend says "cascade worse" where birds.md says "not useful"

- **File:** `training/analysis/birds/grid_plot.py:28-30`
- **Issue:** `findings/birds.md` says "all 72 are 'not useful'". It gives
  "cascade is worse" only as a parenthetical. A reader of the figure sees three
  verdicts where the text says one.
- **Fix:** Change the `CASCADE_WORSE` value to `"not useful (cascade worse)"`
  and the `NOT_USEFUL` value to `"not useful"`. Keep the three colours.
- **Decision:** Accepted — addressed in "Address S5 and N1: bird error text and grid legend"

#### N2 — Round-trip figure drops an empty condition without a note

- **File:** `training/analysis/live/figures.py:218-221`
- **Issue:** A condition with no predicted-and-measured scans is skipped, so it
  is missing from the legend. The other figures mark these groups "no data".
- **Fix:** Add a legend-only entry such as `"<condition>: no data"` for each
  skipped condition.
- **Decision:** Accepted — addressed in "Address S1–S4 and N2–N5: live evaluation review fixes"

#### N3 — Median server compute has no sample count

- **File:** `training/analysis/live/report.py:207`
- **Issue:** The spec says "every number shows the count of scans it is
  computed from". The median server compute, which drives GPU saved, is shown
  without the number of scans that had `server_compute_ms`.
- **Fix:** Add a `compute_n` field to `ComputeSaved` and render it as
  `"x.x ms (n=k)"`.
- **Decision:** Accepted — addressed in "Address S1–S4 and N2–N5: live evaluation review fixes"

#### N4 — `run` tests live in the report test module

- **File:** `training/tests/analysis/live/test_report.py:87-130`
- **Issue:** Three tests exercise `evaluate.run`, and they duplicate cases in
  `test_evaluate.py`. The guidelines say tests mirror their source module.
- **Fix:** Move them into `test_evaluate.py`, or drop the ones it already
  covers.
- **Decision:** Accepted — addressed in "Address S1–S4 and N2–N5: live evaluation review fixes"

#### N5 — A window labelled "overall" collides with the overall key

- **File:** `training/analysis/live/windows.py:380`
- **Issue:** The label `"overall"` (or an empty label) is accepted. The
  overall group would then overwrite that condition's metrics in
  `metrics._groups`.
- **Fix:** Add an empty label or `"overall"` to the per-row problems in
  `load_windows`.
- **Decision:** Accepted — addressed in "Address S1–S4 and N2–N5: live evaluation review fixes"

## Tests

- **Coverage.** There are 74 tests under `training/tests/analysis/`:
  - **Birds.** The 34 restored tests keep their original assertions. New tests
    cover the grid and verdicts: 36 cells, the three-way classification, and
    the case where offload fits but escalation doesn't.
  - **Live.**
    - windows: boundaries, exclusion, errors that name every row, a
      header-only file
    - metrics: hand-built frames, bootstrap determinism, the interval
      containing the estimate
    - records on real ephemeral Postgres
    - figures, including the empty-group and empty-frame cases
    - report: "no data", links, determinism
    - end-to-end `run`: counts, PNGs, byte-identical re-run, bad windows
      leaving the directory empty, empty table
- **Gaps:**
  - Nothing exercises mixed toggle-on and toggle-off sample scans (S1).
  - The byte-identical re-run test reads rows from a freshly inserted table,
    so it can't detect the row-order dependence (S2).
  - `main()`'s windows-before-`get_engine` ordering isn't tested directly. The
    same ordering in `run()` is tested.
  - PNG output is checked for existence and size only, not for identical bytes
    across runs. That is acceptable at the prototype bar.
- **Speed.** The tests pass `resamples=300` to keep runtime down (5.9 s total).
  The production default is 10,000. The two share one code path, so this is
  fine.

## Recommended Decisions

- **S1** — Accept — A silent bias in the headline "accuracy given up" number is exactly the kind of research-output corruption the testing bar targets; reporting the excluded-sample count is cheap.
- **S2** — Accept — One `order_by` makes the spec's determinism promise hold against real Postgres, not only the fresh test table.
- **S3** — Accept — The spec explicitly requires empty conditions to read "no data"; deriving conditions from the windows is a small change that also fixes ordering.
- **S4** — Accept — Use the session median per the spec wording and state the avoided-call definition in the findings; whether to count phone_kept is the user's call, but documenting it is required either way.
- **S5** — Accept — Two string edits stop the error message from pointing at a command that no longer exists.
- **N1** — Accept — Aligns the figure with the text it illustrates in `findings/birds.md`, avoiding a visible inconsistency in the A8 report.
- **N2** — Accept — Trivial, and keeps "no data" handling consistent across all five figures.
- **N3** — Accept — Small dataclass field; satisfies "every number shows its count".
- **N4** — Decline — Pure test organisation with duplicate coverage; not worth churn this close to the deadline.
- **N5** — Decline — The user writes the windows file by hand; the collision is unlikely and harmless to guard against later.
