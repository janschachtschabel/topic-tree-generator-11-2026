"""Stable node keys: `k-<slug>`, unique within a tree, never changed once assigned."""

import re
import unicodedata

from app.domain.tree import Node, walk

_UMLAUTS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"})
_NON_ALNUM = re.compile(r"[^a-z0-9]+")
_MAX_SLUG = 40


def slugify(title: str) -> str:
    text = unicodedata.normalize("NFKC", title).lower().translate(_UMLAUTS)
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    slug = _NON_ALNUM.sub("-", text).strip("-")[:_MAX_SLUG].strip("-")
    return slug or "knoten"


def make_key(title: str, taken: set[str], next_suffix: dict[str, int] | None = None) -> str:
    """`next_suffix` maps a base to the next suffix not tried yet; sharing one dict across calls keeps them linear
    when many titles share a slug. Keys are the same with or without it."""
    base = f"k-{slugify(title)}"
    tried = next_suffix.get(base) if next_suffix is not None else None
    key = base if tried is None else f"{base}-{tried}"
    n = 2 if tried is None else tried + 1
    while key in taken:
        key, n = f"{base}-{n}", n + 1
    if next_suffix is not None:
        next_suffix[base] = n
    taken.add(key)
    return key


def assign_missing_keys(roots: list[Node], reserved: set[str] | None = None) -> None:
    """Give every node without a key (or with a duplicate key) a fresh one; existing unique keys stay.

    `reserved` keys (e.g. of nodes removed in this request) are never handed out; new keys are added to it."""
    taken: set[str] = set()
    pending: list[Node] = []
    for node, _, _ in walk(roots):
        if node.key and node.key not in taken:
            taken.add(node.key)
        else:
            pending.append(node)
    blocked = taken | (reserved or set())
    next_suffix: dict[str, int] = {}
    for node in pending:
        node.key = make_key(node.title, blocked, next_suffix)
        if reserved is not None:
            reserved.add(node.key)
