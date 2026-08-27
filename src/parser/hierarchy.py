"""Recursive TITRE/CHAPITRE/SECTION/SOUS-SECTION nesting over the body
token stream (spec 3.2). One recursive container, not a hard-coded
CHAPTER -> SECTION chain: codes run five levels deep, decrees run zero,
and a document can start straight in on articles with no hierarchy at
all.
"""

from __future__ import annotations

import re

from src.parser import lexer
from src.parser.articles import consume_article
from src.parser.lists import consume_content
from src.tree import AmbiguityError, Node

_HEADING_STRIP = {
    lexer.HIER_TITRE: re.compile(r"^\s*TITRE\s+([IVXLCDM]+|PREMIER|\d+)\s*[.\-–—:]*\s*", re.IGNORECASE),
    lexer.HIER_CHAPITRE: re.compile(r"^\s*CHAPITRE\s+([IVXLCDM]+|PREMIER|\d+)\s*[.\-–—:]*\s*", re.IGNORECASE),
    lexer.HIER_SECTION: re.compile(r"^\s*SECTION\s+([IVXLCDM]+|PREMI[EÈ]RE|\d+)\s*[.\-–—:]*\s*", re.IGNORECASE),
    lexer.HIER_SOUSSECTION: re.compile(r"^\s*SOUS-SECTION\s+([IVXLCDM]+|PREMI[EÈ]RE|\d+)\s*[.\-–—:]*\s*", re.IGNORECASE),
}


def normalize_ordinal(raw: str | None) -> str | None:
    if raw is None:
        return None
    r = raw.strip()
    low = r.lower()
    if low in ("1er", "premier", "première", "premiere"):
        return "1"
    if re.fullmatch(r"[ivxlcdm]+", low):
        return r.upper()
    return r


def _next_nonblank(tokens: list, start: int) -> int | None:
    for idx in range(start, len(tokens)):
        if tokens[idx].kind != lexer.BLANK:
            return idx
    return None


def _consume_heading(tokens: list, i: int) -> tuple[str | None, int]:
    tok = tokens[i]
    remainder = _HEADING_STRIP[tok.kind].sub("", tok.text, count=1).strip()
    i += 1
    if remainder:
        return remainder, i
    # No inline heading -- the gazette convention is often a bare
    # "TITRE PREMIER" line followed by an all-caps heading of its own.
    j = _next_nonblank(tokens, i)
    if j is not None and tokens[j].kind == lexer.TEXT:
        return tokens[j].text, j + 1
    return None, i


def build_body(tokens: list) -> Node:
    root = Node(type="body")
    stack: list[Node] = [root]
    stack_kinds: list[str | None] = [None]  # hier_* lexer kind per stack entry

    i = 0
    n = len(tokens)
    while i < n:
        tok = tokens[i]
        if tok.kind == lexer.BLANK:
            i += 1
            continue

        if tok.kind in lexer.HIER_ORDER:
            while len(stack) > 1 and lexer.HIER_ORDER.index(stack_kinds[-1]) >= lexer.HIER_ORDER.index(tok.kind):
                stack.pop()
                stack_kinds.pop()

            if _next_nonblank(tokens, i + 1) is None:
                raise AmbiguityError(
                    tok, "Cet en-tête de section n'est suivi d'aucun contenu."
                )

            # num_raw is just the label ("TITRE PREMIER"), matched
            # against `raw` -- an inline heading on the same line
            # ("TITRE I - DISPOSITIONS...") must not end up duplicated
            # into both <num> and <heading>.
            raw_label_match = _HEADING_STRIP[tok.kind].match(tok.raw)
            num_raw = raw_label_match.group(0).strip() if raw_label_match else tok.raw.strip()

            node = Node(type="hierarchy", level=lexer.HIER_LEVELS[tok.kind], num_raw=num_raw)
            node.num_norm = normalize_ordinal(tok.num)
            node.provenance = {"lines": list(tok.lines)}
            node.heading, i = _consume_heading(tokens, i)
            stack[-1].children.append(node)
            stack.append(node)
            stack_kinds.append(tok.kind)
            continue

        if tok.kind == lexer.ARTICLE:
            # Ambiguity guard: an "Article N" marker showing up while the
            # previous line looks mid-sentence (no closing punctuation)
            # is as likely to be a misplaced line break as a real new
            # article -- stop and ask rather than silently picking one.
            prev = _last_text_child(stack[-1])
            if prev is not None and prev.text and not re.search(r'[.;:!?»"]\s*$', prev.text):
                raise AmbiguityError(
                    tok,
                    "Est-ce un en-tête d'article, ou la suite du paragraphe précédent ?",
                )
            article_node, i = consume_article(tokens, i)
            stack[-1].children.append(article_node)
            continue

        # Stray content directly under a hierarchy node / the body root,
        # before its first article (rare, but not disallowed).
        block, i = consume_content(tokens, i, extra_stop=frozenset(lexer.HIER_ORDER))
        stack[-1].children.extend(block)

    return root


def _last_text_child(container: Node) -> Node | None:
    if not container.children:
        return None
    last = container.children[-1]
    if last.type == "article":
        return _last_text_child(last) or last
    if last.type in ("paragraph", "item"):
        return last
    if last.type == "list" and last.children:
        return last.children[-1]
    return None
