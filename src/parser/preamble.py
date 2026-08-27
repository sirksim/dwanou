"""Preface (title block) and preamble (citations/recitals/formulas)
parsing, spec 3.3. Citations and recitals keep their kinds distinct --
never flattened into generic paragraphs -- because AKN encodes that
distinction and flattening it would lose real legal structure.
"""

from __future__ import annotations

from src.parser import lexer
from src.tree import Node, count_illegible

_FORMULA_NAMES = {
    lexer.FORMULA_REPORT: "rapport",
    lexer.FORMULA_DELIB: "deliberation",
    lexer.FORMULA_AUTHORITY: "enactingAuthority",
    lexer.FORMULA_ENACT: "enactingFormula",
}


def build_preface(tokens: list) -> Node:
    node = Node(type="preface")
    content_tokens = [t for t in tokens if t.kind != lexer.BLANK]
    if content_tokens:
        node.heading = " ".join(t.text for t in content_tokens)
        node.illegible = count_illegible(node.heading)
        node.provenance = {"lines": [ln for t in content_tokens for ln in t.lines]}
    return node


def _new_leaf(node_type: str, tok) -> Node:
    leaf = Node(type=node_type, text=tok.text, illegible=count_illegible(tok.text))
    leaf.provenance = {"lines": list(tok.lines)}
    return leaf


def build_preamble(tokens: list) -> Node:
    node = Node(type="preamble")
    citations = Node(type="citation_container")
    recitals = Node(type="recital_container")
    formulas: list[Node] = []
    open_target: Node | None = None

    for tok in tokens:
        if tok.kind == lexer.BLANK:
            open_target = None
            continue
        if tok.kind == lexer.CITATION:
            open_target = _new_leaf("citation", tok)
            citations.children.append(open_target)
            continue
        if tok.kind == lexer.RECITAL:
            open_target = _new_leaf("recital", tok)
            recitals.children.append(open_target)
            continue
        if tok.kind in _FORMULA_NAMES:
            open_target = _new_leaf("formula", tok)
            open_target.name = _FORMULA_NAMES[tok.kind]
            formulas.append(open_target)
            continue
        # A plain line continues whichever citation/recital/formula is
        # currently open -- gazette text regularly wraps these onto a
        # following line with no marker of its own.
        if open_target is not None:
            open_target.text = f"{open_target.text} {tok.text}".strip()
            open_target.illegible = count_illegible(open_target.text)
            open_target.provenance["lines"].extend(tok.lines)

    if citations.children:
        node.children.append(citations)
    if recitals.children:
        node.children.append(recitals)
    node.children.extend(formulas)
    return node
