"""Preface (title block) and preamble (citations/recitals/formulas)
parsing, spec 3.3. Citations and recitals keep their kinds distinct --
never flattened into generic paragraphs -- because AKN encodes that
distinction and flattening it would lose real legal structure.
"""

from __future__ import annotations

import re

from src.parser import lexer
from src.tree import Node, count_illegible

_FORMULA_NAMES = {
    lexer.FORMULA_REPORT: "rapport",
    lexer.FORMULA_DELIB: "deliberation",
    lexer.FORMULA_AUTHORITY: "enactingAuthority",
    lexer.FORMULA_ENACT: "enactingFormula",
}

# --- shared anchor-extraction primitives ------------------------------------
#
# The masthead (this module) and the trailing colophon (src/parser/
# signatures.py) are both a stable sequence of known phrases wrapping
# variable values, OCR'd onto a different number of physical lines in
# every document. Both extract by joining the token stream into one
# string (as build_preface always has) and walking a sequence of regex
# anchors forward with an advancing cursor, taking the text *between*
# two anchors as the preceding field's value -- never a line-by-line
# state machine, since the same content wraps differently per document.
#
# This is deliberately best-effort: a missing or out-of-order anchor
# just means that field isn't found, not an error -- decorative front/
# back matter has nowhere near the structural stakes of the body's
# AmbiguityError-worthy ambiguities, and the point of this feature is to
# never lose data, not to guarantee a perfect parse. Whatever isn't
# claimed by a recognized anchor is preserved as an "unrecognized" leaf.


def _char_spans(tokens: list) -> tuple[str, list[tuple[int, int, object]]]:
    """Joins token.text with single spaces (the same string build_preface
    has always produced), and returns each token's [start, end) offset
    into that string, so an extracted field's char span can be mapped
    back to the source line numbers that produced it."""
    parts: list[str] = []
    spans: list[tuple[int, int, object]] = []
    pos = 0
    for i, tok in enumerate(tokens):
        if i:
            pos += 1  # the joining space
        start = pos
        parts.append(tok.text)
        pos += len(tok.text)
        spans.append((start, pos, tok))
    return " ".join(parts), spans


def _provenance_lines(spans: list[tuple[int, int, object]], start: int, end: int) -> list[int] | None:
    lines = sorted({ln for s, e, tok in spans if e > start and s < end for ln in tok.lines})
    return lines or None


def _field_leaf(node_type: str, name: str, value: str, spans, start: int, end: int) -> Node:
    value = value.strip(" .:-")
    leaf = Node(type=node_type, name=name, text=value)
    leaf.illegible = count_illegible(value)
    leaf.provenance = {"lines": lines} if (lines := _provenance_lines(spans, start, end)) else None
    return leaf


def _leftover_leaves(node_type: str, text: str, consumed: list[tuple[int, int]], spans) -> list[tuple[int, Node]]:
    """Everything not claimed by any anchor/field -- before the first,
    after the last, or in a gap between two -- as one leaf per gap,
    named "unrecognized". Never raises, never drops anything."""
    consumed = sorted(consumed)
    merged: list[list[int]] = []
    for s, e in consumed:
        if merged and s <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    prev_end = 0
    gaps: list[tuple[int, int]] = []
    for s, e in merged:
        if s > prev_end:
            gaps.append((prev_end, s))
        prev_end = max(prev_end, e)
    if prev_end < len(text):
        gaps.append((prev_end, len(text)))

    leaves: list[tuple[int, Node]] = []
    for g_start, g_end in gaps:
        raw = text[g_start:g_end]
        trimmed = raw.strip()
        if trimmed:
            a_start = g_start + raw.index(trimmed)
            leaves.append((a_start, _field_leaf(node_type, "unrecognized", trimmed, spans, a_start, a_start + len(trimmed))))
    return leaves


# --- masthead anchors --------------------------------------------------------

_RE_LE_MONITEUR = re.compile(r"\bLe\s+Moniteur\b", re.IGNORECASE)
_RE_PARAISSANT = re.compile(r"\bParaissant\s+du\s+Lundi\s+au\s+Vendredi\b", re.IGNORECASE)
_RE_JOURNAL_OFFICIEL = re.compile(
    r"\bJOURNAL\s+OFFICIEL\s+DE\s+LA\s+R[ÉE]PUBLIQUE\s+D'{1,2}HA[ÏI]TI\b", re.IGNORECASE
)
_RE_DIRECTEUR_GENERAL = re.compile(r"\bDirecteur\s+G[ée]n[ée]ral\b", re.IGNORECASE)
_RE_ANNEE_LINE = re.compile(
    r"(?P<annee>\d{1,4})\s*e?\s+Ann[ée]e\s*-?\s*"
    r"(?P<issue>Sp[ée]cial\s+N[°ºo]\.?\s*[\w\-]+)\s+"
    r"(?P<place>[A-ZÉÈÀÂÎÔÛÇ][A-ZÉÈÀÂÎÔÛÇ\- ]*?)\s+"
    r"(?P<weekday>Lundi|Mardi|Mercredi|Jeudi|Vendredi|Samedi|Dimanche)\s+"
    r"(?P<day>\d{1,2})\s+(?P<month>[A-Za-zÀ-ÿ]+)\s+(?P<year>\d{4})",
    re.IGNORECASE,
)
_RE_SOMMAIRE = re.compile(r"\bSOMMAIRE\b", re.IGNORECASE)
_RE_DOC_TYPE = re.compile(r"\b(D[ÉE]CRET|ARR[ÊE]T[ÉE]|LOI|ORDONNANCE)\b", re.IGNORECASE)
_RE_NUMERO_SPECIAL = re.compile(r"\bNUM[ÉE]RO\s+SP[ÉE]CIAL\b", re.IGNORECASE)
_RE_MOTTO = re.compile(r"LIBERT[ÉE]\W*[ÉE]GALIT[ÉE]\W*FRATERNIT[ÉE]", re.IGNORECASE)
_RE_REPUBLIQUE = re.compile(r"R[ÉE]PUBLIQUE\s+D'{1,2}HA[ÏI]TI", re.IGNORECASE)

# Rendered into the XML as <block name="..."> inside <preface> (see
# src/akn.py) -- the legal act's own front-page letterhead content, with
# no native AKN element. Everything else stays Python/tree.json-only:
# either already owned by meta.yaml (année/issue/place/weekday/date/doc
# type, filled in by hand), or pure pagination furniture (SOMMAIRE/
# NUMÉRO SPÉCIAL markers, the redundant second title/type, unrecognized).
MASTHEAD_RENDERED_NAMES = ("tagline", "journal_officiel", "director_general", "motto", "republique")


def _masthead_present(text: str) -> bool:
    return bool(
        _RE_ANNEE_LINE.search(text)
        and _RE_NUMERO_SPECIAL.search(text)
        and _RE_MOTTO.search(text)
        and _RE_REPUBLIQUE.search(text)
    )


def _parse_masthead(text: str, spans) -> list[Node]:
    if not _masthead_present(text):
        return []

    consumed: list[tuple[int, int]] = []
    leaves: list[tuple[int, Node]] = []
    pos = 0

    def field(name, value, start, end):
        leaves.append((start, _field_leaf("masthead_field", name, value, spans, start, end)))

    def marker(pattern, name):
        nonlocal pos
        m = pattern.search(text, pos)
        if m:
            consumed.append((m.start(), m.end()))
            field(name, m.group(0), m.start(), m.end())
            pos = m.end()
        return m

    marker(_RE_LE_MONITEUR, "gazette_masthead_name")
    marker(_RE_PARAISSANT, "tagline")
    marker(_RE_JOURNAL_OFFICIEL, "journal_officiel")

    m_directeur = _RE_DIRECTEUR_GENERAL.search(text, pos)
    if m_directeur:
        consumed.append((m_directeur.start(), m_directeur.end()))
        pos = m_directeur.end()

    m_annee = _RE_ANNEE_LINE.search(text, pos)
    if m_directeur and m_annee:
        name_val = text[m_directeur.end() : m_annee.start()].strip(" -")
        if name_val:
            consumed.append((m_directeur.end(), m_annee.start()))
            field("director_general", name_val, m_directeur.end(), m_annee.start())
    if m_annee:
        consumed.append((m_annee.start(), m_annee.end()))
        for group, name in (("annee", "annee_raw"), ("issue", "issue_raw"), ("place", "place"), ("weekday", "weekday")):
            field(name, m_annee.group(group), m_annee.start(group), m_annee.end(group))
        field("date_raw", text[m_annee.start("day") : m_annee.end("year")], m_annee.start("day"), m_annee.end("year"))
        pos = m_annee.end()

    marker(_RE_SOMMAIRE, "sommaire_marker")

    m_doctype1 = _RE_DOC_TYPE.search(text, pos)
    if m_doctype1:
        consumed.append((m_doctype1.start(), m_doctype1.end()))
        field("doc_type_label", m_doctype1.group(0), m_doctype1.start(), m_doctype1.end())
        pos = m_doctype1.end()

    m_numero = _RE_NUMERO_SPECIAL.search(text, pos)
    if m_doctype1 and m_numero:
        t_start, t_end = m_doctype1.end(), m_numero.start()
        title_val = text[t_start:t_end].strip()
        if title_val:
            consumed.append((t_start, t_end))
            field("title", title_val, t_start, t_end)
    if m_numero:
        consumed.append((m_numero.start(), m_numero.end()))
        field("numero_special_marker", m_numero.group(0), m_numero.start(), m_numero.end())
        pos = m_numero.end()

    marker(_RE_MOTTO, "motto")
    marker(_RE_REPUBLIQUE, "republique")

    m_doctype2 = _RE_DOC_TYPE.search(text, pos)
    if m_doctype2:
        consumed.append((m_doctype2.start(), m_doctype2.end()))
        field("doc_type_label_repeat", m_doctype2.group(0), m_doctype2.start(), m_doctype2.end())
        pos = m_doctype2.end()
        tail = text[pos:]
        stripped = tail.strip()
        if stripped:
            t2_start = pos + tail.index(stripped)
            consumed.append((t2_start, t2_start + len(stripped)))
            field("title_repeat", stripped, t2_start, t2_start + len(stripped))

    leaves.extend(_leftover_leaves("masthead_field", text, consumed, spans))
    leaves.sort(key=lambda pair: pair[0])
    return [n for _, n in leaves]


def build_preface(tokens: list) -> Node:
    node = Node(type="preface")
    content_tokens = [t for t in tokens if t.kind != lexer.BLANK]
    if content_tokens:
        node.heading = " ".join(t.text for t in content_tokens)
        node.illegible = count_illegible(node.heading)
        node.provenance = {"lines": [ln for t in content_tokens for ln in t.lines]}
        text, spans = _char_spans(content_tokens)
        node.children = _parse_masthead(text, spans)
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
