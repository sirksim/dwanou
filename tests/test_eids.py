import pytest

from src import eids
from src.tree import Node


def _sample_tree():
    art1 = Node(type="article", num_norm="1")
    art2 = Node(type="article", num_norm="2")
    body = Node(type="body", children=[art1, art2])
    return Node(type="document", children=[body])


def test_assign_gives_stable_deterministic_ids():
    tree = _sample_tree()
    eid_map = eids.assign(tree)
    assert set(eid_map) == {"art_1", "art_2"}


def test_duplicate_eids_raise():
    art_a = Node(type="article", num_norm="1")
    art_b = Node(type="article", num_norm="1")  # same num_norm -> same eId
    # Force a collision by putting both directly under two different,
    # non-path-contributing containers (mirrors the real formula_closing
    # vs formula_enactingAuthority bug this module once had).
    root = Node(type="document", children=[
        Node(type="preface", children=[]),
    ])
    body1 = Node(type="body", children=[art_a])
    body2 = Node(type="body", children=[art_b])
    root.children.extend([body1, body2])
    with pytest.raises(eids.DuplicateEidError):
        eids.assign(root)


def test_stability_check_passes_with_no_lock(tmp_path):
    tree = _sample_tree()
    eid_map = eids.assign(tree)
    result = eids.check_stability(eid_map, tmp_path / "eids.lock", meta=None)
    assert result["removed"] == []
    assert sorted(result["added"]) == ["art_1", "art_2"]


def test_stability_check_aborts_on_unaliased_removal(tmp_path):
    lock = tmp_path / "eids.lock"
    lock.write_text("art_1\nart_2\nart_3\n", encoding="utf-8")

    tree = _sample_tree()  # only has art_1, art_2 -- art_3 disappeared
    eid_map = eids.assign(tree)
    with pytest.raises(eids.StabilityError) as exc_info:
        eids.check_stability(eid_map, lock, meta=None)
    assert exc_info.value.removed == {"art_3"}


def test_stability_check_allows_removal_with_alias(tmp_path):
    lock = tmp_path / "eids.lock"
    lock.write_text("art_1\nart_2\nart_3\n", encoding="utf-8")

    tree = _sample_tree()
    eid_map = eids.assign(tree)
    meta = {"eid_aliases": {"art_3": "art_2__p_1"}}
    result = eids.check_stability(eid_map, lock, meta)
    assert result["removed"] == ["art_3"]


def test_formula_closing_and_enacting_dont_collide():
    """Regression test: preamble and conclusions are both transparent
    containers, so a closing formula and an enacting formula used to
    collide on the same 'formula_1'."""
    authority = Node(type="formula", name="enactingAuthority")
    enact = Node(type="formula", name="enactingFormula")
    preamble = Node(type="preamble", children=[authority, enact])
    closing = Node(type="formula", name="closing")
    conclusions = Node(type="conclusions", children=[closing])
    tree = Node(type="document", children=[preamble, conclusions])

    eid_map = eids.assign(tree)  # must not raise DuplicateEidError
    assert len(eid_map) == 3
