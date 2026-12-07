# Learnings — 06 detection app

## Task 1
- `write_cascade_test` mutates only `cascade["test"]` on the raw dict; `write_cascade` rebuilds the block so a stale `test` drops on re-tune with no extra code.
- `evaluate.cascade_test(report)` is a small pure converter so the Report-to-CascadeTest mapping is testable without the DB `main()` path.

## Task 2: samples eligibility
- `eligible` is pure; the PIL header read (size + `getexif().get(274)`) lives in `_is_eligible_file`, called per test id in `main()` before `select_samples`. Selection still sees only ids and phone scores. `main()` not run (needs Postgres; task 4).

## Task 3 — Parity fixture generator
- LetterBox pads: with `center=True, auto=False`, `top/left = round(d/2 - 0.1)` and `bottom/right = round(d/2 + 0.1)` where `d = 640 - round(size*gain)`. `fixtures.letterbox_pads` mirrors this; a test checks it against the real letterboxed pixels (pad 114 vs content 7).
- `matched` is counted by calling `score_accuracy(pred, [gt]) == 1.0` per ground-truth box, so it cannot drift from the scorer. `build_entry` raises if `found/known != score_accuracy`, and if postprocess of the densified sparse columns differs from the full postprocess.
- `densify` takes a `torch.Size` (mypy rejects `tuple[int, ...]` for a 3-tuple).
- Fixture generator not run yet: task 4 runs `python -m coco.cascade.fixtures` after samples are regenerated.
