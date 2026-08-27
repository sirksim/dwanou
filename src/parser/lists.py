"""Content consumption shared by articles and stray hierarchy-level text:
paragraphs, nested lists, and the intro/wrapUp rule around them.

Nesting ("1° -> a) -> i)") is tracked with a simple family-per-level
scheme: a list stays open while consecutive markers belong to the same
family (num / alpha / roman / dash); a different family appearing right
after an item, with no blank line forcing a new paragraph, is treated as
a nested sub-list under that item.

Known simplification (v1): a single letter that is both a valid Roman
numeral and an ordinary alpha marker (`c`, `d`, `i`, `l`, `m`, `v`, `x`)
is disambiguated by context -- if it appears where an alpha list is
already open, it continues that alpha list rather than starting a
(spurious) Roman one. A first list item can't have this ambiguity
resolved by context, so it defaults to Roman, matching the canonical
Haitian drafting convention where a fresh sub-list under an alpha item
is Roman.
"""

from __future__ import annotations

import re

from src.parser import lexer
from src.tree import Node, count_illegible

_STOP_KINDS = {
    lexer.ARTICLE,
    lexer.HIER_TITRE,
    lexer.HIER_CHAPITRE,
    lexer.HIER_SECTION,
    lexer.HIER_SOUSSECTION,
    lexer.CLOSING,
}

_ITEM_STRIP = {
    lexer.LIST_NUM: re.compile(r"^\s*\d+\s*[.°)]\s+"),
    lexer.LIST_ROMAN: re.compile(r"^\s*[ivxlcdm]+\s*[.)]\s+", re.IGNORECASE),
    lexer.LIST_ALPHA: re.compile(r"^\s*[a-z]\s*[.)]\s+", re.IGNORECASE),
    lexer.LIST_DASH: re.compile(r"^\s*[\-–—•]\s+"),
}


def consume_content(tokens: list, i: int, extra_stop: frozenset = frozenset()) -> tuple[list[Node], int]:
    """Consumes paragraphs and lists until a stop kind or end of tokens.
    Marks a paragraph immediately followed by a list as `role="intro"`,
    per spec 3.2's note that such a paragraph is not a sibling
    paragraph but the list's introduction."""
    stop_kinds = _STOP_KINDS | extra_stop
    children: list[Node] = []
    n = len(tokens)
    while i < n:
        tok = tokens[i]
        if tok.kind in stop_kinds:
            break
        if tok.kind == lexer.BLANK:
            i += 1
            continue
        if tok.kind in lexer.LIST_KINDS:
            list_node, i = _consume_list(tokens, i, stop_kinds)
            if children and children[-1].type == "paragraph" and children[-1].role is None:
                children[-1].role = "intro"
            children.append(list_node)
            continue
        para, i = _consume_paragraph(tokens, i, stop_kinds)
        children.append(para)
    return children, i


def _consume_paragraph(tokens: list, i: int, stop_kinds: frozenset) -> tuple[Node, int]:
    n = len(tokens)
    parts: list[str] = []
    lines: list[int] = []
    while i < n:
        tok = tokens[i]
        if tok.kind == lexer.BLANK or tok.kind in stop_kinds or tok.kind in lexer.LIST_KINDS:
            break
        parts.append(tok.text)
        lines.extend(tok.lines)
        i += 1
    text = " ".join(parts)
    node = Node(type="paragraph", text=text, illegible=count_illegible(text))
    node.provenance = {"lines": lines}
    return node, i


def _resolve_marker_kind(tok, family: str | None) -> str:
    """Context-based disambiguation for single-letter Roman/alpha
    collisions -- see the module docstring."""
    if tok.kind == lexer.LIST_ROMAN and family == lexer.LIST_ALPHA and tok.num and len(tok.num) == 1:
        return lexer.LIST_ALPHA
    return tok.kind


def _consume_list(
    tokens: list, i: int, stop_kinds: frozenset, ancestor_families: tuple[str, ...] = ()
) -> tuple[Node, int]:
    list_node = Node(type="list")
    n = len(tokens)
    family: str | None = None

    while i < n:
        tok = tokens[i]
        if tok.kind == lexer.BLANK:
            i += 1
            continue
        if tok.kind in stop_kinds:
            break
        if tok.kind not in lexer.LIST_KINDS:
            break  # plain text closes this list; caller decides what it means

        effective_kind = _resolve_marker_kind(tok, family)
        if family is None:
            family = effective_kind
        elif effective_kind != family:
            if effective_kind in ancestor_families:
                # This marker belongs to an enclosing list (e.g. "1° ->
                # a),b) -> 3°"): stop here without consuming it, so the
                # ancestor's own loop picks it up as its next item.
                break
            if list_node.children:
                # A new marker family right after an item, no blank line
                # forcing a fresh paragraph: nest it under that item.
                nested, i = _consume_list(tokens, i, stop_kinds, ancestor_families + (family,))
                list_node.children[-1].children.append(nested)
                continue
            break

        strip_pattern = _ITEM_STRIP[tok.kind]
        # num_raw is just the marker ("1°", "a)"), matched against `raw`
        # so the whole line's content doesn't end up duplicated into
        # both <num> and <p> (spec: num_raw is the literal label only).
        raw_label_match = strip_pattern.match(tok.raw)
        num_raw = raw_label_match.group(0).strip() if raw_label_match else tok.raw.strip()

        item = Node(type="item", num_raw=num_raw, num_norm=(tok.num or "").strip())
        item.text = strip_pattern.sub("", tok.text, count=1).strip()
        item.illegible = count_illegible(item.text)
        item.provenance = {"lines": list(tok.lines)}
        i += 1

        while i < n and tokens[i].kind == lexer.TEXT:
            item.text = f"{item.text} {tokens[i].text}".strip()
            item.illegible = count_illegible(item.text)
            item.provenance["lines"].extend(tokens[i].lines)
            i += 1

        list_node.children.append(item)

    return list_node, i
