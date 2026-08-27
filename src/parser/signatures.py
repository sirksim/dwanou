"""Conclusions: the closing formula ("Donné au/à ...") and the block of
signatures that follows it (spec 3.3 / 3.5)."""

from __future__ import annotations

from src.parser import lexer
from src.tree import Node, count_illegible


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
        i += 1

    if signatures.children:
        node.children.append(signatures)
    return node
