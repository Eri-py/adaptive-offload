# Scan: The Router — Implementation Plan

## Summary

Adds the routing decision to the scan app: a background monitor keeps a cached
estimate of offload cost, a deterministic budget-only rule picks one path before
either model runs, and every scan sends a paired decision-and-outcome record to
a new server endpoint that persists it in Postgres. The scan screen is rebuilt
to the signed-off grouped-list mockup.

## Approach & Key Decisions

- **The rule and the estimate are pure functions** (`app/services/routingRule.ts`,
  `app/services/networkEstimate.ts`); the hook around them only schedules probes
  and caches samples. Deciding is a synchronous read of cached state with no
  `await` ahead of it, which is what keeps a round trip off the critical path.
  The estimate is the mean of the last five offload-equivalent samples: a
  completed offload contributes its measured round trip as-is, a `/health` probe
  contributes its round trip plus a configured allowance (default 127 ms, from
  the measured 161 ms offload against a 34 ms health check on the development
  build). `/health` is the probe because it reads state only and never runs the
  model — a probe that classified would change the server's clock state and so
  change the very cost it is meant to estimate.
- **`POST /scans` is deliberately *not* best-effort**, unlike
  `services/classification/request_log.py`, whose whole contract is to swallow
  failures. Persisting is this endpoint's only job, so a database failure
  returns an error and the app reports the record as not sent. This is also how
  an unapplied migration `0006` surfaces: the endpoint errors, the scan still
  answers.
- **`request_id` on the classify response** comes from `log_classify_request`
  returning the inserted row's id, `None` when its best-effort insert failed.
  The contract field is nullable, so classify keeps answering when the database
  is unreachable and the join to `classify_requests` is simply absent.
- **The app UI is rebuilt to the mockup's grouped-list anatomy** against a new
  shared `app/theme/tokens.ts`, light-only (`userInterfaceStyle: "light"` in
  `app.json` stays). New presentational components land before any hook changes
  so the project compiles at every task boundary; the three spec-02 components
  are deleted in the task that rewires the screen. **One deviation from the
  mockup, called out for the reviewer:** no sticky translucent nav bar — the
  large title scrolls with the content, and the mockup's status bar is device
  chrome rather than app surface.
- **Testing is asymmetric by the user's explicit decision.** The server and
  database work carries pytest coverage including an ephemeral-Postgres
  integration test (the scoped `CLAUDE.md` infrastructure exception). The app
  keeps `npx tsc --noEmit` as its whole gate and the decision rule is verified
  by demonstration. `.claude/coding-guidelines.md`'s testing bar names "the
  routing decision logic" as must-test, so this is a knowing deviation; the rule
  is kept as pure functions with no React or network imports, so a runner can
  cover it later without restructuring anything.

## Out of Scope

Carried from the spec: any cascade or escalation and any confidence threshold
governing one; any learned component in the decision; frame-content features
including scene complexity; device load, thermal, battery and energy;
predicting the on-device path's cost or weighing two predictions; queueing or
retrying records; on-device scan history, export or sharing; analysing the
collected records; release-build measurements; changes to the models, the
export, the image preparation or the bundled samples; fixing the relayed
network path; continuous or per-frame operation.

Further deferred by this plan:

- A test runner for `app/`, and therefore unit tests for the rule and the
  estimate.
- Dark mode. The mockup's dark panels stand as token documentation.
- A sticky translucent nav bar.
- `app/README.md`, which still describes the removed spike. Documentation upkeep
  belongs to `refreshDocs`.

## Dependencies and Configuration

- **No new packages** in any area.
- **Migration `0006`** creates `scan_records`. Authored here, applied by the
  user (`CLAUDE.md`: never run migrations yourself).
- **New phone-side config file** `router-config.json` in the app's document
  directory, holding the probe interval and the probe-to-offload allowance,
  read with the same pattern as `server-config.json` and with the same
  defaults-when-absent behaviour. No rebuild needed to change it.
- No firewall, port or `app.json` changes. The existing
  `NSAllowsArbitraryLoads` exception already covers the new endpoint.

## Files Changed

| Path | Action | Purpose | Why |
|------|--------|---------|-----|
| `database/common/models.py` | edit | Add the `ScanRecord` model | Shared table models are owned here, not by `server/` |
| `database/migrations/versions/0006_create_scan_records_table.py` | add | Migration matching `ScanRecord` exactly | Schema changes go through Alembic |
| `server/api/contracts/scans.py` | add | Request/response models for the record endpoint | Bodies are Pydantic contracts, never raw dicts |
| `server/api/services/scans/__init__.py` | add | Package marker | Services are grouped by domain |
| `server/api/services/scans/record.py` | add | Map the contract to a row and insert it | Business logic never sits in a handler |
| `server/api/controller/scans.py` | add | `POST /scans` | One controller module per resource |
| `server/api/dependencies/providers.py` | edit | Add the recorder provider | DI wiring lives here; tests override it |
| `server/api/core/app.py` | edit | Include the scans router | Startup wiring lives in `core/` |
| `server/api/contracts/classification.py` | edit | Add nullable `request_id` | Lets a scan record join to the server's own row |
| `server/api/services/classification/request_log.py` | edit | Return the inserted row id | The controller cannot otherwise know it |
| `server/api/controller/classification.py` | edit | Echo `request_id` in the response | Shaping the response is the handler's job |
| `server/tests/services/scans/__init__.py` | add | Package marker | Tests mirror `api/`'s structure |
| `server/tests/services/scans/test_record.py` | add | Unit-test the mapping and the failure path | Record loss would corrupt the research output |
| `server/tests/controller/test_scans.py` | add | Endpoint accepts a record, rejects a bad one | Mirrors the controller module |
| `server/tests/test_integration_scans.py` | add | End-to-end record write to ephemeral Postgres | The boundary this feature depends on |
| `server/tests/services/classification/test_request_log.py` | edit | Cover the returned id | Signature changed |
| `server/tests/controller/test_classification.py` | edit | Assert `request_id` in the response | Contract changed |
| `server/tests/test_integration_classify.py` | edit | Assert the response id matches the stored row | The join must actually hold |
| `app/theme/tokens.ts` | add | The mockup's light tokens, type scale and metrics | Reused by every component below |
| `app/components/GroupedSection.tsx` | add | Section header, card and footer wrapper | The mockup's core anatomy |
| `app/components/ListRow.tsx` | add | Label/value row with an inset hairline | Used by every section |
| `app/components/SegmentedControl.tsx` | add | Raised pill on a sunken track | Budget and source pickers both need it |
| `app/components/DecisionCard.tsx` | add | The decision and the numbers behind it | Spec: the decision must be visible |
| `app/components/NetworkEstimateCard.tsx` | add | Estimate, age and sample count | Spec: inputs inspectable before scanning |
| `app/components/ResultSection.tsx` | add | One path's result, chosen or not-chosen | Replaces `PathResultCard` |
| `app/components/VerdictCard.tsx` | add | "Was the decision right?" | Replaces `ScanSummaryCard` |
| `app/components/SourcePicker.tsx` | add | Source tabs and sample list on the new control | Replaces `SourceSelector` |
| `app/components/PathResultCard.tsx` | delete | Superseded by `ResultSection` | Spec-02 styling is replaced |
| `app/components/ScanSummaryCard.tsx` | delete | Superseded by `VerdictCard` | Both paths no longer always run |
| `app/components/SourceSelector.tsx` | delete | Superseded by `SourcePicker` | Rebuilt on the new control |
| `app/services/routerConfig.ts` | add | Budget presets, probe interval, allowance | Spec: configurable without rebuilding |
| `app/services/networkEstimate.ts` | add | Pure sample aggregation, age and staleness | Kept pure so it is testable later |
| `app/services/routingRule.ts` | add | The pure budget-only decision | The research claim rests on this |
| `app/services/scanRecordClient.ts` | add | Send one record to `POST /scans` | Networking never sits in a component |
| `app/services/offloadClient.ts` | edit | Carry `request_id` through | Needed for the record's join |
| `app/hooks/useNetworkMonitor.ts` | add | Launch probe, interval probes, sample ingest | The monitor runs off the critical path |
| `app/hooks/useScan.ts` | edit | Decide, run one path, fall back, record | The scan flow changes shape entirely |
| `app/screens/ScanScreen.tsx` | edit | Rebuild to the mockup | Signed-off UI |

## Tasks

### Task 1 — `ScanRecord` model and migration 0006

- **Objective:** Add the shared model for a scan record and the migration that creates its table.
- **Files:** `database/common/models.py`, `database/migrations/versions/0006_create_scan_records_table.py`
- **Details:** Follow `ClassifyRequest` in the same file for style: string UUID primary key with a
  `default`, timezone-aware `recorded_at`, a docstring stating precisely what each timing covers.
  Columns, all nullable unless stated: `id` (pk), `recorded_at` (not null), `budget_ms` (null means
  the user chose no budget), `predicted_offload_ms` (null means no estimate existed),
  `estimate_age_ms`, `estimate_samples` (int, not null, 0 when none), `payload_bytes` (int, not
  null), `chosen_path` (string, not null, `local` or `offload`), `offload_attempted` (bool, not
  null), `offload_failed` (bool, not null), `fell_back_to_local` (bool, not null),
  `failure_reason`, `total_waited_ms` (float, not null — the user-visible wait, a failed attempt
  plus a fallback run included, photo preparation excluded), `budget_met` (bool, not null; true
  when no budget was set), `chosen_predicted_label` (int), `chosen_predicted_name`,
  `chosen_max_probability`, `chosen_top2_margin`, `chosen_latency_ms`, `chosen_model_ms`,
  `chosen_correct` (bool, null when the species is unknown), `other_path_recorded` (bool, not
  null), `other_predicted_label` (int), `other_predicted_name`, `other_max_probability`,
  `other_top2_margin`, `other_latency_ms`, `other_correct` (bool), `true_label` (int),
  `true_species`, `photo_source` (string, not null), `photo_file`, `classify_request_id`.
  Author the migration to match the model exactly, with `revision = "0006"` and
  `down_revision = "0005"`, modelled on `0005_create_classify_requests_table.py` including its
  docstring note that migrations are not applied here. No enum columns.
- **Success criteria:**
  - `cd database && ruff check . && mypy . && pytest` is clean, 1 test passing
  - The migration's columns and nullability match the model field for field

### Task 2 — `request_id` on the classify response

- **Objective:** Let a caller learn the id of the `classify_requests` row its request produced.
- **Files:** `server/api/services/classification/request_log.py`,
  `server/api/contracts/classification.py`, `server/api/controller/classification.py`,
  `server/tests/services/classification/test_request_log.py`,
  `server/tests/controller/test_classification.py`, `server/tests/test_integration_classify.py`
- **Details:** `log_classify_request` builds the row, so have it generate the id, return
  `str | None`, and return `None` on the swallowed-exception path; update the `RequestLogger`
  Protocol's return type to match, since mypy checks both sides against it. Add
  `request_id: str | None` to `ClassifyResponse` and set it from the logger's return value in the
  controller. Keep the logger best-effort — it must still never raise. Note that
  `server/tests/conftest.py` overrides `get_request_logger` with a lambda returning `None`, which
  stays valid under the new signature.
- **Success criteria:**
  - A classify response carries a `request_id` matching the stored row's id
  - A classify response succeeds with `request_id` null when the database is unreachable
  - `cd server && ruff check . && mypy . && pytest` clean, all 32 existing tests still passing

### Task 3 — The record endpoint

- **Objective:** Accept one scan record and persist it, failing loudly if it cannot.
- **Files:** `server/api/contracts/scans.py`, `server/api/services/scans/__init__.py`,
  `server/api/services/scans/record.py`, `server/api/controller/scans.py`,
  `server/api/dependencies/providers.py`, `server/api/core/app.py`,
  `server/tests/services/scans/__init__.py`, `server/tests/services/scans/test_record.py`,
  `server/tests/controller/test_scans.py`
- **Details:** `ScanRecordRequest` mirrors the `ScanRecord` columns from Task 1 minus `id` and
  `recorded_at`, which the server owns; `ScanRecordResponse` returns the stored `id`. The service
  maps contract to model and inserts it in a `Session`, mirroring `request_log.py`'s shape but
  **without** its exception swallowing — a failure propagates. Add a `get_scan_recorder` provider
  alongside `get_request_logger`, following its Protocol-plus-`engine`-override pattern so tests
  can bind an ephemeral engine, and register the router in `create_app`. The controller only
  validates, calls the service and shapes the response. A failed insert must surface as a 5xx
  rather than a 200.
- **Success criteria:**
  - `POST /scans` with a valid body returns 200 and an id
  - A body missing a required field returns 422
  - When the insert raises, the endpoint does not return 200
  - `cd server && ruff check . && mypy . && pytest` clean

### Task 4 — Record endpoint integration test

- **Objective:** Prove a posted record lands in Postgres with its fields intact.
- **Files:** `server/tests/test_integration_scans.py`
- **Details:** Follow `test_integration_classify.py`: use the `postgres_engine` fixture from
  `server/tests/conftest.py` (ephemeral, uniquely-named database — the scoped `CLAUDE.md`
  exception) and override `get_scan_recorder` with the engine bound via `functools.partial`. Cover
  three cases: an offload-path record with a `classify_request_id`, a local-path record with
  `predicted_offload_ms` null because no estimate existed, and a fallback record where
  `offload_failed` and `fell_back_to_local` are both true and `total_waited_ms` exceeds
  `chosen_latency_ms`. Assert exactly one row per post and that the fields round-trip.
- **Success criteria:**
  - All three records read back with the posted values
  - `cd server && ruff check . && mypy . && pytest` clean

### Task 5 — Phone-side config and the pure decision modules

- **Objective:** Add the configuration and the two pure modules the decision is made from.
- **Files:** `app/services/routerConfig.ts`, `app/services/networkEstimate.ts`,
  `app/services/routingRule.ts`
- **Details:** `routerConfig.ts` follows `app/services/serverConfig.ts` exactly — a JSON file in
  the document directory, read with a `usedDefault` flag, never throwing on unreadable content.
  It holds the probe interval (default 10000 ms), the probe-to-offload allowance (default 127 ms,
  documented as derived from the measured 161 ms offload against a 34 ms health check), and
  exports the budget presets shown in the mockup: 100, 200, 400 and "none".
  `networkEstimate.ts` is pure, with no React and no network imports: a sample type tagged
  `offload` or `probe`, a function folding a bounded history (last five) into a predicted offload
  latency — probe samples converted by adding the allowance, offload samples used as measured —
  plus the sample count, the age of the newest sample, and whether it is older than one probe
  interval. `routingRule.ts` is pure and exports one function taking the budget and the predicted
  latency (or null) and returning the chosen path with the numbers the UI must show: no estimate
  means `local`, no budget means `offload`, otherwise offload if the prediction fits.
- **Success criteria:**
  - `cd app && npx tsc --noEmit` clean
  - Neither pure module imports React, a hook, or anything that performs I/O

### Task 6 — The background monitor

- **Objective:** Keep the estimate fresh off the critical path and expose it as cached state.
- **Files:** `app/hooks/useNetworkMonitor.ts`
- **Details:** Follow `app/hooks/useServerHealth.ts` for shape and for its rule that an
  unreachable server is a normal state, nothing thrown. On mount, take one probe via
  `checkHealth()` so a scan triggered immediately usually has an estimate, then probe on the
  configured interval, and only while the app is in the foreground (`AppState`), clearing the
  timer on background and on unmount. Expose the current predicted offload latency (or null), the
  sample count, the newest sample's age, whether it is stale, and a function the scan flow calls
  to contribute a completed offload's measured round trip. Refreshing is the monitor's job alone:
  nothing here may be awaited by a decision.
- **Success criteria:**
  - An estimate and its age are available shortly after mount without any scan having run
  - A contributed offload round trip changes the next read of the estimate
  - No timer survives unmount or backgrounding
  - `cd app && npx tsc --noEmit` clean

### Task 7 — Client plumbing

- **Objective:** Carry the server's row id through, and add the client that sends a record.
- **Files:** `app/services/offloadClient.ts`, `app/services/scanRecordClient.ts`
- **Details:** In `offloadClient.ts`, add `request_id: string | null` to `ClassifyResponse`, accept
  it in the `isClassify` guard (present but nullable — reject a response missing the key outright
  only if that does not break an older server; prefer treating absent as null), and surface it on
  `ClassifyOutcome`. `scanRecordClient.ts` mirrors the module's existing conventions: read the
  base URL via `readServerUrl`, POST JSON to `/scans` with the same timeout and `AbortController`
  handling, and return a discriminated result rather than throwing, so the caller can report
  "sent" or "not sent" with a reason. The record's field names match `ScanRecordRequest` from
  Task 3.
- **Success criteria:**
  - A successful post reports sent; an unreachable server reports not sent with a reason
  - The client never throws
  - `cd app && npx tsc --noEmit` clean

### Task 8 — Presentational components for the mockup

- **Objective:** Build the grouped-list UI pieces as new files, leaving the current screen working.
- **Files:** `app/theme/tokens.ts`, `app/components/GroupedSection.tsx`,
  `app/components/ListRow.tsx`, `app/components/SegmentedControl.tsx`,
  `app/components/DecisionCard.tsx`, `app/components/NetworkEstimateCard.tsx`,
  `app/components/ResultSection.tsx`, `app/components/VerdictCard.tsx`,
  `app/components/SourcePicker.tsx`
- **Details:** Read `ui-mocks/final-demo-router.html` first and take the light-mode values from its
  `:root` block: label/separator/grouped-background/fill colours, the type scale with its tracking,
  and the metrics (44pt minimum row, 16pt side margins, 10pt card radius, 35pt section gap, 0.5pt
  hairline inset to the text, 51x31 switch, 50pt full-width button). Put them in `tokens.ts`.
  Every component here is presentational with an explicit `<Component>Props` interface and must
  **not** import from `app/hooks/` — that is what lets them land before the hook rewrite. Follow
  `.claude/coding-guidelines.md`: one component per file, `StyleSheet.create` at the bottom of its
  own file. `ListRow` carries the inset hairline for every row after the first. `SegmentedControl`
  renders the selected segment as a raised light pill on a sunken track. `ResultSection` takes a
  `variant` of `chosen` or `not-chosen`, the latter on the tertiary background with a dimmed
  measurement, as the mockup's eval-mode card shows. `VerdictCard` reports the latency verdict and
  the accuracy verdict separately, with accuracy absent when the species is unknown. Numeric values
  use tabular figures (`fontVariant: ['tabular-nums']`). Do not delete the three spec-02 components
  in this task.
- **Success criteria:**
  - `cd app && npx tsc --noEmit` clean, and the app still builds and runs the existing screen
  - Colours, type and metrics come from `tokens.ts`, not from literals in components
  - No component in this task imports a hook

### Task 9 — The scan flow and the rebuilt screen

- **Objective:** Make the decision, run one path, handle fallback and the recorded counterfactual, send the record, and present all of it as the mockup does.
- **Files:** `app/hooks/useScan.ts`, `app/screens/ScanScreen.tsx`,
  `app/components/PathResultCard.tsx` (delete), `app/components/ScanSummaryCard.tsx` (delete),
  `app/components/SourceSelector.tsx` (delete)
- **Details:** Rewrite `useScan` so a scan: prepares the photo as it already does; reads the
  monitor's cached estimate and the selected budget and calls `routingRule` **before** any
  inference; runs only the chosen path; on an offload failure falls back to the on-device model and
  keeps the offload's failure reason, the local run's own time and the total waited separate; on
  an on-device failure reports failure without escalating to the server (escalation is the cascade
  and is out of scope); contributes a completed offload's round trip to the monitor; when the
  "record the other path" toggle is on, runs the rejected path only after the chosen result is in
  state and excludes its time from the reported cost; then builds the record and sends it via
  `scanRecordClient`, exposing whether it was sent. Keep the existing `scanId` guard against stale
  scans, the `prepareImage` call and the one-buffer-two-paths property. Timings keep spec 02's
  definitions: path latency excludes preparation, and `total_waited_ms` is the user-visible wait
  from the start of the chosen path through any fallback. Then rebuild `ScanScreen` from the
  components in Task 8 in the mockup's order — budget control, estimate, source picker and photo,
  scan button, decision, result, counterfactual, verdict, record, server section — and delete the
  three superseded components. The large title scrolls with the content; there is no sticky bar.
- **Success criteria:**
  - A scan whose prediction fits the budget runs the server path only; one that does not runs the on-device path only
  - A failed offload still shows an answer, with the local run's time and the total waited both visible and distinct
  - With the toggle off, only one path runs; with it on, the rejected path's result appears after the chosen one and is excluded from the reported cost
  - The decision shown names the prediction, the budget and the estimate's age
  - An unreachable server leaves the scan answered and the record reported as not sent
  - `cd app && npx tsc --noEmit` clean, and the screen matches `ui-mocks/final-demo-router.html` apart from the nav-bar deviation noted above

### Task 10 — Regression test run

- **Objective:** Run every test that exercises code added or modified in this plan, and confirm all pass.
- **Files:** none changed
- **Success criteria:**
  - `cd database && ruff check . && mypy . && pytest` clean
  - `cd server && ruff check . && mypy . && pytest` clean, with the new scans tests included
  - `cd training && ruff check . && pytest` clean, and `mypy .` shows only the 9 known pre-existing `ndarray` type-arg errors in `coco/` (ignore the gitignored `scratch/`)
  - `cd app && npx tsc --noEmit` clean
  - No test is skipped to make the run pass

## Open Questions

None. Two decisions the user made against a default are recorded in **Approach
& Key Decisions** rather than left open: no test runner for `app/` despite the
coding guidelines naming routing decision logic as must-test, and light-mode
only despite the mockup documenting both treatments.
