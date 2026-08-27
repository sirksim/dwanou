"""The recursive tree model shared by every parser submodule.

One node type for everything -- a hierarchy level, an article, a
paragraph, a list, a list item, a citation, a recital, a formula, a
signature -- because the document structure is genuinely recursive and
variable-depth (codes run five levels of TITRE/CHAPITRE/SECTION deep,
decrees run zero), so hard-coding a fixed chain of container classes
would just have to be undone again for the next document.

`tree.json` (the dump of this model) is a debugging aid, gitignored,
never part of the documented workflow -- see the pipeline spec's design
principle 3.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

ILLEGIBLE_RE = re.compile(r"\[\[\*.*?\*\]\]")


def count_illegible(text: str | None) -> int:
    return len(ILLEGIBLE_RE.findall(text or ""))


@dataclass
class Node:
    type: str
    level: str | None = None           # titre | chapitre | section | soussection
    num_raw: str | None = None         # literal label, e.g. "Article 1er.-"
    num_norm: str | None = None        # ordinal used for eIds, e.g. "1"
    heading: str | None = None
    text: str | None = None
    name: str | None = None            # formula name, e.g. "enactingFormula"
    role: str | None = None            # e.g. "intro" for a paragraph before a list
    children: list["Node"] = field(default_factory=list)
    provenance: dict[str, Any] | None = None
    illegible: int = 0                 # illegible markers in *this node's own* text
    eid: str | None = None             # filled in by eids.py

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {"type": self.type}
        for attr in ("level", "num_raw", "num_norm", "heading", "text", "name", "role", "eid"):
            val = getattr(self, attr)
            if val is not None:
                d[attr] = val
        if self.illegible:
            d["illegible"] = self.illegible
        if self.provenance:
            d["provenance"] = self.provenance
        if self.children:
            d["children"] = [c.to_dict() for c in self.children]
        return d


def total_illegible(node: Node) -> int:
    return node.illegible + sum(total_illegible(c) for c in node.children)


class AmbiguityError(Exception):
    """The parser cannot decide the structure without a human. Per design
    principle 4, this must stop the build with a line number and a
    question -- never guess."""

    def __init__(self, token, message: str):
        self.token = token
        super().__init__(
            f"build: ligne {token.line_no} — impossible de déterminer la structure.\n"
            f"  « {token.raw.strip()} »\n"
            f"  {message}\n"
            f"  Corrigez la mise en ligne dans transcription.txt, ou signalez le cas."
        )


def build_document(tokens) -> Node:
    """Splits the token stream into preface / preamble / body /
    conclusions (spec 3.3) and dispatches each to its builder.

    Imports are local to avoid a circular import: the section builders
    import `Node` / `count_illegible` / `AmbiguityError` from this
    module, so this module cannot import them back at load time.
    """
    from src.parser import hierarchy, lexer, preamble, signatures

    root = Node(type="document")

    idx_authority = _find_first(tokens, {lexer.FORMULA_AUTHORITY})
    preface_tokens = tokens[:idx_authority] if idx_authority is not None else tokens
    root.children.append(preamble.build_preface(preface_tokens))

    if idx_authority is None:
        # No recognisable authority formula at all -- treat the whole
        # document as preface. Later validation will fail loudly on the
        # missing body/act structure rather than silently accepting this.
        return root

    idx_enact = _find_first(tokens, {lexer.FORMULA_ENACT}, start=idx_authority)
    if idx_enact is None:
        raise AmbiguityError(
            tokens[idx_authority],
            "La formule d'autorité a été trouvée, mais aucune formule "
            "d'énaction (DÉCRÈTE / ARRÊTE / ...) ne suit.",
        )
    root.children.append(preamble.build_preamble(tokens[idx_authority : idx_enact + 1]))

    idx_closing = _find_first(tokens, {lexer.CLOSING}, start=idx_enact + 1)
    body_tokens = tokens[idx_enact + 1 : idx_closing] if idx_closing is not None else tokens[idx_enact + 1 :]
    root.children.append(hierarchy.build_body(body_tokens))

    if idx_closing is not None:
        root.children.append(signatures.build_conclusions(tokens[idx_closing:]))

    return root


def _find_first(tokens, kinds: set[str], start: int = 0) -> int | None:
    for idx in range(start, len(tokens)):
        if tokens[idx].kind in kinds:
            return idx
    return None
