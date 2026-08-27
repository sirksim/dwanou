"""End-to-end regression test: transcription.txt -> validated AKN XML,
against a small synthetic fixture (tests/fixtures/fixture-decret/).

This is the fastest way to catch a real schema violation: it runs the
whole steps 1-4 chain (minus OCR itself) and validates the result
against the real, vendored OASIS Akoma Ntoso 3.0 schema.
"""

from pathlib import Path

import yaml
from lxml import etree

from src import akn, eids, validate
from src.header import strip_header
from src.parser.lexer import tokenize
from src.tree import build_document, total_illegible

FIXTURE_DIR = Path(__file__).parent / "fixtures" / "fixture-decret"


def _build_fixture():
    meta = yaml.safe_load((FIXTURE_DIR / "meta.yaml").read_text(encoding="utf-8"))
    raw_text = (FIXTURE_DIR / "transcription.txt").read_text(encoding="utf-8")
    raw_lines = strip_header(raw_text)
    tokens = tokenize(raw_lines)
    doc = build_document(tokens)
    return doc, meta


def test_fixture_produces_schema_valid_akn():
    doc, meta = _build_fixture()
    eid_map = eids.assign(doc)
    root = akn.build(doc, meta)
    xml_bytes = etree.tostring(root, xml_declaration=True, encoding="UTF-8", pretty_print=True)

    warnings = validate.run_all(xml_bytes, doc, meta)  # raises on any real violation

    assert len(eid_map) > 0
    assert any("article 2" in w and "article 4" in w for w in warnings)


def test_fixture_structure_counts():
    doc, _ = _build_fixture()

    def count(node, type_name):
        n = 1 if node.type == type_name else 0
        return n + sum(count(c, type_name) for c in node.children)

    assert count(doc, "article") == 3
    assert count(doc, "citation") == 2
    assert count(doc, "recital") == 2
    assert count(doc, "signature") == 2
    assert total_illegible(doc) == 1


def test_illegible_marker_becomes_inline_element_not_literal_text():
    doc, meta = _build_fixture()
    eids.assign(doc)
    root = akn.build(doc, meta)
    ns = {"a": akn.AKN_NS}
    inlines = root.findall(".//a:inline[@name='illisible']", ns)
    assert len(inlines) == 1
    xml_text = etree.tostring(root, encoding="unicode")
    assert "[[*" not in xml_text
