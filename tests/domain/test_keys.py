from app.domain.keys import assign_missing_keys, make_key, slugify
from app.domain.tree import Node


class CountingSet(set):
    """A set that counts membership probes, so tests can assert linear work without timing."""

    probes = 0

    def __contains__(self, item: object) -> bool:
        type(self).probes += 1
        return super().__contains__(item)


def test_slugify_handles_umlauts_and_punctuation() -> None:
    assert slugify("Wärme & Energie (Grundlagen)") == "waerme-energie-grundlagen"
    assert slugify("Größen") == "groessen"
    assert slugify("!!!") == "knoten"
    assert len(slugify("x" * 200)) <= 40


def test_make_key_avoids_collisions() -> None:
    taken: set[str] = set()
    assert make_key("Optik", taken) == "k-optik"
    assert make_key("Optik", taken) == "k-optik-2"
    assert make_key("Optik", taken) == "k-optik-3"
    assert taken == {"k-optik", "k-optik-2", "k-optik-3"}


def test_assign_missing_keys_keeps_existing_and_fixes_duplicates() -> None:
    roots = [Node(key="k-a", title="A"), Node(key=None, title="A"), Node(key="k-a", title="B")]
    assign_missing_keys(roots)
    assert [n.key for n in roots] == ["k-a", "k-a-2", "k-b"]


def test_assign_missing_keys_stays_linear_for_many_equal_titles() -> None:
    # Regression (security audit 2026-12-03): linear probing per node made this quadratic (16,000 nodes: ~16 s).
    import time

    roots = [Node(key=None, title="a") for _ in range(20_000)]
    start = time.perf_counter()
    assign_missing_keys(roots)
    elapsed = time.perf_counter() - start
    assert [n.key for n in roots[:3]] == ["k-a", "k-a-2", "k-a-3"]
    assert roots[-1].key == "k-a-20000"
    assert len({n.key for n in roots}) == 20_000
    assert elapsed < 5.0  # was ~25 s before the fix; generous for slow CI runners


def test_assign_missing_keys_skips_taken_suffixes_with_the_counter() -> None:
    roots = [
        Node(key="k-a-2", title="X"),
        Node(key=None, title="a"),
        Node(key=None, title="a"),
        Node(key=None, title="a"),
    ]
    assign_missing_keys(roots, reserved={"k-a-4"})
    assert [n.key for n in roots] == ["k-a-2", "k-a", "k-a-3", "k-a-5"]


def test_make_key_counter_needs_one_probe_per_key_and_holds_the_next_untried_suffix() -> None:
    CountingSet.probes = 0
    taken, counter = CountingSet(), {}
    keys = [make_key("a", taken, counter) for _ in range(1000)]
    assert keys[:3] == ["k-a", "k-a-2", "k-a-3"] and keys[-1] == "k-a-1000"
    assert CountingSet.probes == 1000
    assert counter["k-a"] == 1001
