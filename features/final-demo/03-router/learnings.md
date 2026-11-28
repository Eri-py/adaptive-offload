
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
