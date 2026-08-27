"""Validation gates run before output.xml is written (spec 3.7).

Rules 4 (`refersTo` -> declared TLC) and 5 (eId stability) are handled
elsewhere: rule 5 by `eids.check_stability`, which must run before this
module is even reached; rule 4 is a no-op in this build because no
`refersTo` is ever emitted (ontology injection is out of scope -- spec
step 5). Everything else runs here, in the order the spec lists them.
"""

from __future__ import annotations

from pathlib import Path

from lxml import etree

from src.tree import Node, total_illegible

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "schema" / "akomantoso30.xsd"

_schema_cache: etree.XMLSchema | None = None


class ValidationError(Exception):
    pass


def _schema() -> etree.XMLSchema:
    global _schema_cache
    if _schema_cache is None:
        _schema_cache = etree.XMLSchema(etree.parse(str(SCHEMA_PATH)))
    return _schema_cache


def check_well_formed(xml_bytes: bytes) -> etree._Element:
    """Rule 1. Re-parses the serialized bytes rather than trusting the
    in-memory tree, so this is a genuine gate and not an assumption."""
    try:
        return etree.fromstring(xml_bytes)
    except etree.XMLSyntaxError as e:
        raise ValidationError(f"build: le XML généré n'est pas bien formé : {e}") from e


def check_schema(root: etree._Element) -> None:
    """Rule 2."""
    schema = _schema()
    if not schema.validate(root):
        errors = "\n".join(f"  - ligne {e.line} : {e.message}" for e in schema.error_log)
        raise ValidationError(
            f"build: le XML généré ne respecte pas le schéma Akoma Ntoso 3.0 :\n{errors}"
        )


def check_internal_refs(root: etree._Element) -> None:
    """Rule 3: every internal `href="#..."` must resolve to an eId
    actually present in the document."""
    known = {el.get("eId") for el in root.iter() if el.get("eId")}
    broken = sorted(
        {el.get("href") for el in root.iter() if (el.get("href") or "").startswith("#")}
        - {f"#{eid}" for eid in known}
    )
    if broken:
        listing = "\n".join(f"  - {h}" for h in broken)
        raise ValidationError(f"build: références internes non résolues :\n{listing}")


def check_eid_uniqueness(root: etree._Element) -> None:
    """Rule 6, checked against the actual serialized document -- not
    just the tracked tree nodes -- since a few eIds (e.g. an article's
    `<content>` wrapper) are synthesised directly in akn.py and never
    pass through eids.assign()."""
    seen: dict[str, int] = {}
    for el in root.iter():
        eid = el.get("eId")
        if eid:
            seen[eid] = seen.get(eid, 0) + 1
    dupes = sorted(eid for eid, count in seen.items() if count > 1)
    if dupes:
        listing = "\n".join(f"  - {e}" for e in dupes)
        raise ValidationError(f"build: eIds en double dans le document final :\n{listing}")


def check_article_numbering(doc: Node) -> list[str]:
    """Rule 7: warn, don't fail -- gazettes do skip numbers."""
    nums: list[int] = []

    def walk(node: Node) -> None:
        if node.type == "article" and node.num_norm and node.num_norm.isdigit():
            nums.append(int(node.num_norm))
        for c in node.children:
            walk(c)

    walk(doc)
    warnings = []
    for prev, cur in zip(nums, nums[1:]):
        if cur - prev > 1:
            warnings.append(
                f"saut de numérotation entre l'article {prev} et l'article {cur} "
                "(les gazettes sautent parfois des numéros -- vérifiez que ce n'en est pas une erreur)"
            )
    return warnings


def check_transcription_status(doc: Node, meta: dict) -> None:
    """Any document containing `[[*...*]]` is capped at 'transcrite':
    an unread word in a legal provision is a known defect, not a
    finished state (spec's Transcription status table)."""
    illegible = total_illegible(doc)
    status = (meta.get("transcription") or {}).get("status", "brute")
    if illegible > 0 and status == "verifiee":
        raise ValidationError(
            "build: meta.yaml déclare transcription.status: verifiee, mais le document "
            f"contient encore {illegible} passage(s) illisible(s) ([[*...*]]).\n"
            "  Un mot non lu dans un texte de loi est un défaut connu, pas un état fini.\n"
            "  Corrigez transcription.txt, ou repassez le statut à 'transcrite'."
        )


def run_all(xml_bytes: bytes, doc: Node, meta: dict) -> list[str]:
    """Runs every gate in spec 3.7 order and returns non-fatal warnings."""
    root = check_well_formed(xml_bytes)
    check_schema(root)
    check_eid_uniqueness(root)
    check_internal_refs(root)
    return check_article_numbering(doc)
