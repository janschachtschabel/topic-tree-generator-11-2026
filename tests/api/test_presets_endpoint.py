import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import ROUTE_CLASSES, create_app
from app.settings import Settings


def client(**settings: object) -> TestClient:
    return TestClient(create_app(Settings(_env_file=None, service_mode="standalone", **settings)))


def test_lists_the_bundled_presets_with_what_they_set() -> None:
    r = client().get("/v2/presets")
    assert r.status_code == 200, r.text
    presets = r.json()["presets"]
    assert [p["id"] for p in presets] == sorted(p["id"] for p in presets)
    kita = next(p for p in presets if p["id"] == "elementarbereich")
    assert kita["name"] == "Elementarbereich (Kita)"
    assert kita["description"]
    assert kita["frame"]["educational_context_uri"] == [
        "http://w3id.org/openeduhub/vocabs/educationalContext/elementarbereich"
    ]
    assert kita["shape"]["depth"] == 2
    organisation = next(p for p in presets if p["id"] == "organisation")
    assert organisation["hints"]["order"]
    assert "shape" in organisation and "frame" in organisation


def test_lists_own_presets_from_presets_dir(tmp_path: Path) -> None:
    (tmp_path / "pflege.json").write_text(json.dumps({"name": "Pflege"}), encoding="utf-8")
    presets = client(presets_dir=tmp_path).get("/v2/presets").json()["presets"]
    assert presets == [{"id": "pflege", "name": "Pflege", "description": "", "frame": {}, "hints": {}}]


def test_needs_the_same_key_as_the_topic_tree_endpoint() -> None:
    api = client(service_api_keys=["geheim-123"])
    assert api.get("/v2/presets").status_code == 401
    assert api.get("/v2/presets", headers={"Authorization": "Bearer geheim-123"}).status_code == 200


def test_has_its_own_route_class_for_logs_and_metrics() -> None:
    assert ROUTE_CLASSES[("GET", "/v2/presets")] == "v2.presets"
