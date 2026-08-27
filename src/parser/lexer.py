"""Line classification.

Turns the post-header lines of transcription.txt into a flat stream of
`Token`s, one per logical line, each tagged with a `kind`. Downstream
tree-building code (hierarchy.py / preamble.py / articles.py / lists.py
/ signatures.py) works on this stream -- it never touches raw text.

Two things happen before classification:

- Line-final hyphenation is undone (`environ-\\nnement` -> `environnement`),
  since a hyphen the OCR (or the original typesetting) broke across a
  line boundary is not a semantic line break.
- Whitespace/apostrophe/dash noise is normalised for *matching* purposes.
  The original raw text is always kept alongside, untouched, for output.

Known simplification (v1): `list_roman` vs `list_alpha` is ambiguous by
character alone for single-letter markers that are also valid Roman
numerals (`c`, `d`, `i`, `l`, `m`, `v`, `x`). This module tags such lines
generically; `parser/lists.py` disambiguates using nesting context
(the canonical Haitian pattern is `1° -> a) -> i)`, roman one level
below alpha). A real ambiguity a human needs to resolve should surface
as a build-time error there, not a silent guess here.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from src.header import RawLine

# --- Kinds -----------------------------------------------------------------

BLANK = "blank"
HIER_TITRE = "hier_titre"
HIER_CHAPITRE = "hier_chapitre"
HIER_SECTION = "hier_section"
HIER_SOUSSECTION = "hier_soussection"
ARTICLE = "article"
CITATION = "citation"
RECITAL = "recital"
FORMULA_AUTHORITY = "formula_authority"
FORMULA_ENACT = "formula_enact"
FORMULA_REPORT = "formula_report"
FORMULA_DELIB = "formula_delib"
LIST_NUM = "list_num"
LIST_ALPHA = "list_alpha"
LIST_ROMAN = "list_roman"
LIST_DASH = "list_dash"
CLOSING = "closing"
SIGNATURE_ROLE = "signature_role"
TEXT = "text"

HIER_LEVELS = {
    HIER_TITRE: "titre",
    HIER_CHAPITRE: "chapitre",
    HIER_SECTION: "section",
    HIER_SOUSSECTION: "soussection",
}
HIER_ORDER = [HIER_TITRE, HIER_CHAPITRE, HIER_SECTION, HIER_SOUSSECTION]
LIST_KINDS = {LIST_NUM, LIST_ALPHA, LIST_ROMAN, LIST_DASH}

_ROMAN_RE = re.compile(
    r"^m{0,4}(cm|cd|d?c{0,3})(xc|xl|l?x{0,3})(ix|iv|v?i{0,3})$"
)


def is_valid_roman(token: str) -> bool:
    token = token.lower()
    return bool(token) and bool(_ROMAN_RE.match(token))


# --- Patterns ----------------------------------------------------------------
# Order matters: the first pattern that matches wins.

_PATTERNS: list[tuple[str, re.Pattern]] = [
    (HIER_TITRE, re.compile(r"^\s*TITRE\s+([IVXLCDM]+|PREMIER|\d+)", re.IGNORECASE)),
    (HIER_CHAPITRE, re.compile(r"^\s*CHAPITRE\s+([IVXLCDM]+|PREMIER|\d+)", re.IGNORECASE)),
    (HIER_SECTION, re.compile(r"^\s*SECTION\s+([IVXLCDM]+|PREMI[EÈ]RE|\d+)", re.IGNORECASE)),
    (HIER_SOUSSECTION, re.compile(r"^\s*SOUS-SECTION\s+([IVXLCDM]+|PREMI[EÈ]RE|\d+)", re.IGNORECASE)),
    (ARTICLE, re.compile(
        r"^\s*(Article|Art\.?)\s+(1er|premier|\d+)\s*(bis|ter|quater)?\s*[.\-–—:]*",
        re.IGNORECASE,
    )),
    (CITATION, re.compile(r"^\s*Vu\s+", re.IGNORECASE)),
    (RECITAL, re.compile(r"^\s*(Consid[ée]rant|Attendu)\s+qu", re.IGNORECASE)),
    (FORMULA_AUTHORITY, re.compile(
        r"^\s*(LE CONSEIL DES MINISTRES|LE PR[ÉE]SIDENT DE LA R[ÉE]PUBLIQUE|LE CORPS L[ÉE]GISLATIF)",
        re.IGNORECASE,
    )),
    (FORMULA_ENACT, re.compile(
        r"^\s*(D[ÉE]CR[ÈE]TE|ARR[ÊE]TE|A VOT[ÉE] LA LOI SUIVANTE|ORDONNE)\s*:?\s*$",
        re.IGNORECASE,
    )),
    (FORMULA_REPORT, re.compile(r"^\s*Sur le rapport", re.IGNORECASE)),
    (FORMULA_DELIB, re.compile(r"^\s*Et apr[èe]s d[ée]lib[ée]ration", re.IGNORECASE)),
    (LIST_NUM, re.compile(r"^\s*(\d+)\s*[.°)]\s+")),
    (LIST_ROMAN, re.compile(r"^\s*([ivxlcdm]+)\s*[.)]\s+", re.IGNORECASE)),
    (LIST_ALPHA, re.compile(r"^\s*([a-z])\s*[.)]\s+", re.IGNORECASE)),
    (LIST_DASH, re.compile(r"^\s*[\-–—•]\s+")),
    (CLOSING, re.compile(r"^\s*Donn[ée]\s+(au|[àa])\b", re.IGNORECASE)),
    (SIGNATURE_ROLE, re.compile(
        r"^\s*(Le|La)\s+(Premier Ministre|Ministre|Pr[ée]sident)", re.IGNORECASE
    )),
]

_APOSTROPHES = str.maketrans({"’": "'", "‘": "'", "`": "'"})
_HYPHEN_CHARS = "-‐‑"


def normalize(text: str) -> str:
    """Matching-time normalisation. Never applied to `raw`."""
    text = text.translate(_APOSTROPHES)
    text = re.sub(r"\s+", " ", text.strip())
    return text


@dataclass
class Token:
    kind: str
    num: str | None
    text: str          # normalised
    raw: str            # verbatim, first of the merged lines
    lines: list[int] = field(default_factory=list)  # original line numbers

    @property
    def line_no(self) -> int:
        return self.lines[0]


def _merge_hyphenation(raw_lines: list[RawLine]) -> list[tuple[list[int], str]]:
    """Joins `mot-\\ncontinuation` across a line break into one logical
    line, dropping the hyphen. Only joins one line-pair at a time -- a
    triple hyphenation chain is rare enough not to be worth chasing."""
    merged: list[tuple[list[int], str]] = []
    i = 0
    n = len(raw_lines)
    while i < n:
        cur = raw_lines[i]
        stripped = cur.text.rstrip()
        can_join = (
            i + 1 < n
            and len(stripped) > 1
            and stripped[-1] in _HYPHEN_CHARS
            and stripped[-2].isalpha()
        )
        if can_join:
            nxt = raw_lines[i + 1]
            nxt_stripped = nxt.text.lstrip()
            if nxt_stripped and nxt_stripped[0].islower():
                joined = stripped[:-1] + nxt_stripped
                merged.append(([cur.line_no, nxt.line_no], joined))
                i += 2
                continue
        merged.append(([cur.line_no], cur.text))
        i += 1
    return merged


def _classify(norm_text: str) -> tuple[str, str | None]:
    if norm_text == "":
        return BLANK, None
    for kind, pattern in _PATTERNS:
        m = pattern.match(norm_text)
        if not m:
            continue
        groups = [g for g in m.groups() if g]
        num = groups[0] if groups else None
        if kind == LIST_ROMAN and num and len(num) > 1 and not is_valid_roman(num):
            # A multi-letter run of roman-alphabet letters that isn't
            # actually a valid numeral (e.g. "vx)") is more likely OCR
            # noise than a list marker -- keep checking the remaining
            # patterns instead of returning it as LIST_ROMAN.
            continue
        return kind, num
    return TEXT, None


def tokenize(raw_lines: list[RawLine]) -> list[Token]:
    tokens: list[Token] = []
    for line_nos, text in _merge_hyphenation(raw_lines):
        norm = normalize(text)
        kind, num = _classify(norm)
        tokens.append(Token(kind=kind, num=num, text=norm, raw=text, lines=line_nos))
    return tokens
