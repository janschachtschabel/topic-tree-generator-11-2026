import copy

import pytest

from app.errors import ApiError
from app.pipeline.input_checks import check_request
from app.schemas.request_v2 import TopicTreeRequestV2
from app.settings import Settings
from tests.fixtures import spec_examples as ex

SETTINGS = Settings(_env_file=None)


def parse(data: dict) -> TopicTreeRequestV2:
    return TopicTreeRequestV2.model_validate(copy.deepcopy(data))


def _chain(depth: int) -> dict:
    node: dict = {"title": "a"}
    for _ in range(depth - 1):
        node = {"title": "a", "subcollections": [node]}
    return node


def test_input_tree_node_limit_counts_nested_current_tree_nodes() -> None:
    small = Settings(_env_file=None, max_input_nodes=5)
    base = {"mode": "refine", "use_case": "topic", "topic": "Optik", "frame": {}}
    check_request(parse({**base, "current_tree": {"collection": [_chain(3), _chain(2)]}}), small)
    over = {**base, "current_tree": {"collection": [_chain(3), _chain(3)]}}
    with pytest.raises(ApiError) as err:
        check_request(parse(over), small)
    assert (err.value.status, err.value.code) == (422, "INPUT_TOO_LARGE")


def test_input_tree_node_limit_applies_to_folders() -> None:
    small = Settings(_env_file=None, max_input_nodes=2)
    folders = [{"title": "A", "subcollections": [{"title": "B"}, {"title": "C"}]}]
    with pytest.raises(ApiError) as err:
        check_request(parse({**ex.FOLDERS, "folders": folders, "items": []}), small)
    assert (err.value.status, err.value.code) == (422, "INPUT_TOO_LARGE")


def test_input_tree_node_limit_default_allows_a_full_generated_tree() -> None:
    assert SETTINGS.max_input_nodes == 10_000
    assert SETTINGS.max_input_nodes >= 20 + 20 * 20 + 20 * 20 * 20


def test_input_tree_node_limit_default_grows_with_the_shape_caps() -> None:
    deep = Settings(_env_file=None, max_tree_depth=4, max_nodes_per_level=20)
    assert deep.max_input_nodes >= 20 + 20**2 + 20**3 + 20**4
    assert Settings(_env_file=None, max_tree_depth=4, max_input_nodes=50).max_input_nodes == 50


def test_an_unknown_preset_is_rejected_with_the_known_names() -> None:
    data = {"mode": "create", "use_case": "topic", "topic": "Optik", "preset": "sek-eins"}
    with pytest.raises(ApiError) as caught:
        check_request(TopicTreeRequestV2.model_validate(data), Settings(_env_file=None))
    assert (caught.value.status, caught.value.code) == (422, "PRESET_UNKNOWN")
    assert "schule" in caught.value.details["known"]
