import json
from pathlib import Path

import pytest

from app.presets import BUNDLED_DIR, PresetError, load_presets
from app.vocab.labels import is_known


def write(directory: Path, name: str, data: object) -> None:
    (directory / f"{name}.json").write_text(json.dumps(data), encoding="utf-8")


def test_bundled_presets_cover_the_former_keyword_rules() -> None:
    presets = load_presets(BUNDLED_DIR)
    assert {"elementarbereich", "erwachsenenbildung", "organisation", "schule"} <= set(presets)
    kita = presets["elementarbereich"]
    assert kita.shape is not None and kita.shape.depth == 2
    assert (kita.shape.main_topics.min, kita.shape.main_topics.max) == (5, 10)
    assert kita.frame.educational_context_uri == [
        "http://w3id.org/openeduhub/vocabs/educationalContext/elementarbereich"
    ]


def test_a_preset_is_named_after_its_file_and_may_hold_customer_labels(tmp_path: Path) -> None:
    stage = "https://vocab.kunde.example/stufen/pflege"
    write(
        tmp_path,
        "pflege-fortbildung",
        {
            "name": "Pflege – Fortbildung",
            "frame": {"educational_context_uri": [stage], "labels": {stage: "Pflegefortbildung"}},
            "hints": {"context": "Fortbildung für Pflegekräfte im Krankenhaus"},
            "shape": {"depth": 2},
        },
    )
    preset = load_presets(tmp_path)["pflege-fortbildung"]
    assert preset.frame.labels == {stage: "Pflegefortbildung"}
    assert preset.hints.context == "Fortbildung für Pflegekräfte im Krankenhaus"
    assert preset.shape is not None and preset.shape.model_fields_set == {"depth"}


@pytest.mark.parametrize(
    "data",
    [
        {"name": "x", "frame": {}, "zielgruppe": "Lehrkräfte"},  # unknown key at the top
        {"name": "x", "shape": {"main_topic": {"max": 5}}},  # typo in a nested key
        {"name": "x", "hints": {"context": "a", "order": "b", "include": ["c"]}},  # hint a preset cannot set
        {"name": "x", "shape": {"depth": 9}},  # out of range
        ["not", "an", "object"],
    ],
)
def test_an_invalid_preset_file_stops_loading_and_names_the_file(tmp_path: Path, data: object) -> None:
    write(tmp_path, "kaputt", data)
    with pytest.raises(PresetError, match="kaputt.json"):
        load_presets(tmp_path)


def test_a_file_that_is_no_json_stops_loading(tmp_path: Path) -> None:
    (tmp_path / "kaputt.json").write_text("{name: x", encoding="utf-8")
    with pytest.raises(PresetError, match="kaputt.json"):
        load_presets(tmp_path)


def test_a_file_name_that_cannot_be_a_preset_name_stops_loading(tmp_path: Path) -> None:
    write(tmp_path, "Schule Sek I", {"name": "x"})
    with pytest.raises(PresetError, match="Schule Sek I.json"):
        load_presets(tmp_path)


def test_a_missing_directory_stops_loading(tmp_path: Path) -> None:
    with pytest.raises(PresetError, match="fehlt"):
        load_presets(tmp_path / "nicht-da")


def test_the_service_does_not_start_with_a_broken_preset(tmp_path: Path) -> None:
    from app.main import create_app
    from app.settings import Settings

    write(tmp_path, "kaputt", {"name": "x", "zielgruppe": "y"})
    with pytest.raises(PresetError):
        create_app(Settings(_env_file=None, presets_dir=tmp_path))


def test_an_empty_presets_dir_setting_means_the_bundled_presets() -> None:
    from app.presets import presets_in
    from app.settings import Settings

    assert Settings(_env_file=None, presets_dir="").presets_dir is None
    assert "schule" in presets_in(None)


def test_the_hochschule_preset_uses_a_known_level_and_a_discipline_order() -> None:
    uni = load_presets(BUNDLED_DIR)["hochschule"]
    assert uni.frame.educational_context_uri == ["http://w3id.org/openeduhub/vocabs/educationalContext/hochschule"]
    assert is_known(uni.frame.educational_context_uri[0])
    assert uni.hints.order and "Teilgebiete" in uni.hints.order
    assert uni.shape is not None and uni.shape.depth == 3
