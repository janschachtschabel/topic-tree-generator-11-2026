"""Tests for target-group-recommended default shapes and operator cap clamping."""

from app.pipeline.effective import effective_request, explicit_shape, preset_order
from app.schemas.request_v2 import TopicTreeRequestV2
from app.settings import Settings


def _req(data: dict) -> TopicTreeRequestV2:
    return TopicTreeRequestV2.model_validate(data)


_KITA = "http://w3id.org/openeduhub/vocabs/educationalContext/elementarbereich"


def test_omitted_shape_no_longer_guesses_from_words_in_uris_or_hints() -> None:
    # Before 2026-12-11 "elementarbereich" in a URI or "unternehmen" in hints.context changed the shape.
    for frame, hints in (
        ({"educational_context_uri": [_KITA]}, {}),
        ({}, {"context": "Wissenssammlung für ein Unternehmen"}),
    ):
        data = {"mode": "create", "use_case": "topic", "topic": "X", "frame": frame, "hints": hints}
        eff = effective_request(_req(data), Settings(_env_file=None))
        assert eff.shape.depth == 3
        assert (eff.shape.main_topics.min, eff.shape.main_topics.max) == (5, 15)


def test_a_preset_fills_frame_hints_and_the_recommended_shape() -> None:
    req = _req({"mode": "create", "use_case": "topic", "topic": "Wasser entdecken", "preset": "elementarbereich"})
    eff = effective_request(req, Settings(_env_file=None))
    assert eff.frame.educational_context_uri == [_KITA]
    assert eff.shape.depth == 2
    assert (eff.shape.main_topics.min, eff.shape.main_topics.max) == (5, 10)
    # A preset recommends; it does not count as a shape the caller set.
    assert explicit_shape(req) == explicit_shape(_req({"mode": "create", "use_case": "topic", "topic": "X"}))


def test_sent_values_win_over_the_preset() -> None:
    sek1 = "http://w3id.org/openeduhub/vocabs/educationalContext/sekundarstufe_1"
    data = {
        "mode": "create",
        "use_case": "topic",
        "topic": "Wasser",
        "preset": "organisation",
        "frame": {"educational_context_uri": [sek1]},
        "hints": {"context": "Projektwoche"},
        "shape": {"depth": 3},
    }
    eff = effective_request(_req(data), Settings(_env_file=None))
    assert eff.frame.educational_context_uri == [sek1]
    assert eff.hints.context == "Projektwoche"
    assert eff.shape.depth == 3
    # Unsent fields still come from the preset: its width.
    assert (eff.shape.main_topics.min, eff.shape.main_topics.max) == (5, 12)


def test_a_sent_empty_list_keeps_the_preset_value_out() -> None:
    data = {
        "mode": "create",
        "use_case": "topic",
        "topic": "X",
        "preset": "schule",
        "frame": {"educational_context_uri": []},
    }
    assert effective_request(_req(data)).frame.educational_context_uri == []


def test_refine_keeps_the_frame_and_shape_of_a_tree_built_from_a_preset() -> None:
    recorded = {"frame": {"educational_context_uri": [_KITA]}, "shape": {"depth": 2}, "preset": "elementarbereich"}
    eff = effective_request(_refine(recorded))
    assert eff.frame.educational_context_uri == [_KITA]
    assert eff.shape.depth == 2
    assert eff.preset == "elementarbereich"


def test_omitted_shape_uses_three_levels_and_5_to_15_for_school_and_clamps_to_operator_caps() -> None:
    req = _req(
        {
            "mode": "create",
            "use_case": "topic",
            "topic": "Optik",
            "frame": {
                "educational_context_uri": ["http://w3id.org/openeduhub/vocabs/educationalContext/sekundarstufe_1"]
            },
        }
    )
    default_eff = effective_request(req, Settings(_env_file=None))
    assert default_eff.shape.depth == 3
    assert (default_eff.shape.main_topics.min, default_eff.shape.main_topics.max) == (5, 15)

    tight = Settings(_env_file=None, max_tree_depth=2, max_nodes_per_level=8)
    clamped = effective_request(req, tight)
    assert clamped.shape.depth == 2
    assert clamped.shape.main_topics.max == 8
    assert clamped.shape.children.max == 8


def test_omitted_shape_on_document_and_contents_allows_up_to_20_nodes_from_input() -> None:
    doc_req = _req(
        {
            "mode": "create",
            "use_case": "document",
            "items": [
                {
                    "id": "d1",
                    "use": ["structure"],
                    "fulltext": {"format": "markdown", "text": "# Lehrplan\n## A\n## B"},
                }
            ],
            "frame": {},
        }
    )
    doc_eff = effective_request(doc_req, Settings(_env_file=None))
    assert doc_eff.shape.depth == 3
    assert (doc_eff.shape.main_topics.min, doc_eff.shape.main_topics.max) == (2, 20)
    assert (doc_eff.shape.children.min, doc_eff.shape.children.max) == (2, 20)

    topic_with_struct = _req(
        {
            "mode": "create",
            "use_case": "topic",
            "topic": "Physik",
            "items": [
                {
                    "id": "d1",
                    "use": ["structure"],
                    "fulltext": {"format": "markdown", "text": "## A\n## B"},
                }
            ],
            "frame": {},
        }
    )
    struct_eff = effective_request(topic_with_struct, Settings(_env_file=None))
    assert (struct_eff.shape.main_topics.min, struct_eff.shape.main_topics.max) == (2, 20)

    # Refining an input-driven tree whose generation stored the automatic 2..20 width keeps main_topics non-explicit.
    refine_doc = _req(
        {
            "mode": "refine",
            "use_case": "document",
            "current_tree": {
                "collection": [{"key": "k-a", "title": "Einziges Kapitel"}],
                "generation": {"shape": doc_eff.shape.model_dump()},
            },
            "feedback": {"text": "Unterpunkt ergänzen"},
            "frame": {},
        }
    )
    assert explicit_shape(refine_doc, Settings(_env_file=None)).main_topics is False


def test_explicit_shape_fields_are_preserved_while_omitted_siblings_get_defaults() -> None:
    req = _req(
        {
            "mode": "create",
            "use_case": "topic",
            "topic": "Wasser entdecken",
            "preset": "elementarbereich",
            "shape": {"depth": 3},
        }
    )
    eff = effective_request(req, Settings(_env_file=None))
    assert eff.shape.depth == 3
    assert (eff.shape.main_topics.min, eff.shape.main_topics.max) == (5, 10)


def _refine(generation: dict, **extra) -> TopicTreeRequestV2:
    tree = {"version": "v2", "collection": [{"title": "Optik"}], "generation": {"use_case": "topic", **generation}}
    return _req({"mode": "refine", "use_case": "topic", "frame": {}, "current_tree": tree, **extra})


def test_partly_sent_options_keep_the_other_inherited_options() -> None:
    req = _refine({"options": {"multi_assign": False, "min_confidence": 0.9}}, options={"assign_only": True})
    eff = effective_request(req)
    assert eff.options.assign_only is True
    assert eff.options.multi_assign is False
    assert eff.options.min_confidence == 0.9


def test_sent_options_override_inherited_ones_but_assign_only_is_never_inherited() -> None:
    req = _refine({"options": {"assign_only": True, "min_confidence": 0.9}}, options={"min_confidence": 0.5})
    eff = effective_request(req)
    assert eff.options.min_confidence == 0.5
    assert eff.options.assign_only is False


def test_partly_sent_hints_keep_the_other_inherited_hints() -> None:
    inherited = {"order": "Epochen", "exclude": ["Krieg"], "description_length": 120, "context": "alt"}
    eff = effective_request(_refine({"hints": inherited}, hints={"context": "Klasse 8"}))
    assert eff.hints.context == "Klasse 8"
    assert (eff.hints.order, eff.hints.exclude, eff.hints.description_length) == ("Epochen", ["Krieg"], 120)


def test_a_range_with_one_bound_takes_the_other_from_the_recommendation() -> None:
    base = {"mode": "create", "use_case": "topic", "topic": "Optik", "frame": {}}
    eff = effective_request(_req({**base, "shape": {"main_topics": {"max": 4}, "children": {"max": 2}}}))
    assert (eff.shape.main_topics.min, eff.shape.main_topics.max) == (4, 4)
    assert (eff.shape.children.min, eff.shape.children.max) == (2, 2)
    eff = effective_request(_req({**base, "shape": {"main_topics": {"min": 15}}}), Settings(_env_file=None))
    assert (eff.shape.main_topics.min, eff.shape.main_topics.max) == (15, 15)
    eff = effective_request(_req({**base, "shape": {"main_topics": {"min": 3}}}), Settings(_env_file=None))
    assert (eff.shape.main_topics.min, eff.shape.main_topics.max) == (3, 15)


def test_one_bound_ranges_take_the_other_bound_from_the_recommendation_or_generation() -> None:
    base = {"mode": "create", "use_case": "topic", "topic": "Optik", "frame": {}}
    eff = effective_request(_req({**base, "shape": {"main_topics": {"min": 13}}}), Settings(_env_file=None))
    assert (eff.shape.main_topics.min, eff.shape.main_topics.max) == (13, 15)
    shape = {"depth": 2, "main_topics": {"min": 3, "max": 10}, "children": {"min": 2, "max": 6}}
    eff = effective_request(_refine({"shape": shape}, shape={"main_topics": {"max": 5}}))
    assert (eff.shape.main_topics.min, eff.shape.main_topics.max) == (3, 5)


def test_a_range_with_only_min_is_not_checked_against_the_default_max() -> None:
    from app.pipeline.input_checks import check_request

    req = _req(
        {"mode": "create", "use_case": "topic", "topic": "Optik", "frame": {}, "shape": {"main_topics": {"min": 3}}}
    )
    check_request(req, Settings(_env_file=None, max_nodes_per_level=10))


def test_labels_sent_alone_rename_values_of_the_inherited_frame() -> None:
    stage = "https://vocab.kunde.example/stufen/vorschule"
    recorded = {"educational_context_uri": [stage], "labels": {stage: "Vorschule"}}
    eff = effective_request(_refine({"frame": recorded}, frame={"labels": {stage: "Vorschulgruppe"}}))
    assert eff.frame.educational_context_uri == [stage]
    assert eff.frame.labels == {stage: "Vorschulgruppe"}


def test_the_preset_order_stays_out_of_hints_and_yields_to_the_callers_order() -> None:
    data = {"mode": "create", "use_case": "topic", "topic": "Datenschutz", "preset": "organisation"}
    eff = effective_request(_req(data))
    assert eff.hints.order is None  # hints.order is what the caller asked for, nothing else
    assert preset_order(eff) == "Aufgaben, Prozesse oder Anwendungsfelder, darunter Themen"
    own = effective_request(_req({**data, "hints": {"order": "chronologisch"}}))
    assert preset_order(own) is None


def test_structure_inputs_keep_their_depth_instead_of_the_presets() -> None:
    document = {"id": "d1", "use": ["structure"], "fulltext": {"format": "markdown", "text": "# A\n## B\n### C"}}
    data = {"mode": "create", "use_case": "document", "items": [document], "preset": "elementarbereich"}
    eff = effective_request(_req(data), Settings(_env_file=None))
    assert eff.shape.depth == 3  # the neutral default, not the preset's 2 levels
    assert eff.frame.educational_context_uri == [_KITA]  # frame and purpose still come from the preset
    sent = effective_request(_req({**data, "shape": {"depth": 2}}), Settings(_env_file=None))
    assert sent.shape.depth == 2  # the caller's own depth always wins


def _recorded(preset: str, **create) -> dict:
    """The generation a create with `preset` records (frame, hints and shape as the service applied them)."""
    eff = effective_request(_req({"mode": "create", "use_case": "topic", "topic": "Optik", "preset": preset, **create}))
    return {"preset": preset, **eff.model_dump(mode="json", include={"frame", "hints", "shape"})}


def test_switching_the_preset_on_refine_replaces_the_old_presets_values() -> None:
    eff = effective_request(_refine(_recorded("hochschule"), preset="organisation"))
    assert eff.preset == "organisation"
    assert eff.frame.educational_context_uri == []
    assert eff.hints.context.startswith("Organisatorische Sammlung")
    assert eff.shape.depth == 2
    assert preset_order(eff) == "Aufgaben, Prozesse oder Anwendungsfelder, darunter Themen"


def test_a_null_preset_on_refine_drops_the_old_presets_values() -> None:
    eff = effective_request(_refine(_recorded("hochschule"), preset=None))
    assert eff.preset is None
    assert eff.frame.educational_context_uri == []
    assert eff.hints.context is None
    assert eff.shape.depth == 3
    assert preset_order(eff) is None


def test_switching_the_preset_keeps_what_the_caller_set_on_the_base() -> None:
    physics = "http://w3id.org/openeduhub/vocabs/discipline/460"
    recorded = _recorded("elementarbereich", frame={"discipline_uri": [physics]}, hints={"context": "Waldkita"})
    eff = effective_request(_refine(recorded, preset="schule"))
    assert eff.frame.discipline_uri == [physics]
    assert eff.hints.context == "Waldkita"
    assert eff.frame.educational_context_uri == ["http://w3id.org/openeduhub/vocabs/educationalContext/schule"]
    assert eff.shape.depth == 3


def test_a_newly_sent_label_wins_over_an_inherited_one_spelled_differently() -> None:
    from app.vocab.labels import label

    stage = "https://vocab.kunde.example/stufen/vorschule"
    recorded = {"educational_context_uri": [stage], "labels": {stage: "Alt"}}
    eff = effective_request(_refine({"frame": recorded}, frame={"labels": {stage + "/": "Neu"}}))
    assert label(stage, eff.frame.labels) == "Neu"


def test_a_frame_sent_with_uris_on_refine_keeps_the_inherited_labels() -> None:
    from app.vocab.labels import label

    stage = "https://vocab.kunde.example/stufen/vorschule"
    recorded = {"educational_context_uri": [stage], "labels": {stage: "Vorschule"}}
    eff = effective_request(_refine({"frame": recorded}, frame={"educational_context_uri": [stage]}))
    assert label(stage, eff.frame.labels) == "Vorschule"


def test_a_presets_extra_topics_survive_a_partly_sent_shape(tmp_path) -> None:
    preset = {"name": "Mit Allgemeines", "shape": {"depth": 2, "extra_topics": ["general"]}}
    (tmp_path / "extra.json").write_text(__import__("json").dumps(preset), encoding="utf-8")
    settings = Settings(_env_file=None, presets_dir=tmp_path)
    data = {"mode": "create", "use_case": "topic", "topic": "X", "preset": "extra", "shape": {"depth": 3}}
    eff = effective_request(_req(data), settings)
    assert eff.shape.depth == 3
    assert [e.value for e in eff.shape.extra_topics] == ["general"]


def test_switching_the_preset_while_adding_a_structure_document_drops_the_old_presets_shape() -> None:
    doc = {"id": "lp", "use": ["structure"], "fulltext": {"text": "# Wasser\n## Kreislauf"}}
    eff = effective_request(_refine(_recorded("elementarbereich"), preset="schule", items=[doc]))
    assert eff.shape.depth == 3
