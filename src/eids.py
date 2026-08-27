"""eId generation and the stability check (spec 3.4).

eIds are public URLs once published, so this module has one job above
all others: never let an eId silently change shape between builds.
Removed or renamed eIds abort the build unless `meta.yaml` carries an
explicit `eid_aliases` entry for each one.
"""

from __future__ import annotations

from pathlib import Path

from src.tree import Node

_LEVEL_PREFIX = {"titre": "tit", "chapitre": "chp", "section": "sec", "soussection": "ssec"}


def _family_key(node: Node) -> str:
    if node.type == "paragraph":
        return "intro" if node.role == "intro" else "paragraph_plain"
    return node.type


def _segment_for(node: Node, idx: int) -> str | None:
    if node.type == "hierarchy":
        return f"{_LEVEL_PREFIX[node.level]}_{node.num_norm}"
    if node.type == "article":
        return f"art_{node.num_norm}"
    if node.type == "list":
        return f"list_{idx}"
    if node.type == "item":
        return f"item_{idx}"
    if node.type == "citation_container":
        return f"cits_{idx}"
    if node.type == "citation":
        return f"cit_{idx}"
    if node.type == "recital_container":
        return f"recs_{idx}"
    if node.type == "recital":
        return f"rec_{idx}"
    if node.type == "formula":
        # Only enactingAuthority/enactingFormula render as a real AKN
        # <formula> element (eId required there); the rest render as
        # <block> (eId optional). Assigning one here regardless is
        # harmless -- akn.py simply doesn't use it for the <block> case.
        #
        # Keyed by semantic name, not position: `preamble` and
        # `conclusions` are both transparent containers (no path
        # segment of their own), so a closing formula and an enacting
        # formula would otherwise collide on the same "formula_1".
        return f"formula_{node.name or idx}"
    if node.type == "signature_container":
        return f"signatures_{idx}"
    if node.type == "signature":
        return f"sig_{idx}"
    if node.type == "paragraph" and node.role == "intro":
        return f"intro_{idx}"
    return None  # not individually addressable: document/preface/preamble/body/conclusions/plain paragraph


def _walk(node: Node, parent_path: list[str], pairs: list[tuple[str, Node]]) -> None:
    counters: dict[str, int] = {}
    for child in node.children:
        key = _family_key(child)
        counters[key] = counters.get(key, 0) + 1
        segment = _segment_for(child, counters[key])
        path = parent_path + [segment] if segment else parent_path
        if segment:
            child.eid = "__".join(path)
            pairs.append((child.eid, child))
        _walk(child, path, pairs)


def assign(root: Node) -> dict[str, Node]:
    """Walks the tree and assigns every addressable node its eId,
    deterministically from `num_norm` and position -- never from
    OCR/typography details that could shift between builds.

    Collects (eid, node) pairs rather than building the map in place,
    so that two nodes colliding on the same eId can't silently
    overwrite one another before the collision is even noticed."""
    pairs: list[tuple[str, Node]] = []
    _walk(root, [], pairs)

    eid_map: dict[str, Node] = {}
    dupes: list[str] = []
    for eid, node in pairs:
        if eid in eid_map:
            dupes.append(eid)
        eid_map[eid] = node
    if dupes:
        raise DuplicateEidError(sorted(set(dupes)))
    return eid_map


class DuplicateEidError(Exception):
    def __init__(self, dupes: list[str]):
        self.dupes = dupes
        listing = "\n".join(f"  - {e}" for e in dupes)
        super().__init__(f"build: eIds en double :\n{listing}")


class StabilityError(Exception):
    def __init__(self, removed: set[str]):
        self.removed = removed
        listing = "\n".join(f"  - {e}" for e in sorted(removed))
        super().__init__(
            "build: des eIds déjà publiés ont disparu ou changé de nom :\n"
            f"{listing}\n"
            "  Ajoutez un alias explicite dans meta.yaml (eid_aliases) pour chacun\n"
            "  avant de continuer, ou restaurez ces eIds si c'est un accident.\n"
            "  eid_aliases:\n"
            "    <ancien_eid>: <nouvel_eid>   # ex: parser fix, ancre préservée"
        )


def load_lock(path: Path) -> set[str]:
    if not path.exists():
        return set()
    return {line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()}


def write_lock(eid_map: dict[str, Node], path: Path) -> None:
    path.write_text("\n".join(sorted(eid_map)) + "\n", encoding="utf-8")


def check_stability(eid_map: dict[str, Node], lock_path: Path, meta: dict | None) -> dict:
    old = load_lock(lock_path)
    new = set(eid_map)
    removed = old - new
    added = new - old
    aliases = (meta or {}).get("eid_aliases") or {}
    unresolved = removed - set(aliases.keys())
    if unresolved:
        raise StabilityError(unresolved)
    return {"added": sorted(added), "removed": sorted(removed), "unchanged": len(old & new)}
