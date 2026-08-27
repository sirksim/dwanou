"""Article parsing: number normalisation + content (spec 3.2 / 3.5)."""

from __future__ import annotations

import re

from src.parser.lists import consume_content
from src.tree import Node, count_illegible

_ARTICLE_RE = re.compile(
    r"^\s*(?:Article|Art\.?)\s+(1er|premier|\d+)\s*(bis|ter|quater)?\s*[.\-–—:]*\s*",
    re.IGNORECASE,
)


def normalize_article_num(ordinal: str, suffix: str | None) -> str:
    low = ordinal.strip().lower()
    base = "1" if low in ("1er", "premier") else ordinal.strip()
    return f"{base}_{suffix.lower()}" if suffix else base


def consume_article(tokens: list, i: int) -> tuple[Node, int]:
    tok = tokens[i]
    m = _ARTICLE_RE.match(tok.text)
    ordinal = m.group(1) if m else (tok.num or "")
    suffix = m.group(2) if m else None

    # num_raw is just the literal label ("Article 2.-"), not the whole
    # line -- matched against `raw` (not the normalised `text`) so it
    # preserves the label's original spacing/casing.
    raw_label_match = _ARTICLE_RE.match(tok.raw)
    num_raw = raw_label_match.group(0).strip() if raw_label_match else tok.raw.strip()

    node = Node(type="article", num_raw=num_raw)
    node.num_norm = normalize_article_num(ordinal, suffix)
    node.provenance = {"lines": list(tok.lines)}

    heading_remainder = _ARTICLE_RE.sub("", tok.text, count=1).strip()
    i += 1
    children, i = consume_content(tokens, i)

    if heading_remainder:
        # Text right after "Article N.-" on the same line is the start of
        # the article's body, not a title -- Haitian decrees essentially
        # never title an individual article the way TITRE/CHAPITRE do.
        lead = Node(
            type="paragraph",
            text=heading_remainder,
            illegible=count_illegible(heading_remainder),
        )
        lead.provenance = {"lines": list(tok.lines)}
        children.insert(0, lead)
        if len(children) > 1 and children[1].type == "list":
            lead.role = "intro"

    node.children = children
    return node, i
