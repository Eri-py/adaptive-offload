import json
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.dependencies.providers import get_calibration_images_dir, get_calibration_manifest
from api.services.calibration.manifest import load_manifest


def _entry(name: str, image_id: int) -> dict[str, object]:
    return {
        "file": name,
        "image_id": image_id,
        "width": 10,
        "height": 8,
        "ground_truth": [{"class_name": "dog", "box": [1, 2, 3, 4]}],
    }


@pytest.fixture
def calibration_client(app: FastAPI, tmp_path: Path) -> TestClient:
    (tmp_path / "a.jpg").write_bytes(b"jpeg-a")
    (tmp_path / "b.jpg").write_bytes(b"jpeg-b")
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(
        json.dumps({"split_seed": 1, "images": [_entry("a.jpg", 1), _entry("b.jpg", 2)]})
    )
    app.dependency_overrides[get_calibration_manifest] = lambda: load_manifest(manifest_path)
    app.dependency_overrides[get_calibration_images_dir] = lambda: tmp_path
    return TestClient(app)


def test_entry_json_has_index_and_count(calibration_client: TestClient) -> None:
    body = calibration_client.get("/calibration/images/1").json()

    assert body["index"] == 1
    assert body["count"] == 2
    assert body["file"] == "b.jpg"
    assert body["ground_truth"] == [{"class_name": "dog", "box": [1.0, 2.0, 3.0, 4.0]}]


def test_jpeg_bytes_are_stable_per_index(calibration_client: TestClient) -> None:
    first = calibration_client.get("/calibration/images/0/jpeg")
    again = calibration_client.get("/calibration/images/0/jpeg")

    assert first.headers["content-type"] == "image/jpeg"
    assert first.content == again.content == b"jpeg-a"
    assert calibration_client.get("/calibration/images/1/jpeg").content == b"jpeg-b"


@pytest.mark.parametrize("path", ["/calibration/images/2", "/calibration/images/-1/jpeg"])
def test_out_of_range_index_is_404_with_count(calibration_client: TestClient, path: str) -> None:
    response = calibration_client.get(path)

    assert response.status_code == 404
    assert "2" in response.json()["detail"]


def test_missing_jpeg_is_503(calibration_client: TestClient, tmp_path: Path) -> None:
    (tmp_path / "b.jpg").unlink()

    assert calibration_client.get("/calibration/images/1/jpeg").status_code == 503


def test_missing_manifest_is_503_and_other_routes_work(
    client: TestClient, app: FastAPI, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CALIBRATION_MANIFEST", str(tmp_path / "absent.json"))

    response = client.get("/calibration/images/0")

    assert response.status_code == 503
    assert "coco.cascade.calibration_manifest" in response.json()["detail"]
    assert client.get("/health").status_code == 200
