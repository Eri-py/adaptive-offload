
## Task 1 — ScanRecord / migration 0006

- Migration columns were generated from the `ScanRecord` source, then checked by mocking
  `op.create_table` and comparing name, order, type class and nullability to `ScanRecord.__table__`
  (33 columns, all match). Nothing executes the migration, so this check is the only guard.
- The shared venv is `/home/eriol/projects/adaptive-offload/.venv`; `ruff`/`mypy` are not on PATH
  until `.venv/bin` is added.
- `ruff format --check` already reports two pre-existing files (`models.py` line 45, `env.py`);
  not introduced by this task and not part of the gate (`ruff check`).

## Task 2: request_id on classify response
- `log_classify_request` generates the uuid itself and passes `id=` to `ClassifyRequest`, returning it after commit (None on the swallowed path). The controller now logs before building `ClassifyResponse`, so `total_ms` no longer includes response construction, which matches the "just before the insert" docstring.

## Task 3 — record endpoint
- Service tests use the ephemeral `postgres_engine` fixture, not SQLite (repo rule; SQLite also hides tz-awareness and Boolean behaviour). `ScanRecord.__table__` is typed `FromClause`, so a "missing table" test drops it with `text("DROP TABLE scan_records")` on the engine instead of `__table__.drop` plus a type-ignore; Postgres raises `sqlalchemy.exc.ProgrammingError`.
- The shared `app` fixture now also overrides `get_scan_recorder` with a stub returning `"stub-scan-id"`, so no test hits a real DB via `POST /scans`. Failure tests need `TestClient(app, raise_server_exceptions=False)` to see the 500.

## Task 4 — Record endpoint integration test

- A payload-builder helper (`_payload(**overrides)` over a valid local-path record) keeps each scenario test down to the fields that define it; round-trip is checked by iterating the posted dict against the stored row, with `pytest.approx` for floats.
- `ruff format --check` flags a conditional-expression assert; compute `stored = getattr(...)` first and assert against `(approx(v) if float else v)`.

## Task 5 — Phone-side config and pure modules
- `estimateOffloadLatency` takes `nowMs` as a parameter rather than reading `performance.now()`, so the module stays pure and the age is reproducible; callers pass `performance.now()`.
- `routerConfig.ts` validates both numbers as finite and positive; a partial or bad file falls back wholesale to defaults (`usedDefault: true`) rather than mixing.

## Task 6: useNetworkMonitor
- Age goes stale between renders because the pure estimator takes `nowMs`. The hook keeps history in a ref and exposes `getEstimate()`, which recomputes against `performance.now()` on each call. The scan flow should call that right before deciding, not read the render-time fields.
- Unreachable probes add no sample, so a dead server leaves the estimate aging into "stale" rather than inventing a number.
- `app/` has no `lint` npm script, so `npx tsc --noEmit` is the only gate.
- Register the AppState listener only after `readRouterConfig()` settles: a `setInterval` fixes its period when created, so an early `active` event would pin the default interval for the session.
- Running prettier in `app/` (no config) rewrites to double quotes; the codebase uses single quotes, so do not run it there.

## Task 7 — Client plumbing
- `app/` has no `lint` script; the gate is `npx tsc --noEmit` only.
- `request()` in `offloadClient.ts` is now exported so `scanRecordClient.ts` reuses the timeout/abort logic.
- `request_id` is normalized to null in `classifyImage` when absent (older server), so callers never see undefined.
- `postScanRecord` returns `{sent:true,id}` or `{sent:false,reason,failure}`; a 2xx without a string `id` counts as not sent.

## Task 8 — Presentational components
- `tabularNums` in `tokens.ts` must be typed `{ fontVariant: FontVariant[] }`, not `as const`: a readonly tuple is rejected by `TextStyle` when spread into `StyleSheet.create`.
- Web tracking is in em; `tokens.ts` multiplies it out to points (17pt at -0.022em is -0.37).
- `ListRow` takes `isFirst` (default false = draws the hairline), so a section's first row must pass it. `GroupedSection` has a `bare` prop for a control that sits on the page without a white card (segmented control).
- Result/verdict components take a local `ResultOutcome`/`Verdict` shape so none import from `app/hooks/`; Task 9's screen maps the hook state onto them.

## Task 9 — The scan flow and the rebuilt screen
- `useScan` now takes `{ getEstimate, recordOffload }` from `useNetworkMonitor` and `startScan(photo, { budgetMs, recordOtherPath, photoFile })`. The budget is captured at scan start so a mid-scan toggle cannot change what the record says.
- Local decode blocks the JS thread, so a local-chosen scan (and the fallback and the rejected path) yields via `afterPaint()` (rAF then setTimeout 0) before running; otherwise the decision card never paints. For the chosen path the decision is already fixed and the timer starts after the yield.
- `total_waited_ms`: with no fallback it equals the chosen path's own latency (so "Actual" matches the result's measure); with a fallback it is the failed attempt's wall time plus the local run's `total_ms` (wall time stands in if the local run also failed).
- Choices made where the spec was silent: the rejected path is skipped after a fallback (the device already ran, so `other_path_recorded` is false); a counterfactual offload does NOT feed the monitor and its request id is not recorded; `offload_attempted` describes the chosen path only; `failure_reason` carries a local failure too.
- Budget is held in screen state (survives scans, not an app relaunch); no persistence layer was planned.
- `StyleSheet.absoluteFillObject` is not in this RN typing; spell the absolute offsets out.
- Switch is the stock RN `Switch` inside a `ListRow` trailing slot; there is no toggle component.
- Review B1: `decideRoute` must test `no_budget` before `no_estimate`; with no budget nothing can fail to fit, so None always offloads (baseline runs depend on it). Order of early-return branches is exactly what a test table would have caught; the app has no runner, so re-read the order when touching this file.

## Review fixes S1-S4, N3 (scan_records dataset)

- Edited unapplied migration 0006 in place for the new columns (`estimate_offload_samples`, `estimate_probe_samples`, `probe_allowance_ms`, all not null). `probe_allowance_ms` is never unknown because it is always the config in force, even with zero samples, so `estimateOffloadLatency` returns it on every estimate.
- Migration/model parity re-checked by mocking `op.create_table`: 36 columns, names, order, type classes and nullability identical.
- `Literal` on `chosen_path`/`photo_source` is mirrored by a union in the app's `ScanRecord` wire type, so a typo is a compile error in the app and a 422 at the endpoint. Columns stay `String`.
- `stale` now only drives a "(stale)" suffix on the estimate card's "Updated" row; the routing rule still ignores it.

- Review fixes (S6/S8/N1/N2/N5/N8): `total_waited_ms` docs now state the paint-yield exclusion (docs only, no
  schema change). `recordProbe` lives in `useNetworkMonitor`; `useServerHealth` takes an optional `onProbe`
  held in a ref so the launch check does not re-run when the callback identity changes. Budget state holds the
  `BudgetPreset` object, so an unknown label can no longer decay to "no budget".

- S5: router-config.json is now writable from the Server section (`writeRouterConfig`, JS-only, no app.json change). The monitor reads config once on mount, so the UI says saved values apply on next launch.
- S7: no code change; the counterfactual-warms-the-server caveat was recorded in findings/birds.md after the arrival-pattern section. Filter `other_path_recorded` before quoting headline latency.
