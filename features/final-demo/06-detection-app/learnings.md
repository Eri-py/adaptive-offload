# Learnings — 06 detection app

## Task 1
- `write_cascade_test` mutates only `cascade["test"]` on the raw dict; `write_cascade` rebuilds the block so a stale `test` drops on re-tune with no extra code.
- `evaluate.cascade_test(report)` is a small pure converter so the Report-to-CascadeTest mapping is testable without the DB `main()` path.

## Task 2: samples eligibility
- `eligible` is pure; the PIL header read (size + `getexif().get(274)`) lives in `_is_eligible_file`, called per test id in `main()` before `select_samples`. Selection still sees only ids and phone scores. `main()` not run (needs Postgres; task 4).
