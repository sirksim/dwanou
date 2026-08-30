"""Tree -> Akoma Ntoso 3.0 XML (spec 3.5).

Ontology injection (TLC resolution for `<references>`) and the
cross-reference pass are out of scope for this build (the pipeline
spec's steps 5 and 6): `<ref>` / `refersTo` are never emitted here, and
`<references>` is never generated. That's a deliberate, documented gap
-- see the repository README's "Implementation status" -- not an
oversight.

A couple of the spec's mapping-table element names are descriptive
shorthand rather than literal Akoma Ntoso 3.0 element names. There is
no dedicated `<signatures>`/`<signature>` pairing in the real OASIS
schema for an `act`'s conclusions (only for judgment/debate headers),
so this module uses the schema's generic equivalent instead:
`<container name="signatures">` wrapping one `<container
name="signature">` per signature. The schema does define `<role>`/
`<person>` semantic-inline elements, but as `inlinereqreq` they
*require* a `refersTo` pointing at a declared TLC ontology entry --
that's step 5's ontology injection, out of scope here -- so a
signature's role and name are kept as plain text rather than implying
a resolved identity the pipeline hasn't actually established.
"""

from __future__ import annotations

import re

from lxml import etree
from lxml.builder import ElementMaker

from src.parser.preamble import MASTHEAD_RENDERED_NAMES
from src.tree import Node, total_illegible

AKN_NS = "http://docs.oasis-open.org/legaldocml/ns/akn/3.0"
DWANOU_NS = "https://dwanou.ht/ns/1.0"
_NSMAP = {None: AKN_NS, "dwanou": DWANOU_NS}

E = ElementMaker(namespace=AKN_NS, nsmap=_NSMAP)
DW = ElementMaker(namespace=DWANOU_NS, nsmap={"dwanou": DWANOU_NS})

_ILLEGIBLE_RE = re.compile(r"\[\[\*(.*?)\*\]\]")


def _text_el(local_name: str, text: str | None, *, ns: str = AKN_NS, **attrs: str | None) -> etree._Element:
    """Builds a mixed-content element (`<p>`, `<block>`, ...) from
    plain text, turning each `[[*...*]]` marker into a real `<inline
    name="illisible">` element -- never literal characters, per spec
    3.5's mapping table -- with any best-guess text inside it kept as
    the inline element's own text."""
    el = etree.Element(f"{{{ns}}}{local_name}", nsmap=_NSMAP)
    for k, v in attrs.items():
        if v is not None:
            el.set(k, v)

    text = text or ""
    pos = 0
    last: etree._Element | None = None
    for m in _ILLEGIBLE_RE.finditer(text):
        chunk = text[pos : m.start()]
        if last is None:
            el.text = (el.text or "") + chunk
        else:
            last.tail = (last.tail or "") + chunk
        marker = etree.SubElement(el, f"{{{AKN_NS}}}inline")
        marker.set("name", "illisible")
        guess = m.group(1).strip()
        if guess:
            marker.text = guess
        last = marker
        pos = m.end()

    tail = text[pos:]
    if last is None:
        el.text = (el.text or "") + tail
    else:
        last.tail = (last.tail or "") + tail
    return el

_LEVEL_TAG = {"titre": "title", "chapitre": "chapter", "section": "section", "soussection": "subsection"}

# Only these two formula names correspond to the schema's `<formula>`
# element (blocksreq -> eId required); everything else the spec calls
# a "formula" (rapport, deliberation, closing) is a `<block>` (eId
# optional) -- see spec 3.5's own split between the two.
_FORMULA_ELEMENT_NAMES = {"enactingAuthority", "enactingFormula"}


def _work_uri(meta: dict) -> str:
    return f"/akn/ht/{meta.get('type', 'decret')}/{meta.get('date')}/{meta.get('slug')}"


def _frbr_work(meta: dict, enacting_author_href: str):
    uri = _work_uri(meta)
    return E.FRBRWork(
        E.FRBRthis(value=f"{uri}/main"),
        E.FRBRuri(value=uri),
        E.FRBRdate(date=str(meta.get("date", "")), name="Generation"),
        E.FRBRauthor(href=enacting_author_href),
        E.FRBRcountry(value="ht"),
    )


def _frbr_expression(meta: dict, enacting_author_href: str):
    uri = _work_uri(meta)
    gazette = meta.get("gazette") or {}
    pub_date = gazette.get("date", meta.get("date"))
    return E.FRBRExpression(
        E.FRBRthis(value=f"{uri}/fra@/main"),
        E.FRBRuri(value=f"{uri}/fra@"),
        E.FRBRdate(date=str(pub_date), name="Publication"),
        E.FRBRauthor(href=enacting_author_href),
        E.FRBRlanguage(language="fra"),
    )


def _frbr_manifestation(meta: dict):
    uri = _work_uri(meta)
    transcription = meta.get("transcription") or {}
    gen_date = transcription.get("date") or meta.get("date")
    return E.FRBRManifestation(
        E.FRBRthis(value=f"{uri}/fra@/main.xml"),
        E.FRBRuri(value=f"{uri}/fra@.xml"),
        E.FRBRdate(date=str(gen_date), name="Generation"),
        # Manifestation author is Dwa Nou, never the enacting body: this
        # is the format's way of saying the State wrote the law and we
        # made the file (spec 3.5).
        E.FRBRauthor(href="/ontology/organization/dwanou"),
    )


def _publication(meta: dict):
    gazette = meta.get("gazette") or {}
    return E.publication(
        date=str(gazette.get("date", meta.get("date", ""))),
        name="gazette",
        showAs=str(gazette.get("name", "")),
        number=str(gazette.get("issue", "")),
    )


def _dw_field(node: Node) -> etree._Element:
    return _text_el("field", node.text, ns=DWANOU_NS, name=node.name)


def _proprietary(meta: dict, illegible_count: int, colophon_fields: list[Node]):
    transcription = meta.get("transcription") or {}
    source = meta.get("source") or {}
    kids = [
        DW.transcription(
            status=str(transcription.get("status", "brute")),
            by=str(transcription.get("by", "")),
            date=str(transcription.get("date", "")),
        ),
        DW.source(
            url=str(source.get("url", "")),
            sha256=str(source.get("sha256", "")),
        ),
        DW.illegibleCount(str(illegible_count)),
        DW.disclaimer(
            "Transcription produite par Dwa Nou ; ne fait pas foi. "
            "Vérifiez toujours contre le scan original et Le Moniteur."
        ),
    ]
    if colophon_fields:
        kids.append(DW.colophon(*(_dw_field(f) for f in colophon_fields)))
    return E.proprietary(*kids, source="#dwanou")


def _colophon_fields(doc: Node) -> list[Node]:
    for child in doc.children:
        if child.type == "conclusions":
            return [c for c in child.children if c.type == "colophon_field"]
    return []


def _build_meta(doc: Node, meta: dict) -> etree._Element:
    enacting_author_href = "/ontology/organization/gouvernement-haiti"
    identification = E.identification(
        _frbr_work(meta, enacting_author_href),
        _frbr_expression(meta, enacting_author_href),
        _frbr_manifestation(meta),
        source="#dwanou",
    )
    return E.meta(
        identification,
        _publication(meta),
        _proprietary(meta, total_illegible(doc), _colophon_fields(doc)),
    )


def _build_preface(node: Node, meta: dict) -> etree._Element:
    # `<docType>`/`<docDate>` are only valid inside a bill/debate
    # `<header>`, not an act's `<preface>` -- prefaceopt's content model
    # is blockElements | (longTitle | formula | container). The
    # doctype/date still reach the document via <FRBRWork>/<FRBRdate>
    # and <publication> in <meta>; this is just the human-readable title.
    fields = {c.name: c.text for c in node.children if c.type == "masthead_field"}
    kids = [
        _text_el("block", fields[name], name=name) for name in MASTHEAD_RENDERED_NAMES if fields.get(name)
    ]
    title = fields.get("title") or node.heading
    if title:
        kids.append(E.longTitle(_text_el("p", title), eId="preface__longtitle"))
    return E.preface(*kids)


def _build_formula(node: Node) -> etree._Element:
    if node.name in _FORMULA_ELEMENT_NAMES:
        return E.formula(_text_el("p", node.text), name=node.name, eId=node.eid)
    return _text_el("block", node.text, name=node.name or "block")


def _build_preamble(node: Node) -> etree._Element:
    kids = []
    for child in node.children:
        if child.type == "citation_container":
            items = [E.citation(_text_el("p", c.text), eId=c.eid) for c in child.children]
            kids.append(E.citations(*items, eId=child.eid))
        elif child.type == "recital_container":
            items = [E.recital(_text_el("p", c.text), eId=c.eid) for c in child.children]
            kids.append(E.recitals(*items, eId=child.eid))
        elif child.type == "formula":
            kids.append(_build_formula(child))
    return E.preamble(*kids)


def _build_list(node: Node) -> etree._Element:
    items = []
    for item in node.children:
        item_kids = []
        if item.num_raw:
            item_kids.append(E.num(item.num_raw))
        item_kids.append(_text_el("p", item.text))
        for nested in item.children:
            if nested.type == "list":
                item_kids.append(_build_list(nested))
        items.append(E.item(*item_kids, eId=item.eid))
    return E.blockList(*items, eId=node.eid)


def _build_article(node: Node) -> etree._Element:
    kids = []
    if node.num_raw:
        kids.append(E.num(node.num_raw))

    content_kids = []
    for c in node.children:
        if c.type == "paragraph":
            content_kids.append(_text_el("p", c.text))
        elif c.type == "list":
            content_kids.append(_build_list(c))
    kids.append(E.content(*content_kids, eId=f"{node.eid}__content"))

    return E.article(*kids, eId=node.eid)


def _build_hier_child(node: Node) -> etree._Element:
    if node.type == "hierarchy":
        tag = _LEVEL_TAG[node.level]
        kids = []
        if node.num_raw:
            kids.append(E.num(node.num_raw))
        if node.heading:
            kids.append(E.heading(node.heading))
        kids.extend(_build_hier_child(c) for c in node.children if c.type in ("hierarchy", "article"))
        return getattr(E, tag)(*kids, eId=node.eid)
    if node.type == "article":
        return _build_article(node)
    raise ValueError(f"unexpected body child type: {node.type}")


def _build_body(node: Node) -> etree._Element:
    kids = [_build_hier_child(c) for c in node.children if c.type in ("hierarchy", "article")]
    return E.body(*kids)


def _build_signature_container(node: Node) -> etree._Element:
    # `<role>`/`<person>` exist in the schema, but as `inlinereqreq`
    # they *require* refersTo -- a TLC ontology entry -- which is out
    # of scope here (spec step 5). Plain text avoids implying a
    # resolved identity the pipeline hasn't actually established yet.
    items = []
    for sig in node.children:
        text = " ".join(part for part in (sig.heading, sig.text) if part)
        items.append(E.container(_text_el("p", text), name="signature", eId=sig.eid))
    return E.container(*items, name="signatures", eId=node.eid)


def _build_conclusions(node: Node) -> etree._Element:
    kids = []
    for c in node.children:
        if c.type == "formula":
            kids.append(_text_el("block", c.text, name=c.name or "closing"))
        elif c.type == "signature_container":
            kids.append(_build_signature_container(c))
    return E.conclusions(*kids)


_SECTION_BUILDERS = {
    "preface": _build_preface,
    "preamble": lambda node, meta: _build_preamble(node),
    "body": lambda node, meta: _build_body(node),
    "conclusions": lambda node, meta: _build_conclusions(node),
}


def build(doc: Node, meta: dict) -> etree._Element:
    act_kids = [_build_meta(doc, meta)]
    for child in doc.children:
        builder = _SECTION_BUILDERS.get(child.type)
        if builder is not None:
            act_kids.append(builder(child, meta))
    act = E.act(*act_kids, name=meta.get("type", "decret"), contains="originalVersion")
    return E.akomaNtoso(act)
