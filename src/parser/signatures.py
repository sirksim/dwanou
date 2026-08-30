"""Conclusions: the closing formula ("Donné au/à ...") and the block of
signatures that follows it (spec 3.3 / 3.5)."""

from __future__ import annotations

import re

from src.parser import lexer
from src.parser.preamble import _char_spans, _field_leaf, _leftover_leaves
from src.tree import Node, count_illegible

_RE_IMPRIME = re.compile(r"Achev[ée]\s+d'imprimer\s+par", re.IGNORECASE)
_RE_ISSN = re.compile(r"\bISSN\s*:?\s*", re.IGNORECASE)
_RE_DEPOT = re.compile(r"D[ée]p[ôo]t\s+l[ée]gal\s*:?\s*", re.IGNORECASE)
_RE_COPYRIGHT = re.compile(r"©?\s*Tous\s+droits\s+r[ée]serv[ée]s\s+(?P<year>\d{4})", re.IGNORECASE)
_RE_PRESSES_NATIONALES = re.compile(r"\bPRESSES\s+NATIONALES\b", re.IGNORECASE)
_RE_BP = re.compile(r"\bB\.?P\.?\s*:?\s*", re.IGNORECASE)
_RE_TEL = re.compile(r"\bT[ée]l\.?\s*:?\s*", re.IGNORECASE)
_RE_EMAIL = re.compile(r"\bE-?mail\s*:?\s*", re.IGNORECASE)
_RE_SITE = re.compile(r"\bSite\s+Web\s*:?\s*", re.IGNORECASE)
_RE_TIRAGE = re.compile(r"\bTirage\s*:?\s*", re.IGNORECASE)


def _colophon_present(text: str) -> bool:
    return bool(_RE_IMPRIME.search(text) and _RE_PRESSES_NATIONALES.search(text))


def _parse_colophon(text: str, spans) -> list[Node]:
    if not _colophon_present(text):
        return []

    consumed: list[tuple[int, int]] = []
    leaves: list[tuple[int, Node]] = []
    pos = 0

    def field(name, value, start, end):
        leaves.append((start, _field_leaf("colophon_field", name, value, spans, start, end)))

    m_imprime = _RE_IMPRIME.search(text, pos)
    if m_imprime:
        consumed.append((m_imprime.start(), m_imprime.end()))
        pos = m_imprime.end()

    m_issn = _RE_ISSN.search(text, pos)
    if m_imprime and m_issn:
        val_start, val_end = pos, m_issn.start()
        if text[val_start:val_end].strip():
            field("printer_statement", text[val_start:val_end], val_start, val_end)
            consumed.append((val_start, val_end))
    if m_issn:
        consumed.append((m_issn.start(), m_issn.end()))
        pos = m_issn.end()

    m_depot = _RE_DEPOT.search(text, pos)
    if m_issn and m_depot:
        field("issn", text[pos : m_depot.start()], pos, m_depot.start())
        consumed.append((pos, m_depot.start()))
    if m_depot:
        consumed.append((m_depot.start(), m_depot.end()))
        pos = m_depot.end()

    m_copyright = _RE_COPYRIGHT.search(text, pos)
    if m_depot and m_copyright:
        val_start, val_end = pos, m_copyright.start()
        val = text[val_start:val_end]
        num_m = re.match(r"\s*([\w\-]+)\s*(.*)", val)
        if num_m:
            n_start = val_start + num_m.start(1)
            n_end = val_start + num_m.end(1)
            field("depot_legal_number", num_m.group(1), n_start, n_end)
            if num_m.group(2).strip():
                i_start = val_start + num_m.start(2)
                field("depot_legal_institution", num_m.group(2), i_start, val_end)
        consumed.append((val_start, val_end))
    if m_copyright:
        consumed.append((m_copyright.start(), m_copyright.end()))
        field("copyright_year", m_copyright.group("year"), m_copyright.start("year"), m_copyright.end("year"))
        pos = m_copyright.end()

    m_pn = _RE_PRESSES_NATIONALES.search(text, pos)
    if m_pn:
        consumed.append((m_pn.start(), m_pn.end()))
        field("publisher_name", m_pn.group(0), m_pn.start(), m_pn.end())
        pos = m_pn.end()

    m_bp = _RE_BP.search(text, pos)
    if m_pn and m_bp:
        val_start, val_end = pos, m_bp.start()
        val = text[val_start:val_end].strip()
        if val:
            search_from = val_start
            for idx, addr in enumerate((a for a in re.split(r"\s+\.\s+", val) if a.strip()), start=1):
                a_start = text.index(addr, search_from, val_end)
                field(f"address_{idx}", addr, a_start, a_start + len(addr))
                search_from = a_start + len(addr)
            consumed.append((val_start, val_end))
    if m_bp:
        consumed.append((m_bp.start(), m_bp.end()))
        pos = m_bp.end()

    m_tel = _RE_TEL.search(text, pos)
    if m_bp and m_tel:
        field("po_box", text[pos : m_tel.start()], pos, m_tel.start())
        consumed.append((pos, m_tel.start()))
    if m_tel:
        consumed.append((m_tel.start(), m_tel.end()))
        pos = m_tel.end()

    m_email = _RE_EMAIL.search(text, pos)
    if m_tel and m_email:
        val_start, val_end = pos, m_email.start()
        val = text[val_start:val_end].strip()
        field("phone_raw", val, val_start, val_end)
        search_from = val_start
        for idx, phone in enumerate((p for p in re.split(r"\s*[;:]\s*", val) if p.strip()), start=1):
            p_start = text.index(phone, search_from, val_end)
            field(f"phone_{idx}", phone, p_start, p_start + len(phone))
            search_from = p_start + len(phone)
        consumed.append((val_start, val_end))
    if m_email:
        consumed.append((m_email.start(), m_email.end()))
        pos = m_email.end()

    m_site = _RE_SITE.search(text, pos)
    if m_email and m_site:
        field("email", text[pos : m_site.start()], pos, m_site.start())
        consumed.append((pos, m_site.start()))
    if m_site:
        consumed.append((m_site.start(), m_site.end()))
        pos = m_site.end()

    m_tirage = _RE_TIRAGE.search(text, pos)
    if m_site and m_tirage:
        field("website", text[pos : m_tirage.start()], pos, m_tirage.start())
        consumed.append((pos, m_tirage.start()))
    if m_tirage:
        consumed.append((m_tirage.start(), m_tirage.end()))
        pos = m_tirage.end()
        tail_start = pos
        tail = text[tail_start:].strip()
        if tail:
            t_start = tail_start + text[tail_start:].index(tail)
            field("print_run", tail, t_start, t_start + len(tail))
            consumed.append((t_start, t_start + len(tail)))

    leaves.extend(_leftover_leaves("colophon_field", text, consumed, spans))
    leaves.sort(key=lambda pair: pair[0])
    return [n for _, n in leaves]


def build_conclusions(tokens: list) -> Node:
    node = Node(type="conclusions")
    if not tokens:
        return node

    closing = Node(type="formula", name="closing", text=tokens[0].text)
    closing.illegible = count_illegible(closing.text)
    closing.provenance = {"lines": list(tokens[0].lines)}
    node.children.append(closing)

    i, n = 1, len(tokens)
    while i < n and tokens[i].kind not in (lexer.SIGNATURE_ROLE, lexer.BLANK):
        closing.text = f"{closing.text} {tokens[i].text}".strip()
        closing.illegible = count_illegible(closing.text)
        closing.provenance["lines"].extend(tokens[i].lines)
        i += 1

    signatures = Node(type="signature_container")
    current: Node | None = None
    trailing: list = []
    while i < n:
        tok = tokens[i]
        if tok.kind == lexer.BLANK:
            current = None
            i += 1
            continue
        if tok.kind == lexer.SIGNATURE_ROLE:
            # `heading` carries the role line; `text` accumulates the
            # person's name from whatever follows it (spec's
            # <signature><role/><person/> split).
            current = Node(type="signature", heading=tok.text, text="")
            current.illegible = count_illegible(current.heading)
            current.provenance = {"lines": list(tok.lines)}
            signatures.children.append(current)
            i += 1
            continue
        if current is not None:
            current.text = f"{current.text} {tok.text}".strip()
            current.illegible += count_illegible(tok.text)
            current.provenance["lines"].extend(tok.lines)
        else:
            trailing.append(tok)
        i += 1

    if signatures.children:
        node.children.append(signatures)

    if trailing:
        text, spans = _char_spans(trailing)
        node.children.extend(_parse_colophon(text, spans))

    return node
