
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
