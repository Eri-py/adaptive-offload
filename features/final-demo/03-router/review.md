# Review — Scan: The Router

## Verdict

The implementation does what spec 03 asks: the decision is a pure, deterministic,
budget-only comparison made from cached state before either model runs
(`app/services/routingRule.ts:19`, `app/hooks/useScan.ts:332-350`), exactly one path
produces the answer, a failed offload falls back without the device path ever
escalating, the rejected path runs only after the answer is in state and cannot touch
the reported cost, and every scan posts one paired decision-and-outcome record that is
either confirmed or reported dropped. The server side is the strongest part of the diff:
the record endpoint is deliberately not best-effort, and the mapping, the 422 path, the
5xx-on-insert-failure path and a three-scenario round trip through real ephemeral
Postgres are all tested. All four gates I can run without infrastructure are clean
(`app` tsc, `server` ruff/mypy, `database` ruff/mypy).

One finding rises to a blocker, and it is a spec-level contradiction rather than a
coding mistake: `decideRoute` checks "no estimate" before "no budget", so selecting
**None** while no estimate exists routes the scan **on device** (B1). That contradicts
the Deciding criterion "Given the user selects no budget, when the user scans, then the
scan is offloaded" — which matters because **None** is how an always-offload baseline run
would be collected. The plan did fix this ordering, so amending the spec is a legitimate
alternative to changing the rule; what is not acceptable is leaving the two readings
unresolved before data collection starts.

On the three items raised for independent assessment: (1) the fallback record semantics
are a real misreading risk but not a corruption — the data is complete and recoverable
via `fell_back_to_local`, and the model docstring already says `chosen_latency_ms` is
"the path that produced the shown result"; it just never says `chosen_path` can disagree
with it, and says nothing about `chosen_predicted_*` (S1). (2) The estimate-provenance
wording matters more than it looks, not in the UI but in the record: nothing anywhere
distinguishes an estimate built from real round trips from one built from probes plus a
127 ms constant, so a live-vs-simulated discrepancy cannot be attributed. Migration 0006
is still unapplied, which makes fixing that free right now and expensive later (S3).
(3) The decision is genuinely off the critical path — `getEstimate` is synchronous by
type, reads two refs, and `useNetworkMonitor` exposes nothing awaitable; the only `await`
after the decision is a deliberate paint yield whose own cost is excluded from the
measured path (S6).

## Acceptance Criteria

Everything below is verified by reading the code, the diff and the static gates. Nothing
here was run on a phone, and no server or database was started; criteria whose real proof
is a device run are marked "(device run still required)".

### Deciding

- **Prediction within budget → offloaded, no on-device inference for the answer** —
  MET. `routingRule.ts:27` returns `offload` on `<=`; `useScan.ts:350` runs exactly one
  path via `runPath`, and nothing else calls `runLocalPath` unless the offload failed.
- **Prediction exceeds budget → on device, nothing sent for the answer** — MET.
  `routingRule.ts:29`; `useScan.ts:181-183`.
- **Same budget and same cached estimate → same decision** — MET. `decideRoute` is pure
  and imports nothing (`routingRule.ts:1`). Not covered by a test runner (accepted
  deviation; see Tests).
- **No budget selected → offloaded** — **NOT MET** in the no-estimate case. See B1.
  MET whenever any sample exists.
- **Budget below the on-device cost and an offload that does not fit → runs on device,
  answers, record shows the budget was missed** — MET. `routingRule.ts:26-29`,
  `useScan.ts:378-379` (`budget_met` false), and the UI states it explicitly
  (`ScanScreen.tsx:158-160`).
- **Decision names the predicted latency, the budget and the estimate's age** — MET.
  `ScanScreen.tsx:285-301` → `DecisionCard`.
- **Only the chosen path is shown as running** — MET. `other` stays `idle` until after
  the answer (`useScan.ts:388-389`), and the chosen card's footer says the other path is
  not running (`ScanScreen.tsx:315-320`).

### The monitor

- **Estimate and age shown after the launch reading, before any scan** — MET (device run
  still required). `useNetworkMonitor.ts:89` probes once at start; `ScanScreen.tsx:333`
  renders it.
- **A completed offload is reflected in the next decision** — MET.
  `useScan.ts:352` feeds only a chosen, completed offload; `getEstimate` recomputes from
  the ref.
- **A run of on-device scans is refreshed by the monitor with no scan waiting** — MET
  (device run still required). `useNetworkMonitor.ts:90-93`; the decision never awaits it.
- **An estimate older than one probe interval still decides immediately** — MET. The
  staleness flag is informational only and the rule ignores it.
- **No probe causes the server to run its model** — MET. The probe is `checkHealth()`
  (`useNetworkMonitor.ts:65`) and `GET /health` reads state only
  (`server/api/controller/health.py:14-16`) — no model call, no tensor.
- **No estimate at all → on device, and the record states there was none** — MET.
  `predicted_offload_ms` null, `estimate_age_ms` null, `estimate_samples` 0
  (`useScan.ts:246-249`); documented at `database/common/models.py:190-191`.

### Running and failing

- **Unresponsive server → the scan ends itself, falls back, shows an answer** — MET
  (device run still required). 5 s `AbortController` timeout
  (`app/services/offloadClient.ts:84-87`), fallback at `useScan.ts:357-366`.
- **Fallback shows the on-device run's own time and the total waited, distinguishably** —
  MET. Fallback card carries `latencyCaption: 'local run alone'`
  (`ScanScreen.tsx:313`); the decision card adds a separate "You waited" row
  (`ScanScreen.tsx:294-300`).
- **Fallback record shows the decision, why the offload failed, and the total waited** —
  MET, with the labelling caveat in S1. `chosen_path='offload'`, `offload_failed`,
  `fell_back_to_local`, `failure_reason`, `total_waited_ms` (`useScan.ts:237-256`).
- **Routed to the server → the on-device model is not run for the answer** — MET.
- **On-device failure is reported as failed and nothing is sent to rescue it** — MET.
  There is no escalation branch anywhere in `useScan`; the only `classifyImage` calls are
  the chosen offload and the explicit counterfactual. The record POST is a log write, not
  a rescue.

### The rejected path

- **Off → only the chosen path ran and the record holds only its result** — MET.
  `other_path_recorded` false, all `other_*` null (`useScan.ts:265-271`).
- **On → the chosen result appeared first, the rejected path ran afterwards** — MET.
  The answer is patched into state at `useScan.ts:382`, then a paint yield, then the
  rejected run (`useScan.ts:395-397`).
- **On → the rejected path's time is excluded from the reported cost** — MET.
  `totalWaitedMs` and `budgetMet` are both fixed before the rejected path starts
  (`useScan.ts:370-379`).
- **On, species known → names which path won on latency and which on accuracy** — MET.
  `judgeDecision` (`useScan.ts:198-220`) → `VerdictCard`.
- **On, rejected path better → the answer shown is still the chosen path's** — MET. The
  verdict writes only `state.verdict`; the answer is rendered from `chosen`/`fallback`
  (`ScanScreen.tsx:303-313`).

### The record

- **Record holds budget, prediction, age or absence, payload size, chosen path, the paths
  that ran, realized latencies, predictions with confidence, total waited** — MET.
  `useScan.ts:245-278`; "which paths ran" is derivable rather than a column of its own
  (`fell_back_to_local` + `other_path_recorded`), which is adequate but is part of what
  S1/S2 ask to document.
- **Known species → states whether each result that ran was correct** — MET.
  `chosen_correct`, `other_correct` via `isCorrect` (`useScan.ts:192-195`).
- **Sent after the result was shown, and the cost excludes sending it** — MET. The POST
  is issued after the `settled` patch and `totalWaitedMs` is already frozen; see N1 for
  the one-tick ordering nitpick.
- **Server unreachable → answer shown, record reported not sent** — MET.
  `postScanRecord` never throws (`scanRecordClient.ts:49-66`) and the UI shows
  "not sent" plus the reason (`ScanScreen.tsx:476-478`).
- **Routed offload record carries the server's log id and joins** — MET.
  `classify_request_id` is set only for a chosen, completed offload
  (`useScan.ts:277`); the id now comes from `log_classify_request`
  (`server/api/services/classification/request_log.py:80`) and the join is asserted in
  `server/tests/test_integration_classify.py:52`.
- **Schema change not applied → the scan still answers and reports the record not sent** —
  MET. A failed insert propagates (`server/api/services/scans/record.py:38-45`), the
  controller lets it 500 (`server/api/controller/scans.py:19`), and a non-2xx becomes an
  `http` failure the app reports as dropped. Covered by
  `server/tests/services/scans/test_record.py:41` and
  `server/tests/controller/test_scans.py:53`.
- **Changed probe interval is used on the next run without rebuilding** — PARTIAL.
  `readRouterConfig` genuinely reads the file at runtime
  (`app/services/routerConfig.ts:46`), but nothing in the app or on the device can create
  `router-config.json`: there is no writer, no UI, and no `UIFileSharingEnabled` in
  `app/app.json`, unlike the server address which has both a writer and a text field. See
  S5.

## Scope

The diff matches the plan's Files Changed table exactly — every added, edited and deleted
path is listed there, and the three spec-02 components are gone with no stale references
(`grep` for `PathResultCard|ScanSummaryCard|SourceSelector` across `app/` is empty).

Outside the table, and accounted for:

- `server/tests/conftest.py` — adds a stub `get_scan_recorder` override so no test can
  write to a real database through `POST /scans`. Recorded in `progress.md` and clearly
  right; it mirrors the existing classify-logger guard.
- `ui-mocks/final-demo-router.html` — the signed-off mockup itself, referenced by the
  spec.
- `features/final-demo/03-router/*` — workflow artifacts, not reviewed as feature code.

No scope drift: no cascade or escalation path, no learned component, no frame-content
feature, no device/thermal/battery input, no on-device prediction, no record queue or
retry, no scan history. The two recorded deviations hold: no sticky nav bar (the large
title scrolls, `ScanScreen.tsx:327`) and light-mode only (`tokens.ts:3-4`).

## Blockers

#### B1 — "No budget" routes on device when no estimate exists yet

- **File:** `app/services/routingRule.ts:24`
- **Issue:** The `no_estimate` check precedes the `no_budget` check, so with **None**
  selected and no sample yet (the first moments after launch, or any session where the
  server has never answered a probe) the scan runs on device. The spec's Deciding
  criterion says a no-budget scan is offloaded, and "no budget" is how an always-offload
  baseline run would be collected; the record is honest about it
  (`chosen_path='local'`, `budget_ms=null`), so nothing is corrupted, but a baseline set
  can silently contain local scans.
- **Fix:** Swap the two checks so `budgetMs === null` returns `offload` first — with no
  budget nothing can fail to fit, and the `no_estimate` rule exists only to stop the app
  *claiming* a fit. A failed offload then falls back as designed. If the intended
  behaviour really is "no estimate wins", amend the spec's Deciding criterion and say so
  in a comment at `routingRule.ts:24` instead.
- **Decision:** Accepted — addressed in "Address B1: test no_budget before no_estimate"

## Suggestions

#### S1 — `ScanRecord`'s docstring never says `chosen_path` can disagree with the `chosen_*` result

- **File:** `database/common/models.py:181`
- **Issue:** After a fallback, `chosen_path` stays `"offload"` while
  `chosen_predicted_*`, `chosen_latency_ms`, `chosen_model_ms` and `chosen_correct` hold
  the **on-device** run (`app/hooks/useScan.ts:240-241`). The docstring's
  "the path that produced the shown result" half-covers the latency and covers nothing
  else, and the contract docstring (`server/api/contracts/scans.py:7`) says even less.
  `AVG(chosen_latency_ms) WHERE chosen_path='offload'` therefore mixes local fallback
  runs into an offload figure, and that query is exactly the one the final report's
  live-evaluation numbers come from. The data is complete and recoverable, so this is a
  misreading risk rather than corruption — but a wrong number produced this way is
  silent.
- **Fix:** Add one sentence to both docstrings: when `fell_back_to_local` is true, every
  `chosen_*` measurement and prediction describes the on-device fallback, while
  `chosen_path` records the decision; offload-path analysis must filter
  `AND NOT fell_back_to_local`.
- **Decision:** Accepted — addressed in "Address S1-S4, N3: record the estimate's provenance and document the dataset"

#### S2 — `offload_attempted` describes the decision only, so a counterfactual offload is invisible in it

- **File:** `database/common/models.py:207`
- **Issue:** When the router chose local and the rejected-path toggle was on, a real
  `POST /classify` was made, yet `offload_attempted` is false (`useScan.ts:237`).
  Counting server requests from that column undercounts. It is derivable from
  `other_path_recorded` + `chosen_path`, but nothing says so.
- **Fix:** One line in the docstring: `offload_attempted` describes the chosen path;
  a counterfactual offload shows up as `chosen_path='local'` with `other_path_recorded`
  true.
- **Decision:** Accepted — addressed in "Address S1-S4, N3: record the estimate's provenance and document the dataset"

#### S3 — Nothing records whether an estimate came from round trips or from probes plus a constant

- **File:** `app/services/networkEstimate.ts:13`
- **Issue:** `NetworkEstimate` exposes only `sampleCount`, so the UI falls back to
  "N recent measurements" (`ScanScreen.tsx:64-67`, where the mockup said
  "3 round trips + probe") and — the part that actually matters — the record stores only
  `estimate_samples`. After a run of on-device scans every sample is a probe, and the
  prediction is then health-RTT plus a fixed 127 ms allowance derived from a single
  measurement (`routerConfig.ts:5-7`). If the live numbers diverge from the simulation,
  no stored column can tell whether the allowance was the cause. **Migration 0006 has
  not been applied yet, so adding columns is free now and needs a second migration
  later.**
- **Fix:** Return `offloadSamples` and `probeSamples` from `estimateOffloadLatency`, show
  them in the estimate card's "From" row, and add the two counts (or just
  `estimate_probe_samples`) to `ScanRecord`, `ScanRecordRequest` and migration `0006`
  before it is applied. Consider storing the allowance in force alongside them.
- **Decision:** Accepted — addressed in "Address S1-S4, N3: record the estimate's provenance and document the dataset"

#### S4 — `chosen_path` and `photo_source` accept any string at the dataset's front door

- **File:** `server/api/contracts/scans.py:19`
- **Issue:** Both are plain `str`, so a client typo (`"offlaod"`) stores silently with a
  200 and splits a `GROUP BY` in the analysis. The endpoint is the only gate the research
  table has, and the app already has a `RoutePath` union to match.
- **Fix:** `chosen_path: Literal["local", "offload"]` and
  `photo_source: Literal["camera", "library", "sample"]` in the contract. Pydantic then
  rejects a bad value as 422 and the app reports the record dropped — loud, not silent.
  Leave the columns as `String` (no enum columns, per the plan).
- **Decision:** Accepted — addressed in "Address S1-S4, N3: record the estimate's provenance and document the dataset"

#### S5 — `router-config.json` can be read but not written, so the probe interval is not changeable in practice

- **File:** `app/services/routerConfig.ts:46`
- **Issue:** The reader mirrors `serverConfig.ts`, but `serverConfig` also has
  `writeServerUrl` and a text field in the Server section; the router config has neither,
  and `app/app.json` sets no `UIFileSharingEnabled`. The spec asks for these values to be
  changeable "as the server address already is", and the acceptance criterion is the
  probe interval changing between runs. Today that requires reaching into the app
  container from Xcode, which nothing documents.
- **Fix:** Cheapest honest option: two rows in the Server section that write
  `router-config.json` with a `writeRouterConfig` alongside the existing writer.
  Otherwise document the container route in `app/README.md` during `refreshDocs` and mark
  the criterion as met by that procedure.
- **Decision:** Accepted — addressed in "Address S5, S7: make the probe settings editable and record the warming leak"

#### S6 — `total_waited_ms` excludes the paint yield the user really waits through

- **File:** `app/hooks/useScan.ts:346`
- **Issue:** A local-chosen scan yields a frame before the timed run so the decision card
  can paint, and the timer starts after the yield (`useScan.ts:349`); the same happens
  before a fallback (`useScan.ts:360`). The ~16-33 ms of that yield is real wait that is
  not in `total_waited_ms`, and `budget_met` is computed from `total_waited_ms`
  (`useScan.ts:378-379`), so a 90 ms local run at a 100 ms budget can record
  `budget_met=true` for a scan the user waited ~110 ms for. Per-path latencies stay
  comparable (neither path's own measurement includes it), so this only affects the
  user-visible-wait column — which is the one the column name promises.
- **Fix:** Either state the exclusion in the `total_waited_ms` docstring
  (`database/common/models.py:184-186`) alongside the existing preparation exclusion, or
  measure the wait from the moment the decision is fixed and keep the per-path latency
  separate. Documenting is enough at this bar.
- **Decision:** Accepted — addressed in "Address S6, S8, N1, N2, N5, N8: make the decision card and the probe path honest"

#### S7 — A counterfactual offload warms the server the next real offload will be timed against

- **File:** `app/hooks/useScan.ts:396`
- **Issue:** The counterfactual correctly does not feed the monitor (`useScan.ts:352`
  fires only for a chosen offload), which is what keeps the toggle out of the decision —
  confirmed and right. But it still runs the server's model, and the probe is `/health`
  precisely because "the server's compute cost depends on how recently it last ran the
  model". So with the toggle on, each scan leaves the server warmer for the next one, and
  that affects the chosen path's measured cost on the following scan — an informational
  firewall with a physical leak around it.
- **Fix:** No code change needed. Record it in `findings/birds.md` with the live
  evaluation, and keep eval-mode scans out of the headline comparison (or analyse them
  separately) by filtering `other_path_recorded`. The toggle defaulting to off already
  protects the demo path.
- **Decision:** Accepted — addressed in "Address S5, S7: make the probe settings editable and record the warming leak"

#### S8 — The settled decision card drops the mockup's prediction-error line

- **File:** `app/screens/ScanScreen.tsx:148`
- **Issue:** The signed-off mock's settled state reads "13 ms over the prediction, 39 ms
  under the budget. An optimistic estimate shows here rather than hiding"
  (`ui-mocks/final-demo-router.html:571`), and orders the rows Predicted / Actual /
  Budget. The built card repeats the pre-decision sentence and orders rows Predicted /
  Budget / Estimate age / Actual. Both numbers are on screen, so nothing is hidden, but
  the one line that makes prediction error legible at a glance — the whole point of the
  research knob — is gone, and this deviation is not among the two the plan recorded.
- **Fix:** In `decisionOutcome`, when the answer is in and a prediction existed, report
  `totalWaitedMs - predictedOffloadMs` and the budget margin, as the mock does. Keeping
  the extra age row is an improvement worth keeping.
- **Decision:** Accepted — addressed in "Address S6, S8, N1, N2, N5, N8: make the decision card and the probe path honest"

#### S9 — A failing server never degrades the estimate, so the router keeps paying the timeout

- **File:** `app/hooks/useNetworkMonitor.ts:67`
- **Issue:** Failed probes and failed offloads add no sample (correctly — the spec feeds
  the estimate from completed round trips and probes only). The consequence is that when
  the server dies mid-session the last good prediction stays cached and keeps winning the
  comparison, so every subsequent scan spends 5 s timing out before falling back, with
  `budget_met=false` each time. In spec, but worth knowing before a live demo.
- **Fix:** Leave the rule alone — making reachability an input to the decision would add
  a non-budget input the spec deliberately excludes. Note it in the demo script, and rely
  on the Server section's "unreachable" tag, which is already refreshed after a failed
  offload (`ScanScreen.tsx:224-226`).
- **Decision:** Declined — Correct as specified; making reachability an input would add a non-budget input the spec excludes. Note it in the demo script instead.

## Nitpicks

#### N1 — The record POST is dispatched in the same tick as the answered/settled patches

- **File:** `app/hooks/useScan.ts:403`
- **Issue:** With the toggle off there is no yield between `patch({phase:'answered'})`
  and `postScanRecord`, so "sent only after the user's answer is on screen" rests on
  React flushing before the first `await` inside the client rather than on anything
  explicit. The scan's cost is unaffected either way.
- **Fix:** `await afterPaint()` before `buildRecord`, matching the pattern already used
  at `useScan.ts:346` and `:360`.
- **Decision:** Accepted — addressed in "Address S6, S8, N1, N2, N5, N8: make the decision card and the probe path honest"

#### N2 — An unknown budget label silently becomes "no budget"

- **File:** `app/screens/ScanScreen.tsx:265`
- **Issue:** `BUDGET_PRESETS.find(...)?.budgetMs ?? null` gives `null` both for the
  **None** preset and for a label that no longer exists, and `null` means
  "offload everything". Harmless today (the default label is a preset), but it turns a
  config edit into a routing change.
- **Fix:** Hold the selected preset's index or the `BudgetPreset` object in state instead
  of its label.
- **Decision:** Accepted — addressed in "Address S6, S8, N1, N2, N5, N8: make the decision card and the probe path honest"

#### N3 — `NetworkEstimate.stale` is computed and never read

- **File:** `app/services/networkEstimate.ts:20`
- **Issue:** Nothing consumes `stale` (grep finds only its definition and assignment).
  The rule correctly ignores it, so it is dead state that invites a future reader to
  think staleness gates something.
- **Fix:** Either drop it, or use it in the estimate card to mark an estimate older than
  one probe interval — which would also serve the "inputs inspectable before scanning"
  requirement.
- **Decision:** Accepted — addressed in "Address S1-S4, N3: record the estimate's provenance and document the dataset"

#### N4 — A superseded scan still posts its record, but a drop is never reported

- **File:** `app/hooks/useScan.ts:418`
- **Issue:** `buildRecord`/`postScanRecord` run unguarded by `isCurrent()` (right: the
  scan did happen and its row should be kept), but the result patch is dropped, so if
  that record fails to send the app never says it was dropped. Only reachable by picking
  a new photo or scanning again while a record is in flight.
- **Fix:** Keep sending unguarded; surface a dropped stale record as a persistent notice
  outside the per-scan state, or accept and note it.
- **Decision:** Declined — Only reachable by scanning again during the record post, and the row is still written; not worth extra state.

#### N5 — Two independent `/health` callers, and the health hook's round trip is thrown away

- **File:** `app/hooks/useServerHealth.ts:28`
- **Issue:** On launch both `useServerHealth` and the monitor hit `/health`, and the
  health hook's measured round trip — a perfectly good probe sample — is not contributed
  to the estimate, so the first scan may still find no estimate (which is also B1's
  trigger).
- **Fix:** Have `ScanScreen` pass successful health round trips to `monitor.recordOffload`'s
  probe equivalent (a `recordProbe`), or have `useServerHealth` read the monitor's last
  sample instead of probing separately.
- **Decision:** Accepted — addressed in "Address S6, S8, N1, N2, N5, N8: make the decision card and the probe path honest"

#### N6 — Two new comments run slightly over the ~100-char guideline

- **File:** `app/hooks/useScan.ts:86`
- **Issue:** 103 and 101 characters (`useScan.ts:86` and `:369`) against the Comments
  rule's "under ~100 chars".
- **Fix:** Trim a few words, or leave them — the guideline's "~" covers 101-103.
- **Decision:** Declined — "~100 chars" absorbs 101-103; rewrapping is churn.

#### N7 — The screen carries its own presenter layer

- **File:** `app/screens/ScanScreen.tsx:52`
- **Issue:** `toOutcome`, `decisionIntent`, `decisionOutcome`, `decisionTag` and five
  formatters sit in the 567-line screen file. They are pure view mapping, so this is
  within "one file, one concern", but it is the only place in `app/` where a screen holds
  this much logic.
- **Fix:** Leave it unless the screen grows again; a `screens/scanPresenter.ts` is the
  obvious split if it does.
- **Decision:** Declined — Within the guidelines; split only if the screen grows again.

#### N8 — Hardcoded scrim colour in the screen's styles

- **File:** `app/screens/ScanScreen.tsx:542`
- **Issue:** `backgroundColor: 'rgba(0, 0, 0, 0.55)'` for the photo pills is the only
  literal colour left in the new UI; it matches the mock
  (`ui-mocks/final-demo-router.html:377`) but the plan's success criterion was that
  colours come from `tokens.ts`.
- **Fix:** Add `scrim: 'rgba(0, 0, 0, 0.55)'` to `colors` and reference it.
- **Decision:** Accepted — addressed in "Address S6, S8, N1, N2, N5, N8: make the decision card and the probe path honest"

## Tests

**Server and database.** Well covered and the right things are covered. New:
`server/tests/services/scans/test_record.py` (one row written, id returned, tz-aware
timestamp, and a dropped-table case asserting `ProgrammingError` propagates — the
not-best-effort contract made explicit), `server/tests/controller/test_scans.py` (200 +
id, the parsed record reaching the service, three parametrized 422s, and a raising
recorder producing a 500 rather than a 200), and `server/tests/test_integration_scans.py`
(three scenarios — offload with a `classify_request_id`, local with no estimate, fallback
with `total_waited_ms > chosen_latency_ms` — each round-tripped field by field through
real ephemeral Postgres). The classify-side changes extend existing tests rather than
adding new ones, including the join assertion `body["request_id"] == row.id` and the
null-id-when-database-unreachable case. Using the ephemeral Postgres fixture instead of a
SQLite stand-in is correct per the repo rules, and the new `conftest.py` stub keeps any
test from reaching the real database through the new endpoint. I did not run pytest:
that needs the Postgres instance, which I must not start. `ruff`/`mypy` are clean for
both `server/` and `database/`, and `app` `tsc --noEmit` is clean.

**The app has no test runner, by the user's explicit decision**, and I am not filing that
as a blocker. Two specific gaps are worth naming anyway, because they are the pieces
whose untested state is genuinely load-bearing:

- `decideRoute` is four branches and would be four assertions. B1 is exactly the kind of
  branch-ordering mistake a three-line test table would have caught, and the research
  claim rests on this function. If any app test ever gets written, this is the one.
- `estimateOffloadLatency` mixes two sample kinds with a constant allowance and a bounded
  window. The arithmetic is simple, but it is the input to every decision and S3 notes
  that its provenance is not recoverable from the record either, so an error here would
  be invisible in the dataset rather than loud.

Both modules are genuinely pure and import nothing (verified), so a runner can be added
later without restructuring, as the plan promised.

**Not verifiable without a device:** the launch probe landing before the first scan, the
timer stopping on background, the paint ordering of decision → answer → counterfactual,
real fallback timing, and that the record arrives only after the answer is visible. The
migration is unapplied by design, so the end-to-end "record refused until 0006 is
applied" behaviour is proved by unit tests rather than observed.

## Recommended Decisions

- **B1** — Accept — The criterion is unambiguous as written, the no-budget preset is how
  an always-offload baseline would be collected, and the fix is a two-line swap plus a
  comment; if you prefer the current behaviour, accept the spec amendment half instead.
- **S1** — Accept — One sentence in two docstrings, and it is the sentence standing
  between a reader and a contaminated offload-latency figure in the final report.
- **S2** — Accept — Same docstring edit, same reader, negligible cost.
- **S3** — Accept — Provenance is the one input to the decision that the record cannot
  reconstruct, and `0006` being unapplied makes the column free today and a second
  migration tomorrow.
- **S4** — Accept — Two `Literal`s turn a silent dataset split into a 422 the app already
  reports as dropped.
- **S5** — Accept — As it stands the configuration criterion is only met through an
  undocumented Xcode step; either add the two rows or write the step down during
  `refreshDocs`.
- **S6** — Accept — Documentation only: say that `total_waited_ms` excludes the pre-run
  paint yield, as it already says it excludes preparation.
- **S7** — Accept — No code change; record the warming effect with the live evaluation and
  keep eval-mode scans out of the headline comparison.
- **S8** — Accept — The mock's prediction-error line is cheap to restore and is the most
  research-legible sentence on the screen.
- **S9** — Decline — Correct as specified; making reachability an input would add a
  non-budget input the spec excludes. Note it in the demo script instead.
- **N1** — Accept — One line, and it makes an acceptance criterion literally true rather
  than true by scheduling luck.
- **N2** — Accept — Cheap, and it removes a path where a config edit silently changes
  routing.
- **N3** — Accept — Use it in the estimate card rather than deleting it; it serves the
  "inputs inspectable" requirement.
- **N4** — Decline — Only reachable by scanning again during the record post, and the row
  is still written; not worth extra state.
- **N5** — Accept — Feeding the health check's round trip to the monitor is a few lines
  and removes both a duplicate request and part of B1's trigger window.
- **N6** — Decline — "~100 chars" absorbs 101-103; rewrapping is churn.
- **N7** — Decline — Within the guidelines; split only if the screen grows again.
- **N8** — Accept — One token, and it restores the plan's "no literals in components"
  criterion.
