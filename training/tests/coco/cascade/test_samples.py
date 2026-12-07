from __future__ import annotations

import json
from pathlib import Path

import pytest

from coco.cascade.samples import (
    build_entry,
    check_class_names,
    eligible,
    select_samples,
    write_samples,
)
from coco.datagen.simulate.ground_truth import Box

THRESHOLD = 0.5


def _scores(n_high: int, n_low: int) -> dict[int, float]:
    high = {i: 0.6 + i * 1e-4 for i in range(n_high)}
    low = {1000 + i: 0.1 + i * 1e-4 for i in range(n_low)}
    return {**high, **low}


def test_only_given_ids_and_even_split() -> None:
    scores = _scores(50, 50)
    given = [i for i in scores if i % 2 == 0 or i >= 1000][:80]

    chosen = select_samples(given, scores, THRESHOLD, n=24, seed=1)

    assert len(chosen) == 24 and set(chosen) <= set(given)
    assert sum(scores[i] >= THRESHOLD for i in chosen) == 12


def test_deterministic_and_seed_sensitive() -> None:
    scores = _scores(60, 60)
    ids = list(scores)

    first = select_samples(ids, scores, THRESHOLD, seed=7)

    assert first == select_samples(ids, scores, THRESHOLD, seed=7)
    assert first != select_samples(ids, scores, THRESHOLD, seed=8)
    assert first == sorted(first)


def test_short_side_filled_from_other(capsys: pytest.CaptureFixture[str]) -> None:
    scores = _scores(5, 60)

    chosen = select_samples(list(scores), scores, THRESHOLD, n=24, seed=1)

    assert len(chosen) == 24
    assert sum(scores[i] >= THRESHOLD for i in chosen) == 5
    assert "filled" in capsys.readouterr().out


def test_unknown_class_fails() -> None:
    truth = {1: [Box("zebra", 0, 0, 1, 1)]}

    check_class_names(truth, ["zebra"])
    with pytest.raises(ValueError, match="zebra"):
        check_class_names(truth, ["person"])


def test_write_samples_copies_bytes_and_removes_stale(tmp_path: Path) -> None:
    images = tmp_path / "images"
    out = tmp_path / "out"
    images.mkdir()
    out.mkdir()
    (images / "000000000007.jpg").write_bytes(b"\xff\xd8raw")
    (out / "000000000099.jpg").write_bytes(b"old")
    entry = build_entry("000000000007.jpg", 7, 640, 480, [Box("cat", 1, 2, 3, 4)])

    write_samples(out, images, [entry])

    assert (out / "000000000007.jpg").read_bytes() == b"\xff\xd8raw"
    assert not (out / "000000000099.jpg").exists()
    text = (out / "samples.json").read_text()
    assert text.endswith("\n")
    assert json.loads(text)[0]["ground_truth"] == [{"class_name": "cat", "box": [1, 2, 3, 4]}]


@pytest.mark.parametrize(
    ("width", "height", "orientation", "expected"),
    [
        (640, 428, None, True),
        (428, 640, 1, True),
        (500, 375, None, False),
        (612, 612, None, False),
        (640, 480, 6, False),
    ],
)
def test_eligible(width: int, height: int, orientation: int | None, expected: bool) -> None:
    assert eligible(width, height, orientation) is expected
