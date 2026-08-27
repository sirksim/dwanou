from src.header import RawLine
from src.parser import lexer


def _tok(text: str):
    return lexer.tokenize([RawLine(1, text)])[0]


def test_classifies_article():
    tok = _tok("Article 1er.- Le présent décret...")
    assert tok.kind == lexer.ARTICLE


def test_classifies_hierarchy_levels():
    assert _tok("TITRE PREMIER").kind == lexer.HIER_TITRE
    assert _tok("CHAPITRE II").kind == lexer.HIER_CHAPITRE
    assert _tok("SECTION 1").kind == lexer.HIER_SECTION
    assert _tok("SOUS-SECTION I").kind == lexer.HIER_SOUSSECTION


def test_classifies_citation_and_recital():
    assert _tok("Vu la Constitution ;").kind == lexer.CITATION
    assert _tok("Considérant qu'il y a lieu ;").kind == lexer.RECITAL


def test_classifies_formulas():
    assert _tok("LE CONSEIL DES MINISTRES").kind == lexer.FORMULA_AUTHORITY
    assert _tok("DÉCRÈTE :").kind == lexer.FORMULA_ENACT
    assert _tok("Sur le rapport du Ministre").kind == lexer.FORMULA_REPORT
    assert _tok("Et après délibération,").kind == lexer.FORMULA_DELIB


def test_classifies_list_markers():
    assert _tok("1° les décrets ;").kind == lexer.LIST_NUM
    assert _tok("a) les lois ;").kind == lexer.LIST_ALPHA
    assert _tok("- un tiret").kind == lexer.LIST_DASH


def test_single_letter_roman_valid_defaults_to_roman_kind():
    # Disambiguation against an open alpha family happens in lists.py,
    # not here -- the lexer alone can't know the context.
    assert _tok("i) premier point").kind == lexer.LIST_ROMAN


def test_invalid_multiletter_roman_falls_through_to_text():
    # "cx" reads as 110 (a real numeral); "vx" isn't valid under any
    # ordering of Roman numeral groups, so it should fall through.
    assert _tok("vx) pas un vrai chiffre romain").kind == lexer.TEXT


def test_closing_and_signature_role():
    assert _tok("Donné à Port-au-Prince, le 2 juin 2026.").kind == lexer.CLOSING
    assert _tok("Le Premier Ministre,").kind == lexer.SIGNATURE_ROLE


def test_blank_line():
    assert _tok("   ").kind == lexer.BLANK


def test_dehyphenation_joins_line_break():
    lines = [RawLine(1, "un mot environ-"), RawLine(2, "nement complexe")]
    tokens = lexer.tokenize(lines)
    assert len(tokens) == 1
    assert tokens[0].text == "un mot environnement complexe"
    assert tokens[0].lines == [1, 2]


def test_hyphenation_not_joined_when_continuation_is_uppercase():
    # A genuine line-final hyphen followed by an uppercase word is very
    # unlikely to be a broken hyphenation -- treat lines separately.
    lines = [RawLine(1, "voir ci-"), RawLine(2, "Dessus pour référence.")]
    tokens = lexer.tokenize(lines)
    assert len(tokens) == 2
